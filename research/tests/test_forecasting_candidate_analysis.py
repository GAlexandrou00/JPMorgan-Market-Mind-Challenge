"""Verify grid restrictions, exact event partitions and stress envelopes."""

from decimal import Decimal as D
import pytest
from marketmind.forecasting.distributions import DiscreteDistribution
from marketmind.forecasting.candidate_analysis import (
    compare_candidates,
    distribution_moments,
)
from marketmind.models import PayoutDefinition


def payout():
    return PayoutDefinition(D(1000), D(".11"), D(".2"), D(2500), D(1750), D(0))


def test_shifted_bands_on_published_one_decimal_outcomes():
    law = DiscreteDistribution.from_weights(
        ["4.7", "4.8", "4.9", "5.0", "5.1", "5.2"],
        [".05", ".1", ".2", ".3", ".25", ".1"],
    )
    rows = compare_candidates({"base": law}, ["4.9", "5.0"], payout(), decimal_places=1)
    a, b = [r.by_model["base"] for r in rows]
    assert (a.bullseye, a.partial_only, a.miss) == (D(".6"), D(".3"), D(".1"))
    assert (b.bullseye, b.partial_only, b.miss) == (D(".75"), D(".2"), D(".05"))
    assert b.expected_displayed_payout == D(2225)
    assert b.gross_assumption_profit == D(1225)
    assert b.profit_display_assumption_profit == D(2175)
    assert b.partial_or_better + b.miss == 1
    assert b.outside_bullseye + b.bullseye == 1
    with pytest.raises(ValueError, match="precision"):
        compare_candidates({"base": law}, ["4.91"], payout(), decimal_places=1)


def test_tail_mass_variance_and_stress_not_dropped():
    base = DiscreteDistribution.from_weights([0, 10, 100], [D(".8"), D(".1"), D(".1")])
    stress = DiscreteDistribution.from_weights(
        [0, 10, 100], [D(".3"), D(".2"), D(".5")]
    )
    row = compare_candidates(
        {"base": base, "tail_stress": stress}, [0], payout(), decimal_places=0
    )[0]
    assert row.minimum_bullseye == D(".3")
    assert row.maximum_miss == D(".7")
    assert row.minimum_expected_displayed_payout == D(750)
    assert distribution_moments(base) == (D(11), D(889))
    assert row.by_model["base"].displayed_payout_variance == D(1000000)


def test_duplicate_answers_and_empty_models_refused():
    law = DiscreteDistribution.from_weights([0], [1])
    with pytest.raises(ValueError):
        compare_candidates({}, [0], payout(), decimal_places=0)
    with pytest.raises(ValueError):
        compare_candidates({"base": law}, ["0", "0.0"], payout(), decimal_places=0)
