from copy import deepcopy
import pytest
from marketmind.calibration import cost_matched_shadow_comparison
from marketmind.forecasting.proposal import content_hash


def corpus():
    law = {
        "type": "discrete",
        "nodes": [{"value": "0", "weight": ".8"}, {"value": "1", "weight": ".2"}],
    }
    row = dict(
        case_id="one",
        target_hash="target",
        information_cutoff="2026-10-01T09:00:00Z",
        information_hash="original-inputs",
        required_coverage_hash="primary-coverage",
        allowance=dict(requests=3, bytes=1000, compute_seconds=10, elapsed_seconds=100),
        usage=dict(requests=1, bytes=100, compute_seconds=1, elapsed_seconds=2),
        primary_loss="BRIER",
        metric_group="same-definition-count",
        status="COMPLETE",
        law=law,
        actual="0",
        freeze_receipt=dict(
            journal_ref="original-journal",
            accepted_at="2026-10-01T10:00:00Z",
            law_hash=content_hash(law),
        ),
        outcome_available_at="2026-10-02T10:00:00Z",
    )
    return dict(
        mode="PROSPECTIVE",
        arms=["BASELINE", "REVIEW"],
        rows=[row | dict(arm_id="BASELINE"), deepcopy(row) | dict(arm_id="REVIEW")],
    )


def test_real_frozen_law_losses_cost_matching_and_replay_scope():
    c = corpus()
    result = cost_matched_shadow_comparison(c)
    assert float(result["rows"][0]["loss"]) == pytest.approx(0.08)
    assert float(result["paired_losses"][0]["loss_improvement"]) == 0
    assert result["automatic_adoption"] is False
    c["mode"] = "FROZEN_REPLAY"
    assert cost_matched_shadow_comparison(c)["claim_scope"] == "FROZEN_MECHANICS_ONLY"


def test_shadow_does_not_hide_failed_cases_or_mismatch_costs_and_late_freezes():
    c = corpus()
    c["rows"][1]["status"] = "UNAVAILABLE"
    assert (
        cost_matched_shadow_comparison(c)["paired_losses"][0]["eligible_pair"] is False
    )
    c = corpus()
    c["rows"][1]["allowance"]["requests"] = 4
    with pytest.raises(ValueError, match="matched"):
        cost_matched_shadow_comparison(c)
    c = corpus()
    c["rows"][1]["freeze_receipt"]["accepted_at"] = "2026-10-03T09:00:00Z"
    with pytest.raises(ValueError, match="precede"):
        cost_matched_shadow_comparison(c)
