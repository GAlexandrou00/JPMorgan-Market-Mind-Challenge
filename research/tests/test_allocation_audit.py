"""Protect objective alignment, missing data and payout independence."""

from decimal import Decimal as D
import pytest
from marketmind.allocation_audit import bullseye_alignment_review


def row(q, stake, b, p, m, **extra):
    return dict(
        question_id=q, stake=stake, p_bullseye=b, p_partial_only=p, p_miss=m, **extra
    )


def test_partial_heavy_expected_return_does_not_establish_bullseye_certainty():
    r = bullseye_alignment_review(
        [
            row(
                "Q1",
                1750,
                ".25",
                ".55",
                ".20",
                bullseye_reward_at_reference=3000,
                partial_reward_at_reference=2000,
            ),
            row("Q2", 1250, ".60", ".20", ".20"),
        ],
        bankroll=3000,
    )
    a = r["questions"][0]
    assert "LARGE_STAKE_SUBMAJORITY_BULLSEYE" in a["review_flags"]
    assert "REFERENCE_EXPECTATION_PARTIAL_DOMINATED" in a["review_flags"]
    assert r["expected_stake_by_event"]["bullseye"] == D("1187.50")
    assert abs(r["stake_weighted_bullseye_probability"] - D("1187.5") / 3000) < D(
        "1e-27"
    )


def test_high_central_probability_remains_flagged_when_fragile_or_uncalibrated():
    r = bullseye_alignment_review(
        [row("Q1", 2500, ".7", ".2", ".1", stress_bullseye_floor=".4")], bankroll=2500
    )
    flags = r["questions"][0]["review_flags"]
    assert "LARGE_STAKE_SUBMAJORITY_BULLSEYE" not in flags
    assert "LARGE_STAKE_SUBMAJORITY_UNDER_STRESS" in flags
    assert "LARGE_STAKE_UNCALIBRATED_PROBABILITY" in flags


def test_pending_outcomes_do_not_enter_ex_ante_plan_review():
    a = row("Q1", 1000, ".6", ".2", ".2", actual_event="pending")
    b = {**a, "actual_event": "miss"}
    assert bullseye_alignment_review([a], bankroll=1000) == bullseye_alignment_review(
        [b], bankroll=1000
    )


def test_missing_probabilities_are_unknown_not_zero_and_zero_stake_is_harmless():
    r = bullseye_alignment_review([row("Q1", 1000, None, None, None)], bankroll=1000)
    assert r["expected_stake_by_event"] is None
    assert "LARGE_STAKE_BULLSEYE_UNKNOWN" in r["questions"][0]["review_flags"]
    r = bullseye_alignment_review([row("Q1", 0, None, None, None)], bankroll=1000)
    assert r["stake_weighted_bullseye_probability"] is None


@pytest.mark.parametrize(
    "rows,budget",
    [
        ([row("Q1", 1, ".8", ".3", "0")], 1),
        ([row("Q1", 1, True, 0, 0)], 1),
        ([row("Q1", -1, ".5", ".3", ".2")], 1),
        ([row("Q1", 2, ".5", ".3", ".2")], 1),
        ([row("Q1", 1, ".5", ".3", ".2"), row("Q1", 1, ".5", ".3", ".2")], 2),
    ],
)
def test_invalid_plan_fails_closed(rows, budget):
    with pytest.raises(ValueError):
        bullseye_alignment_review(rows, bankroll=budget)
