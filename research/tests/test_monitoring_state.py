"""Checks monitoring schemas, atomic failure, append-only logs and coverage records."""

import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import pytest
import yaml
from marketmind.monitoring import state


def event(identifier="e1"):
    return {
        "schema_version": 1,
        "event_id": identifier,
        "discovered_at": "2020-01-02T12:00:00+00:00",
        "published_at": None,
        "question_ids": ["Q01"],
        "source_type": "synthetic",
        "source_name": "test fixture",
        "source_ref": None,
        "headline": "Synthetic fixture",
        "summary": "No live evidence",
        "old_value": None,
        "new_value": 1,
        "information_fingerprint": "a" * 64,
        "materiality": "unclassified",
        "status": "new",
        "status_reason": "Needs review",
        "model_run_ref": None,
        "notes": "",
    }


def run(identifier="r1"):
    return {
        "schema_version": 1,
        "run_id": identifier,
        "scheduled_for": None,
        "started_at": "2020-01-02T12:00:00+00:00",
        "completed_at": "2020-01-02T12:01:00+00:00",
        "run_type": "manual",
        "time_window": {
            "start": "2020-01-01T12:00:00+00:00",
            "end": "2020-01-02T12:00:00+00:00",
        },
        "targeted_questions": ["Q01"],
        "completed_questions": ["Q01"],
        "attempted_sources": ["synthetic"],
        "succeeded_sources": ["synthetic"],
        "failed_sources": [],
        "status": "success",
        "notes": "",
    }


def test_default_state_missing_only_and_atomic_roundtrip(tmp_path):
    path = tmp_path / "state.json"
    a = state.load_state(path)
    assert all(
        a[key] is None
        for key in (
            "last_successful_scan",
            "last_deep_sweep",
            "last_final_reconciliation",
        )
    )
    a["seen_information"].append("test")
    assert state.default_state()["seen_information"] == []
    state.save_state(path, a)
    assert state.load_state(path) == a
    assert not list(tmp_path.glob("*.tmp")) and not list(tmp_path.glob("*.lock"))
    path.write_text('{"schema_version":1,"schema_version":2}')
    with pytest.raises(ValueError):
        state.load_state(path)
    path.write_text("broken")
    with pytest.raises(ValueError):
        state.load_state(path)


def test_atomic_write_failure_preserves_snapshot_and_cleans_temp(tmp_path, monkeypatch):
    path = tmp_path / "state.json"
    state.save_state(path, state.default_state())
    before = path.read_bytes()

    def fail(*args):
        raise OSError("synthetic failure")

    monkeypatch.setattr(state.os, "replace", fail)
    changed = state.default_state()
    changed["seen_information"] = ["new"]
    with pytest.raises(OSError):
        state.save_state(path, changed)
    assert path.read_bytes() == before
    assert not list(tmp_path.glob("*.tmp")) and not list(tmp_path.glob("*.lock"))


@pytest.mark.parametrize(
    "field,value",
    [
        ("schema_version", 2),
        ("schema_version", True),
        ("last_successful_scan", "2020-01-01"),
        ("last_deep_sweep", "2999-01-01T00:00:00Z"),
        ("fingerprints", {}),
        ("source_versions", []),
        ("last_values", {"bad": float("nan")}),
    ],
)
def test_invalid_state_rejected(field, value):
    record = state.default_state()
    record[field] = value
    with pytest.raises(ValueError):
        state.validate_state(record)


def test_append_logs_preserve_prefix_and_status_review(tmp_path):
    path = tmp_path / "events.jsonl"
    state.append_event(path, event())
    before = path.read_bytes()
    review = event("e2")
    review["status"] = "incorporated"
    review["notes"] = "Reviews event_id e1"
    state.append_event(path, review)
    assert path.read_bytes().startswith(before)
    assert len(state.read_records(path, state.validate_event)) == 2
    with pytest.raises(ValueError):
        state.append_event(path, review)
    run_path = tmp_path / "runs.jsonl"
    state.append_run(run_path, run())
    assert state.read_records(run_path, state.validate_run)[0]["status"] == "success"
    assert (
        state.default_state()["last_successful_scan"] is None
    )  # appending is not scheduling/state advancement


