"""Checks official transcription, revision integrity, recovery, lock capture and results storage."""

from pathlib import Path

from dataclasses import replace
from datetime import timedelta
from decimal import Decimal as D
import csv
import json

import pytest
import yaml

from marketmind.models import Result
from marketmind import storage
from marketmind.storage import (
    capture_lock,
    checked_results,
    load_state,
    read_forecasts,
    read_revisions,
    rebuild_snapshot,
    record_observed_payout,
    record_result,
    record_revision,
)


def test_round_one_transcription_and_blank_initial_state(tmp_path):
    from pathlib import Path

    from archive_helpers import initialize

    root = initialize(tmp_path / "workspace")
    path, config, metadata, questions, current, revisions = load_state(root, 1)
    assert list(questions) == [f"Q{i:02d}" for i in range(1, 11)]
    assert questions["Q01"].payout.bullseye_tolerance == D(".11")
    assert questions["Q04"].payout.bullseye_tolerance == D(".62")
    assert questions["Q08"].payout.bullseye_payout_at_reference_stake == 3500
    assert questions["Q09"].scheduled_at.utcoffset().total_seconds() == -5 * 3600
    assert not metadata["lock_time_confirmed"]
    assert all(f.forecast is None and f.stake == 0 for f in current.values())
    assert revisions == []
    assert checked_results(path, questions, config) == ([], {})
    assert len(list((path / "research").glob("*.qmd"))) == 10
    # Both final rounds now have their actual official-question intake.
    assert (root / "data/round_05/questions.yaml").exists()
    assert (root / "data/round_06/questions.yaml").exists()


def test_append_preserves_prefix_and_exact_values(repository, forecast, time_one):
    path = repository / "data/round_01"
    first = record_revision(
        repository, 1, replace(forecast, confidence=D("66.250")), "Initial", at=time_one
    )
    prefix = (path / "revisions.jsonl").read_bytes()
    second = record_revision(
        repository,
        1,
        replace(first.decision, forecast=D("3.2")),
        "New evidence",
        at=time_one + timedelta(days=1),
    )
    assert (path / "revisions.jsonl").read_bytes().startswith(prefix)
    history = read_revisions(path / "revisions.jsonl")
    assert len(history) == 2
    assert history[0].decision.forecast == D("3.1")
    assert str(history[0].decision.confidence) == "66.250"
    assert history[1].previous_hash == history[0].record_hash
    assert load_state(repository, 1)[4]["Q01"].forecast == D("3.2")


def test_validation_failure_does_not_append(repository, forecast, time_one):
    path = repository / "data/round_01/revisions.jsonl"
    with pytest.raises(ValueError):
        record_revision(
            repository,
            1,
            replace(forecast, p_miss=D(".5")),
            "Invalid probabilities",
            at=time_one,
        )
    assert path.read_text() == ""
    with pytest.raises(ValueError, match="reason"):
        record_revision(repository, 1, forecast, " ", at=time_one)
    assert path.read_text() == ""


def test_timestamps_and_commitment(repository, forecast, time_one):
    placed = replace(forecast, status="submitted")
    first = record_revision(repository, 1, placed, "Actually placed", at=time_one)
    with pytest.raises(ValueError, match="strictly increase"):
        record_revision(repository, 1, first.decision, "Same time", at=time_one)
    with pytest.raises(ValueError, match="removed"):
        record_revision(
            repository,
            1,
            replace(first.decision, stake=D(0)),
            "Remove",
            at=time_one + timedelta(hours=1),
        )
    assert len(load_state(repository, 1)[5]) == 1


