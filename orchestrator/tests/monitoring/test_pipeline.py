import asyncio, json
from datetime import timedelta
from pathlib import Path
import pytest
from conftest import fixture_commit, git_test
from marketmind_orchestrator.monitoring.repository import (
    history,
    read_state,
    paths,
    authorize,
    append_records,
)
from marketmind_orchestrator.monitoring.models import clock, MonitoringEvidenceEvent
from marketmind_orchestrator.monitoring.service import MonitoringService
from marketmind_orchestrator.auth.plan_usage import PlanFailure, FailureKind
from .conftest import run


def execute(monitor, qid="Q01", identity="now"):
    monitor.manual(1, qid, event_id=identity)
    run(monitor.tick())


def test_observation_provenance_nonmaterial_dedup_restart(monitor):
    execute(monitor)
    first = history(monitor.repo, 1)
    assert len(first["events.jsonl"]) == 2
    assert first["events.jsonl"][0]["status"] == "new"
    assert first["events.jsonl"][1]["status"] == "reviewed_not_material"
    assert (
        first["events.jsonl"][1]["notes"]["review_of"]
        == first["events.jsonl"][0]["event_id"]
    )
    assert first["events.jsonl"][0]["published_at"] is None
    assert (
        first["runs.jsonl"][0]["notes"]["assessment"]["assessment"]["status"]
        == "NEW_NO_UPDATE_REQUIRED"
    )
    assert monitor.repo.snapshot().is_clean
    restarted = MonitoringService(
        monitor.repo, monitor.store, monitor.runtime, monitor.gate
    )
    execute(restarted, identity="again")
    assert len(history(monitor.repo, 1)["events.jsonl"]) == 2
    assert len(monitor.runtime.calls) == 1
    assert (
        history(monitor.repo, 1)["runs.jsonl"][-1]["notes"]["monitoring_status"]
        == "CLEAR"
    )


def test_dirty_repo_retains_bundle_and_persists_later(monitor):
    file = monitor.repo.root / "README.md"
    original = file.read_text()
    file.write_text(original + "unrelated work")
    execute(monitor)
    job = monitor.store.jobs()[0]
    assert job["status"] == "PENDING_REPOSITORY_PERSISTENCE"
    assert monitor.spool_path(job["id"]).exists()
    assert not history(monitor.repo, 1)["events.jsonl"]
    assert file.read_text().endswith("unrelated work")
    file.write_text(original)
    run(monitor.tick())
    assert monitor.store.jobs()[0]["status"] == "COMPLETED"
    assert (
        len(history(monitor.repo, 1)["events.jsonl"]) == 2
        and len(monitor.runtime.calls) == 1
    )


def test_usage_limit_preserves_evidence_and_deterministic_collection(monitor):
    monitor.runtime.failure = PlanFailure(FailureKind.USAGE_LIMIT_REACHED)
    execute(monitor)
    assert monitor.gate.state["state"] == "PAUSED_USAGE_LIMIT"
    assert len(history(monitor.repo, 1)["events.jsonl"]) == 1
    assert monitor.store.pending()[0]["status"] == "DEFERRED_USAGE_LIMIT"
    execute(monitor, "Q02", "other")
    assert len(monitor.runtime.calls) == 1
    assert (
        len(
            [
                e
                for e in history(monitor.repo, 1)["events.jsonl"]
                if e["status"] == "new"
            ]
        )
        == 2
    )
    assert all(
        r["notes"]["monitoring_status"] == "MONITORING_INCOMPLETE"
        for r in history(monitor.repo, 1)["runs.jsonl"]
    )
    monitor.runtime.failure = None
    assert run(monitor.retry_ai(1)) == 2
    assert not monitor.store.pending()
    assert len(monitor.runtime.calls) == 3
    assert run(monitor.retry_ai(1)) == 0
    assert (
        len(
            [
                e
                for e in history(monitor.repo, 1)["events.jsonl"]
                if e["status"] == "new"
            ]
        )
        == 2
    )


def test_retry_limit_one_probe_and_batch_stable(monitor):
    monitor.runtime.failure = PlanFailure(FailureKind.USAGE_LIMIT_REACHED)
    execute(monitor)
    first = monitor.store.pending()[0]["batch_id"]
    assert run(monitor.retry_ai(1)) == 0
    assert len(monitor.runtime.calls) == 2
    assert [p["batch_id"] for p in monitor.store.pending()] == [first]
    monitor.runtime.failure = None
    assert run(monitor.retry_ai(1)) == 1
    assert not monitor.store.pending()


def test_failed_source_never_clear_cutoff_preserved(monitor):
    p = monitor.repo.root / "data/round_01/monitoring/inputs/Q01.json"
    p.write_text("malformed")
    fixture_commit(monitor.repo.root)
    execute(monitor)
    row = history(monitor.repo, 1)["runs.jsonl"][0]
    assert (
        row["status"] == "failed"
        and row["notes"]["monitoring_status"] == "MONITORING_INCOMPLETE"
    )
    assert (
        not monitor.runtime.calls
        and read_state(monitor.repo, 1)["last_successful_scan"] is None
    )
    assert monitor.summary(1)["prelock"]["status"] == "PRELOCK_MONITORING_INCOMPLETE"


