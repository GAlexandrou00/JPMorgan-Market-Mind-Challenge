from datetime import timedelta
import pytest, yaml
from conftest import fixture_commit
from marketmind_orchestrator.monitoring.configuration import generate_schedules
from marketmind_orchestrator.monitoring.models import clock, utc, Catalyst
from marketmind_orchestrator.monitoring.storage import MonitoringStore
from .conftest import run


def test_explicit_activation_durable_deterministic_and_catchup(monitor):
    preview = monitor.preview(1)
    assert len(preview["schedules"]) == 2 and not monitor.store.schedules()
    monitor.activate(1, preview["config_version"])
    schedules = monitor.store.schedules()
    monitor.activate(1, preview["config_version"])
    assert monitor.store.schedules() == schedules
    now = clock() + timedelta(days=4)
    jobs = monitor.store.due(now)
    assert len(jobs) == 2
    assert monitor.store.due(now) == []
    assert all(s.next_due_at > now for s in monitor.store.schedules())
    fresh = MonitoringStore(monitor.store.root)
    assert len(fresh.jobs()) == 2
    first = fresh.claim(jobs[0], owner="one", now=now)
    assert first and not monitor.store.claim(jobs[0], owner="two", now=now)
    assert monitor.store.claim(jobs[0], owner="two", now=now + timedelta(seconds=121))


def test_cooperating_claims_question_serialization(monitor):
    a, b = (
        monitor.manual(1, "Q01", event_id="a")[0],
        monitor.manual(1, "Q01", event_id="b")[0],
    )
    assert monitor.store.claim(a, owner="one")
    assert not monitor.store.claim(b, owner="two")


@pytest.mark.parametrize(
    "date,offset",
    [
        ("2026-10-25T01:30:00+01:00", 3600),
        ("2026-10-25T01:30:00+00:00", 0),
        ("2026-03-29T02:30:00+01:00", 3600),
    ],
)
def test_catalyst_timezone_dst_and_offsets(monitor, date, offset):
    event = Catalyst(
        id="release",
        question_ids=["Q01"],
        event_name="Synthetic release",
        scheduled_at=date,
        timezone="Europe/London",
        source="https://example.invalid",
        why_it_matters="Evidence",
        pre_event_offsets=[7200],
        post_event_offsets=[900, 7200],
    )
    assert event.scheduled_at.utcoffset().total_seconds() == offset
    config = monitor.config(1)
    config["catalysts"] = [event]
    generated = generate_schedules(config, 1, now=utc("2026-01-01T00:00:00+00:00"))
    checks = [s for s in generated if s.catalyst_id]
    assert len(checks) == 4
    assert sorted(
        int((s.next_due_at - utc(event.scheduled_at)).total_seconds()) for s in checks
    ) == [-7200, 0, 900, 7200]
    assert [
        s.schedule_id
        for s in generate_schedules(config, 1, now=utc("2026-01-02T00:00:00+00:00"))
    ] == [s.schedule_id for s in generated]


def test_changed_catalyst_preserves_history_disables_obsolete_future(monitor):
    config = monitor.config(1)
    event = dict(
        id="release",
        question_ids=["Q01"],
        event_name="Release",
        scheduled_at="2027-10-25T12:00:00+00:00",
        timezone="UTC",
        source="https://example.invalid",
        why_it_matters="Evidence",
    )
    config["catalysts"] = [Catalyst.model_validate(event)]
    old = generate_schedules(config, 1)
    monitor.store.install(1, old, activate=True)
    event["scheduled_at"] = "2027-10-26T12:00:00+00:00"
    config["catalysts"] = [Catalyst.model_validate(event)]
    config["version"] = "changed"
    monitor.store.install(1, generate_schedules(config, 1), activate=True)
    checks = [s for s in monitor.store.schedules() if s.catalyst_id]
    assert len(checks) == 2 and sum(s.enabled for s in checks) == 1


def test_pause_keeps_history_and_skip_catchup(monitor):
    config = monitor.config(1)
    config["runtime"]["catch_up"] = "skip"
    monitor.store.install(1, generate_schedules(config, 1), activate=True)
    assert monitor.store.due(clock() + timedelta(days=2)) == []
    monitor.pause(1)
    assert not any(s.enabled for s in monitor.store.schedules())


def test_lock_stops_jobs_no_inference(monitor):
    watch = monitor.config(1)["watch"]
    watch["runtime"]["lock_at"] = (clock() - timedelta(seconds=1)).isoformat()
    (monitor.repo.root / "data/round_01/monitoring/watchlist.yaml").write_text(
        yaml.safe_dump(watch)
    )
    fixture_commit(monitor.repo.root)
    monitor.activate(1, monitor.preview(1)["config_version"])
    run(monitor.tick())
    assert not monitor.runtime.calls and not monitor.store.jobs()


def test_remote_ownership_leaves_due_occurrences_for_remote(monitor):
    watch = monitor.config(1)["watch"]
    watch["runtime"]["ownership"] = "REMOTE"
    (monitor.repo.root / "data/round_01/monitoring/watchlist.yaml").write_text(
        yaml.safe_dump(watch)
    )
    fixture_commit(monitor.repo.root)
    monitor.activate(1, monitor.preview(1)["config_version"])
    run(monitor.tick())
    assert not monitor.store.jobs()
    monitor.deployment = "REMOTE"
    run(monitor.tick())
    assert len(monitor.store.jobs()) == 2


def test_manual_idempotency_and_stale_activation(monitor):
    assert monitor.manual(1, "Q01", event_id="same") == monitor.manual(
        1, "Q01", event_id="same"
    )
    with pytest.raises(ValueError):
        monitor.activate(1, "stale")