@pytest.mark.parametrize(
    "field,value",
    [
        ("status", "clear"),
        ("materiality", "certain"),
        ("discovered_at", "2020-01-02"),
        ("published_at", "2020-01-03T00:00:00Z"),
        ("question_ids", []),
        ("information_fingerprint", "bad"),
        ("new_value", float("nan")),
    ],
)
def test_invalid_event_rejected(field, value):
    record = event()
    record[field] = value
    with pytest.raises(ValueError):
        state.validate_event(record)


def test_required_event_fields_missing():
    for field in event():
        if (
            field == "published_at"
        ):  # explicitly nullable and optional for unknown publication
            continue
        record = event()
        del record[field]
        with pytest.raises(ValueError):
            state.validate_event(record)


def test_failed_and_partial_runs_do_not_claim_clear():
    partial = run()
    partial.update(
        status="partial",
        completed_questions=[],
        succeeded_sources=[],
        failed_sources=["synthetic"],
    )
    state.validate_run(partial)
    failed = copy.deepcopy(partial)
    failed["status"] = "failed"
    state.validate_run(failed)
    for record in [
        dict(partial, status="success"),
        dict(run(), failed_sources=["synthetic"]),
        dict(run(), completed_questions=["Q02"]),
        dict(run(), status="failed"),
        dict(run(), completed_at="2020-01-01T00:00:00Z"),
        dict(
            run(),
            attempted_sources=[],
            succeeded_sources=[],
            targeted_questions=[],
            completed_questions=[],
        ),
    ]:
        with pytest.raises(ValueError):
            state.validate_run(record)


def test_guard_and_truncated_logs_fail_closed(tmp_path):
    path = tmp_path / "events.jsonl"
    path.with_name("events.jsonl.lock").write_text("")
    with pytest.raises(FileExistsError):
        state.append_event(path, event())
    path.with_name("events.jsonl.lock").unlink()
    path.write_text(json.dumps(event()))  # simulated interrupted line
    before = path.read_bytes()
    with pytest.raises(ValueError):
        state.append_event(path, event("e2"))
    assert path.read_bytes() == before


def test_live_monitoring_records_and_configuration_remain_valid(tmp_path):
    # The initial empty migration skeleton becomes real evidence during use.
    # Validate operational records rather than requiring all history to stay empty.
    from archive_helpers import initialize

    root = initialize(tmp_path / "workspace")
    monitor = root / "data/round_01/monitoring"
    state.validate_state(state.load_state(monitor / "state.json"))
    state.read_records(monitor / "events.jsonl", state.validate_event)
    state.read_records(monitor / "runs.jsonl", state.validate_run)
    watch = yaml.safe_load((monitor / "watchlist.yaml").read_text())
    assert set(watch["questions"]) == {f"Q{i:02}" for i in range(1, 11)}
    assert watch["scan_policy"]["regular"]["lookback_hours"] == 48
    assert watch["scan_policy"]["deep"]["lookback_days"] == 7
    for q in watch["questions"].values():
        assert all(
            isinstance(q[k], list)
            for k in (
                "structured_sources",
                "unstructured_sources",
                "search_topics",
                "variables",
                "materiality_rules",
            )
        )
        if q["status"] == "needs_research":
            assert all(
                q[k] == []
                for k in (
                    "structured_sources",
                    "unstructured_sources",
                    "search_topics",
                    "variables",
                    "materiality_rules",
                )
            )
    assert isinstance(
        yaml.safe_load((monitor / "catalysts.yaml").read_text())["events"], list
    )


def test_core_cli_works_when_analysis_libraries_cannot_import(tmp_path):
    from archive_helpers import initialize

    root = initialize(tmp_path / "workspace")
    script = """
import sys
class BlockAnalysis:
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] in {'numpy','pandas','scipy','matplotlib','jupyter','ipykernel'}:
            raise ImportError('Analysis import blocked for core-only test')
sys.meta_path.insert(0, BlockAnalysis())
from marketmind.cli import main
sys.argv=['marketmind','validate','--round','1']
raise SystemExit(main())
"""
    env = dict(os.environ, PYTHONPATH=str(root / "src"))
    result = subprocess.run(
        [sys.executable, "-c", script],
        cwd=root,
        env=env,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    assert "true" in result.stdout.lower()
