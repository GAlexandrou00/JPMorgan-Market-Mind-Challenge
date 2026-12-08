"""Checks exact tolerance boundaries and evidence-gated payout calculations."""

from dataclasses import replace
from decimal import Decimal as D

import pytest

from marketmind.scoring import (
    UnsupportedMechanic,
    classify_outcome,
    displayed_payouts,
    expected_value,
    gross_and_profit,
    payout_for_event,
)
from marketmind.validation import ValidationError


@pytest.mark.parametrize(
    "actual,event",
    [
        ("3.21", "bullseye"),
        ("2.99", "bullseye"),
        ("3.3", "partial_only"),
        ("2.9", "partial_only"),
        ("3.300001", "miss"),
    ],
)
def test_decimal_boundaries(payout, actual, event):
    assert classify_outcome(D("3.1"), D(actual), payout) == event


def test_reference_stake_does_not_require_scaling(forecast, payout):
    ev = expected_value(forecast, payout)
    assert ev.expected_displayed_payout == D("1592.50")
    assert ev.expected_gross_payout is None
    assert ev.expected_profit is None
    assert "unconfirmed" in ev.unavailable_reason


def test_unconfirmed_scaling_refused(forecast, payout):
    with pytest.raises(UnsupportedMechanic, match="scaling"):
        expected_value(replace(forecast, stake=D(1250)), payout)
    assert payout_for_event(payout, D(1250), "miss") == 0


def test_confirmed_proportional_gross(forecast, payout):
    confirmed = replace(
        payout,
        scaling_confirmed=True,
        scaling_rule="proportional",
        scaling_confirmation_source="Synthetic evidence",
        payout_semantics="gross",
        semantics_confirmation_source="Synthetic evidence",
    )
    ev = expected_value(replace(forecast, stake=D(1250)), confirmed)
    assert ev.expected_gross_payout == D("1990.625")
    assert ev.expected_profit == D("740.625")


def test_profit_display_does_not_refund_missed_stake(forecast, payout):
    confirmed = replace(
        payout,
        payout_semantics="profit",
        semantics_confirmation_source="Synthetic evidence",
    )
    ev = expected_value(forecast, confirmed)
    assert ev.expected_profit == D("1322.50")
    assert ev.expected_gross_payout == D("2322.50")
    assert gross_and_profit(D(0), D(1000), "miss", payout) == (D(0), D(-1000))


def test_missing_probabilities_and_bad_config(forecast, payout):
    with pytest.raises(UnsupportedMechanic, match="probabilities"):
        expected_value(
            replace(forecast, p_bullseye=None, p_partial_only=None, p_miss=None), payout
        )
    with pytest.raises(ValidationError):
        displayed_payouts(
            replace(payout, scaling_confirmed=True, scaling_rule="proportional"),
            D(1250),
        )
    with pytest.raises(ValidationError):
        expected_value(forecast, replace(payout, payout_semantics="gross"))
    with pytest.raises(ValidationError):
        expected_value(replace(forecast, p_miss=D(".5")), payout)
    with pytest.raises(ValueError):
        displayed_payouts(payout, D(-1))