def test_changed_value_creates_new_event_once(monitor):
    execute(monitor)
    p = monitor.repo.root / "data/round_01/monitoring/inputs/Q01.json"
    p.write_text('{"value":2}')
    fixture_commit(monitor.repo.root)
    state = read_state(monitor.repo, 1)
    state["source_versions"]["Q01-value"]["checked_at"] = (
        clock() - timedelta(seconds=5)
    ).isoformat()
    statepath = monitor.repo.root / "data/round_01/monitoring/state.json"
    statepath.write_text(json.dumps(state))
    fixture_commit(monitor.repo.root)
    execute(monitor, identity="changed")
    events = [
        e for e in history(monitor.repo, 1)["events.jsonl"] if e["status"] == "new"
    ]
    assert (
        len(events) == 2
        and events[-1]["old_value"] == 1
        and events[-1]["new_value"] == 2
    )


def test_repository_domain_scope_and_corrupt_history(monitor):
    with pytest.raises(ValueError):
        append_records(
            monitor.repo,
            authorize(monitor.repo, 1),
            "data/round_01/forecasts.csv",
            [],
            MonitoringEvidenceEvent,
            "event_id",
        )
    p = monitor.repo.root / "data/round_01/monitoring/events.jsonl"
    p.write_text('{"broken":')
    fixture_commit(monitor.repo.root)
    with pytest.raises(Exception, match="Malformed JSONL"):
        execute(monitor)
    assert not monitor.runtime.calls


def test_remote_fast_forward_push_and_race(monitor, tmp_path):
    bare = tmp_path / "origin.git"
    git_test(tmp_path, "init", "--bare", str(bare))
    git_test(monitor.repo.root, "remote", "add", "origin", str(bare))
    git_test(monitor.repo.root, "push", "-u", "origin", "main")
    import yaml

    watch = monitor.config(1)["watch"]
    watch["runtime"].update(ownership="REMOTE", publication="APPLY_COMMIT_AND_PUSH")
    (monitor.repo.root / "data/round_01/monitoring/watchlist.yaml").write_text(
        yaml.safe_dump(watch)
    )
    fixture_commit(monitor.repo.root)
    git_test(monitor.repo.root, "push")
    monitor.deployment = "REMOTE"
    execute(monitor)
    assert git_test(bare, "rev-parse", "main") == git_test(
        monitor.repo.root, "rev-parse", "HEAD"
    )
    other = tmp_path / "other"
    git_test(tmp_path, "clone", str(bare), str(other))
    git_test(other, "config", "user.name", "Test")
    git_test(other, "config", "user.email", "test@example.invalid")
    (other / "README.md").write_text("remote changed")
    fixture_commit(other)
    git_test(other, "push")
    (monitor.repo.root / "docs/monitoring.md").write_text("local diverged")
    fixture_commit(monitor.repo.root)
    head = monitor.repo.snapshot().head_sha
    execute(monitor, "Q02", "diverged")
    assert monitor.repo.snapshot().head_sha == head
    assert monitor.store.jobs()[-1]["status"] == "PENDING_REPOSITORY_SYNC"


def test_exact_decimal_source_survives_partial_publication_retry(monitor, monkeypatch):
    p = monitor.repo.root / "data/round_01/monitoring/inputs/Q01.json"
    p.write_text('{"value":2.51234567890123456789}')
    fixture_commit(monitor.repo.root)
    original = monitor.repo.apply_authorized_writes
    monkeypatch.setattr(
        monitor.repo,
        "apply_authorized_writes",
        lambda *a, **k: (_ for _ in ()).throw(ValueError("Interrupted snapshot")),
    )
    execute(monitor)
    assert monitor.store.jobs()[0]["status"] == "PENDING_REPOSITORY_PERSISTENCE"
    monkeypatch.setattr(monitor.repo, "apply_authorized_writes", original)
    run(monitor.tick())
    assert monitor.store.jobs()[0]["status"] == "COMPLETED"
    assert (
        history(monitor.repo, 1)["events.jsonl"][0]["new_value"]
        == "2.51234567890123456789"
    )
    assert len(monitor.runtime.calls) == 1


def test_cached_checks_do_not_postpone_next_real_fetch(monitor):
    import yaml

    watch = monitor.config(1)["watch"]
    watch["questions"]["Q01"]["structured_sources"][0]["min_interval_seconds"] = 3600
    (monitor.repo.root / "data/round_01/monitoring/watchlist.yaml").write_text(
        yaml.safe_dump(watch)
    )
    fixture_commit(monitor.repo.root)
    execute(monitor)
    first = read_state(monitor.repo, 1)["source_versions"]["Q01-value"]
    execute(monitor, identity="cached")
    second = read_state(monitor.repo, 1)["source_versions"]["Q01-value"]
    assert second["checked_at"] == first["checked_at"]
    assert second["last_checked_at"] > first["last_checked_at"]