def test_interrupted_snapshot_is_detected_and_rebuilt(
    repository, forecast, time_one, monkeypatch
):
    real = storage._atomic_write

    def fail(*args):
        raise OSError("Synthetic interrupted snapshot write")

    monkeypatch.setattr(storage, "_atomic_write", fail)
    with pytest.raises(OSError):
        record_revision(
            repository, 1, forecast, "Preserve despite interruption", at=time_one
        )
    assert len(read_revisions(repository / "data/round_01/revisions.jsonl")) == 1
    with pytest.raises(ValueError, match="differs"):
        load_state(repository, 1)
    monkeypatch.setattr(storage, "_atomic_write", real)
    rebuild_snapshot(repository, 1)
    assert load_state(repository, 1)[4]["Q01"].forecast == forecast.forecast


def test_detects_history_modification_and_truncation(repository, forecast, time_one):
    record_revision(repository, 1, forecast, "Initial", at=time_one)
    log = repository / "data/round_01/revisions.jsonl"
    contents = log.read_text()
    log.write_text(contents.replace('"forecast": "3.1"', '"forecast": "3.2"'))
    with pytest.raises(ValueError, match="integrity"):
        read_revisions(log)
    log.write_text(contents.rstrip("\n"))
    with pytest.raises(ValueError, match="Truncated"):
        read_revisions(log)


def test_guard_refuses_concurrent_writer(repository, forecast, time_one):
    (repository / "data/round_01/.marketmind.lock").write_text("Synthetic busy writer")
    with pytest.raises(ValueError, match="Another writer"):
        record_revision(repository, 1, forecast, "Initial", at=time_one)
    assert (repository / "data/round_01/revisions.jsonl").read_text() == ""


def test_lock_and_resolution_uses_submission(repository, forecast, time_one):
    first = record_revision(
        repository, 1, replace(forecast, status="submitted"), "Placed", at=time_one
    )
    record_revision(
        repository,
        1,
        replace(first.decision, forecast=D("3.2")),
        "Edited on website",
        at=time_one + timedelta(hours=1),
    )
    lock_at = time_one + timedelta(days=1)
    capture_lock(repository, 1, lock_at)
    with pytest.raises(ValueError, match="lock"):
        record_revision(
            repository, 1, first.decision, "Late", at=lock_at + timedelta(hours=1)
        )
    result = record_result(
        repository,
        1,
        Result(
            "Q01",
            D("3.3"),
            lock_at + timedelta(days=1),
            "Synthetic official source",
            payout=D(2500),
        ),
    )
    assert result.absolute_error == D(".1")
    assert result.bullseye_hit and not result.partial_hit and not result.miss
    assert result.net_profit is None
    with pytest.raises(ValueError, match="already recorded"):
        record_result(repository, 1, result)
    path, config, _, questions, _, _ = load_state(repository, 1)
    results, locked = checked_results(path, questions, config)
    assert locked["Q01"].forecast == D("3.2")
    assert results == [result]


def test_draft_and_future_locks_refused(repository, forecast, time_one):
    record_revision(repository, 1, forecast, "Tentative", at=time_one)
    with pytest.raises(ValueError, match="tentative"):
        capture_lock(repository, 1, time_one + timedelta(days=1))
    from datetime import datetime, timezone

    with pytest.raises(ValueError, match="future"):
        capture_lock(repository, 1, datetime.now(timezone.utc) + timedelta(days=1))


def test_confirmed_lock_blocks_late_decisions(repository, forecast, time_one):
    yaml_path = repository / "data/round_01/questions.yaml"
    data = yaml.safe_load(yaml_path.read_text())
    data["round"].update(
        lock_time_confirmed=True, confirmed_lock_at=time_one.isoformat()
    )
    yaml_path.write_text(yaml.safe_dump(data))
    with pytest.raises(ValueError, match="confirmed round lock"):
        record_revision(repository, 1, forecast, "Late", at=time_one)


def test_duplicate_yaml_and_csv_fields_refused(repository):
    yaml_path = repository / "config/competition.yaml"
    original = yaml_path.read_text()
    yaml_path.write_text(original + "\ncompetition: {}\n")
    with pytest.raises(ValueError, match="Duplicate YAML"):
        load_state(repository, 1)
    yaml_path.write_text(original)
    csv_path = repository / "data/round_01/forecasts.csv"
    csv_path.write_text(
        csv_path.read_text().replace(
            "question_id,", "question_id,unrecognized_column,", 1
        )
    )
    with pytest.raises(ValueError, match="Unexpected columns"):
        read_forecasts(csv_path)


