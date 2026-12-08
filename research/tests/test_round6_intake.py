"""Checks Round 6 screenshot definitions, provenance, conversions and zero-decision intake state."""

from decimal import Decimal as D
import hashlib
import json
from pathlib import Path

from marketmind.storage import checked_results, load_state, read_yaml


ROOT = Path(__file__).resolve().parents[1]


def test_round6_workspace_starts_without_decisions(tmp_path):
    from archive_helpers import initialize

    root = initialize(tmp_path / "workspace")
    path, config, metadata, questions, current, revisions = load_state(root, 6)
    assert list(questions) == [f"Q{i:02d}" for i in range(1, 11)]
    assert metadata["complete"]
    assert metadata["competition_started_at"] is None
    assert "not official competition start" in metadata["started_at_kind"]
    assert metadata["expected_lock_at"] is None
    assert metadata["confirmed_lock_at"] is None
    assert not metadata["lock_time_confirmed"]
    assert all(
        f.forecast is None
        and f.stake == 0
        and f.confidence is None
        and f.status == "draft"
        and f.submitted_at is None
        for f in current.values()
    )
    assert revisions == []
    assert checked_results(path, questions, config) == ([], {})
    assert len(list((path / "research").glob("*.qmd"))) == 10
    assert not (path / "lock.json").exists()
    assert not (path / "model_outputs").exists()


def test_round6_exact_bands_precision_and_reference_payouts():
    from marketmind.storage import load_questions, load_config

    _, questions = load_questions(ROOT / "rounds/round_06", load_config(ROOT))
    expected = [
        (2, ".14", ".25", 2500, 1750),
        (1, ".11", ".2", 2500, 1750),
        (1, ".39", "3", 3500, 2250),
        (1, "3.1", "10", 3000, 2000),
        (0, "10000", "18000", 2500, 1750),
        (0, "19", "60", 3000, 2000),
        (0, "60", "450", 3500, 2250),
        (2, "1.25", "2.2", 2500, 1750),
        (0, "1.2", "4", 3000, 2000),
        (0, "1.7", "3", 2500, 1750),
    ]
    for question, (precision, bull, partial, bull_coins, partial_coins) in zip(
        questions.values(), expected
    ):
        assert question.forecast_decimal_places == precision
        payout = question.payout
        assert payout.bullseye_tolerance == D(bull)
        assert payout.partial_tolerance == D(partial)
        assert payout.reference_stake == 1000
        assert payout.bullseye_payout_at_reference_stake == bull_coins
        assert payout.partial_payout_at_reference_stake == partial_coins
        assert payout.miss_payout_at_reference_stake == 0
        assert not payout.scaling_confirmed
        assert payout.payout_semantics == "unknown"


def test_round6_resolution_distinctions_and_timezones():
    data = json.loads((ROOT / "rounds/round_06/questions.json").read_text())
    questions = {q["question_id"]: q for q in data["questions"]}
    from marketmind.storage import load_questions, load_config

    _, parsed = load_questions(ROOT / "rounds/round_06", load_config(ROOT))
    assert all(
        questions[q]["resolution"]["first_publication_only"]
        for q in ("Q01", "Q02", "Q06")
    )
    assert questions["Q03"]["resolution"]["included"] == ["Presidents’ Barrel"]
    assert questions["Q03"]["resolution"]["excluded"] == ["Buyers’ premium"]
    assert questions["Q05"]["resolution"]["baseline_report_date"] == "2026-11-11"
    assert (
        "Most recent report before"
        in questions["Q05"]["resolution"]["baseline_fallback"]
    )
    assert questions["Q06"]["resolution"]["excluded"] == ["Hong Kong", "Taiwan"]
    assert (
        "Divide original reported value by 10"
        in questions["Q07"]["resolution"]["conversion_to_answer_unit"]
    )
    assert questions["Q07"]["resolution"]["reference_period_start"] == "2026-11-08"
    assert questions["Q07"]["resolution"]["reference_period_end"] == "2026-11-14"
    assert questions["Q08"]["resolution"]["excluded"] == [
        "Additional expanded-menu items"
    ]
    assert questions["Q09"]["resolution"]["window_start"] == "2026-11-12T00:00:00+01:00"
    assert "EU counts as one Party" in questions["Q09"]["resolution"]["counting_rule"]
    assert questions["Q10"]["resolution"]["very_small_deal_cutoff"] is None
    assert questions["Q10"]["consensus_forecast_published"] is None
    assert parsed["Q01"].scheduled_at.utcoffset().total_seconds() == 19800
    assert parsed["Q02"].scheduled_at.utcoffset().total_seconds() == -18000
    assert parsed["Q07"].scheduled_at.utcoffset().total_seconds() == 32400
    assert parsed["Q09"].scheduled_at.hour == 12
    assert parsed["Q10"].scheduled_at.hour == 18


def test_round6_exact_source_fields():
    data = json.loads((ROOT / "rounds/round_06/questions.json").read_text())
    for q in data["questions"]:
        assert len(q["background_exact"]) == 4
        assert q["confidence_required"] and q["confidence_range"] == [0, 100]
        assert q["confidence_initial_status_exact"] == "Not set — drag to answer"
        assert q["input_exact"].startswith("Enter your prediction")
