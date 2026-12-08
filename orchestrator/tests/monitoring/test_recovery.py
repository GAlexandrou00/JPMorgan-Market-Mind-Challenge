import asyncio, json
from datetime import timedelta
import yaml
import pytest
from conftest import fixture_commit
from marketmind_orchestrator.monitoring.models import clock
from marketmind_orchestrator.monitoring.service import MonitoringService
from marketmind_orchestrator.monitoring.repository import history, read_state
from .conftest import run, configure


def test_crash_in_ai_stream_staged_evidence_reused_and_dedup(monitor):
    original = monitor.runtime.run
    entered = asyncio.Event()

    async def hold(*args, **kwargs):
        entered.set()
        await asyncio.Event().wait()

    async def scenario():
        monitor.runtime.run = hold
        identity = monitor.manual(1, "Q01", event_id="crash")[0]
        job = monitor.store.claim(identity, owner="old")
        task = asyncio.create_task(monitor.execute(job))
        await entered.wait()
        assert monitor.spool_path(identity).exists()
        assert json.loads(monitor.spool_path(identity).read_text())["events"]
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        assert not history(monitor.repo, 1)["runs.jsonl"]
        monitor.runtime.run = original
        new = monitor.store.claim(
            identity, owner="new", now=clock() + timedelta(seconds=121)
        )
        await monitor.execute(new)
        assert (
            len(
                [
                    e
                    for e in history(monitor.repo, 1)["events.jsonl"]
                    if e["status"] == "new"
                ]
            )
            == 1
        )
        assert len(history(monitor.repo, 1)["runs.jsonl"]) == 1
        assert len(monitor.runtime.calls) == 1

    run(scenario())


def test_crash_after_append_before_snapshot_repair(monitor, monkeypatch):
    original = monitor.repo.apply_authorized_writes
    calls = []

    def fail(*a, **k):
        calls.append(1)
        raise RuntimeError("Simulated snapshot interruption")

    monkeypatch.setattr(monitor.repo, "apply_authorized_writes", fail)
    monitor.manual(1, "Q01", event_id="append")
    run(monitor.tick())
    assert len(history(monitor.repo, 1)["runs.jsonl"]) == 1
    assert monitor.store.jobs()[0]["status"] == "PENDING_REPOSITORY_PERSISTENCE"
    monkeypatch.setattr(monitor.repo, "apply_authorized_writes", original)
    run(monitor.tick())
    assert monitor.store.jobs()[0]["status"] == "COMPLETED"
    assert len(history(monitor.repo, 1)["runs.jsonl"]) == 1
    assert monitor.repo.snapshot().is_clean
    assert len(monitor.runtime.calls) == 1


def test_push_failure_retains_evidence_without_reinference(monitor, monkeypatch):
    watch = monitor.config(1)["watch"]
    watch["runtime"]["publication"] = "APPLY_COMMIT_AND_PUSH"
    (monitor.repo.root / "data/round_01/monitoring/watchlist.yaml").write_text(
        yaml.safe_dump(watch)
    )
    fixture_commit(monitor.repo.root)

    def conflict(*args, **kwargs):
        raise ValueError("Synthetic remote race")

    monkeypatch.setattr(monitor.repo, "push_authorized_head", conflict)
    monitor.manual(1, "Q01", event_id="race")
    run(monitor.tick())
    assert monitor.store.jobs()[0]["status"] == "PENDING_REPOSITORY_PERSISTENCE"
    assert history(monitor.repo, 1)["events.jsonl"] and monitor.repo.snapshot().is_clean
    assert len(monitor.runtime.calls) == 1


def test_prelock_complete_and_failed_question_blocker(monitor):
    watch = monitor.config(1)["watch"]
    watch["runtime"]["active_period_start"] = (clock() - timedelta(days=7)).isoformat()
    (monitor.repo.root / "data/round_01/monitoring/watchlist.yaml").write_text(
        yaml.safe_dump(watch)
    )
    fixture_commit(monitor.repo.root)
    monitor.manual(1, event_id="prelock", prelock=True)
    run(monitor.tick())
    assert monitor.summary(1)["prelock"]["status"] == "PRELOCK_MONITORING_COMPLETE"
    assert read_state(monitor.repo, 1)["last_final_reconciliation"]
    source = monitor.repo.root / "data/round_01/monitoring/inputs/Q02.json"
    source.write_text("broken")
    fixture_commit(monitor.repo.root)
    # Ensure the configured source is due rather than within its minimum interval.
    state = read_state(monitor.repo, 1)
    state["source_versions"]["Q02-value"]["checked_at"] = (
        clock() - timedelta(seconds=3)
    ).isoformat()
    p = monitor.repo.root / "data/round_01/monitoring/state.json"
    p.write_text(json.dumps(state))
    fixture_commit(monitor.repo.root)
    monitor.manual(1, event_id="failed-prelock", prelock=True)
    run(monitor.tick())
    summary = monitor.summary(1)
    assert (
        summary["prelock"]["status"] == "PRELOCK_MONITORING_INCOMPLETE"
        and "Q02" in summary["prelock"]["blockers"]
    )