def test_result_requires_lock_and_official_source(repository, forecast, time_one):
    result = Result("Q01", D("3.2"), time_one + timedelta(days=2), "Synthetic source")
    with pytest.raises(FileNotFoundError):
        record_result(repository, 1, result)
    record_revision(
        repository, 1, replace(forecast, status="submitted"), "Placed", at=time_one
    )
    capture_lock(repository, 1, time_one + timedelta(days=1))
    with pytest.raises(ValueError, match="source"):
        record_result(repository, 1, replace(result, resolution_source=""))
    with pytest.raises(ValueError, match="negative"):
        record_result(repository, 1, replace(result, payout=D(-1)))


def test_payout_can_arrive_later_without_replacing_actual(
    repository, forecast, time_one
):
    record_revision(
        repository, 1, replace(forecast, status="submitted"), "Placed", at=time_one
    )
    capture_lock(repository, 1, time_one + timedelta(days=1))
    original = record_result(
        repository,
        1,
        Result(
            "Q01", D("3.2"), time_one + timedelta(days=2), "Synthetic official release"
        ),
    )
    updated = record_observed_payout(
        repository, 1, "Q01", D(2500), "Synthetic observed interface payout"
    )
    assert updated.actual_outcome == original.actual_outcome
    assert updated.resolved_at == original.resolved_at
    assert updated.resolution_source == original.resolution_source
    assert "observed interface payout" in updated.notes
    assert updated.payout == 2500
    with pytest.raises(ValueError, match="already recorded"):
        record_observed_payout(repository, 1, "Q01", D(2501), "Replacement")


def test_new_confirmation_refreshes_only_derived_values(repository, forecast, time_one):
    record_revision(
        repository, 1, replace(forecast, status="submitted"), "Placed", at=time_one
    )
    capture_lock(repository, 1, time_one + timedelta(days=1))
    original = record_result(
        repository,
        1,
        Result(
            "Q01",
            D("3.2"),
            time_one + timedelta(days=2),
            "Synthetic official release",
            payout=D(2500),
        ),
    )
    log = repository / "data/round_01/revisions.jsonl"
    history = log.read_bytes()
    question_file = repository / "data/round_01/questions.yaml"
    data = yaml.safe_load(question_file.read_text())
    data["questions"][0]["payout"].update(
        payout_semantics="gross", semantics_confirmation_source="Synthetic confirmation"
    )
    question_file.write_text(yaml.safe_dump(data))
    rebuild_snapshot(repository, 1, include_results=True)
    path, config, _, questions, current, _ = load_state(repository, 1)
    results, _ = checked_results(path, questions, config)
    assert results[0].net_profit == 1500
    assert results[0].actual_outcome == original.actual_outcome
    assert current["Q01"].expected_profit == D("592.50")
    assert log.read_bytes() == history


def test_false_is_not_a_stake():
    from marketmind.models import Forecast

    with pytest.raises(ValueError):
        Forecast.from_mapping({"question_id": "Q01", "stake": False})


def test_round_two_intake_has_blank_decisions_and_unknown_mechanics(tmp_path):
    from archive_helpers import initialize

    root = initialize(tmp_path / "workspace")
    path, config, metadata, questions, current, revisions = load_state(root, 2)
    assert len(questions) == 10
    assert questions["Q04"].payout.bullseye_tolerance == D("1.6")
    assert questions["Q01"].forecast_decimal_places == 1
    assert all(
        f.forecast is None and f.stake == 0 and f.confidence is None
        for f in current.values()
    )
    assert revisions == [] and not metadata["lock_time_confirmed"]
    assert all(
        q.payout.payout_semantics == "unknown" and not q.payout.scaling_confirmed
        for q in questions.values()
    )