def test_coalesce_plan_work_widest_window_and_audit(monitor):
    watch = monitor.config(1)["watch"]
    for q in watch["questions"].values():
        q["search_topics"] = ["neutral synthetic public evidence"]
    (monitor.repo.root / "data/round_01/monitoring/watchlist.yaml").write_text(
        yaml.safe_dump(watch)
    )
    fixture_commit(monitor.repo.root)
    monitor.activate(1, monitor.preview(1)["config_version"])
    run(monitor.tick())
    assert len(monitor.runtime.calls) == 2
    assert len(monitor.store.jobs()) == 6
    assert len([j for j in monitor.store.jobs() if j["status"] == "COALESCED"]) == 4
    assert all(
        c["monitoring"]["window_start"] <= (clock() - timedelta(days=6)).isoformat()
        for c in monitor.runtime.calls
    )


def test_round_transition_keeps_previous_evidence(monitor):
    from e2e.support import expand_round

    monitor.manual(1, "Q01", event_id="round1")
    run(monitor.tick())
    before = history(monitor.repo, 1)
    expand_round(monitor.repo.root, 2, 2)
    configure(monitor.repo.root, number=2)
    monitor.activate(2, monitor.preview(2)["config_version"])
    run(monitor.tick())
    assert history(monitor.repo, 1) == before
    assert history(monitor.repo, 2)["events.jsonl"]
    assert all(s.round_number == 2 for s in monitor.store.schedules(2))


def test_assessment_wrong_target_unverified_citation_defers(monitor):
    monitor.runtime.override = {"question_id": "Q02"}
    monitor.manual(1, "Q01", event_id="invalid")
    run(monitor.tick())
    assert monitor.store.pending()[0]["reason"] == "DEFERRED_INVALID_ASSESSMENT"
    assert history(monitor.repo, 1)["runs.jsonl"][-1]["notes"]["assessment"] is None


def test_local_only_accumulates_owned_monitoring_dirt_refuses_user_edits(monitor):
    watch = monitor.config(1)["watch"]
    watch["runtime"]["publication"] = "LOCAL_ONLY"
    (monitor.repo.root / "data/round_01/monitoring/watchlist.yaml").write_text(
        yaml.safe_dump(watch)
    )
    fixture_commit(monitor.repo.root)
    head = monitor.repo.snapshot().head_sha
    monitor.manual(1, "Q01", event_id="first")
    run(monitor.tick())
    assert monitor.store.jobs()[0]["status"] == "COMPLETED"
    monitor.manual(1, "Q02", event_id="second")
    run(monitor.tick())
    assert all(j["status"] == "COMPLETED" for j in monitor.store.jobs())
    assert monitor.repo.snapshot().head_sha == head
    digest = monitor.repo.root / "data/round_01/monitoring/digest.md"
    digest.write_text("Human monitoring notes")
    monitor.manual(1, "Q01", event_id="third")
    run(monitor.tick())
    assert monitor.store.jobs()[-1]["status"] == "PENDING_REPOSITORY_PERSISTENCE"
    assert digest.read_text() == "Human monitoring notes"


def test_paused_repeated_web_scans_coalesce_pending_review(monitor):
    from marketmind_orchestrator.auth.plan_usage import PlanFailure, FailureKind

    watch = monitor.config(1)["watch"]
    watch["questions"]["Q01"]["search_topics"] = ["neutral public evidence"]
    (monitor.repo.root / "data/round_01/monitoring/watchlist.yaml").write_text(
        yaml.safe_dump(watch)
    )
    fixture_commit(monitor.repo.root)
    monitor.runtime.failure = PlanFailure(FailureKind.USAGE_LIMIT_REACHED)
    for identity in ("first", "second", "third"):
        monitor.manual(1, "Q01", event_id=identity)
        run(monitor.tick())
    # First batch has new structured evidence; subsequent web-only catch-ups
    # are one separate pending batch, with no repeated inference attempt.
    assert len(monitor.runtime.calls) == 1
    assert len(monitor.store.pending()) <= 2
