"""Checks weighted probabilities, quantiles, empirical uncertainty and exact contest bands."""

from decimal import Decimal
import pytest
from marketmind.forecasting.distributions import (
    DiscreteDistribution,
    empirical_distribution,
    normalize_weights,
    point_forecast_with_errors,
)
from marketmind.scoring import distribution_band_probabilities
from marketmind.storage import load_questions, load_config
from pathlib import Path


def test_weighted_cdf_quantile_and_intervals():
    d = DiscreteDistribution((99, 3, 1, 2), (0, ".5", ".2", ".3"))
    assert d.cdf(2) == Decimal(".5")
    assert d.quantile(0) == 1
    assert d.quantile(".2") == 1
    assert d.quantile(".21") == 2
    assert d.quantile(1) == 3
    assert d.probability_between(1, 2) == Decimal(".5")
    assert d.probability_between(1, 3, inclusive=False) == Decimal(".3")
    assert d.cdf(-1) == 0 and d.cdf(100) == 1


def test_explicit_normalization_and_empirical_shape():
    assert normalize_weights([2, 3]) == (Decimal(".4"), Decimal(".6"))
    d = empirical_distribution([1, 1, 3])
    assert sum(d.weights) == 1
    assert d.cdf(1) > Decimal(".66")
    errors = [-2, 0, 7]
    d = point_forecast_with_errors(10, errors)
    assert d.values == (Decimal(8), Decimal(10), Decimal(17))
    assert d.quantile(1) == 17  # no centering or implicit symmetric/Normal tails
    with pytest.raises(ValueError):
        DiscreteDistribution.from_weights([1, 2], [2, 3])


@pytest.mark.parametrize(
    "values,weights",
    [
        ([], []),
        ([1], []),
        ([1, 2], [1, -1]),
        ([1], [0]),
        ([1], ["NaN"]),
        ([True], [1]),
        ([float("inf")], [1]),
        ([1], [0.5]),
    ],
)
def test_invalid_distribution(values, weights):
    with pytest.raises(ValueError):
        DiscreteDistribution(tuple(values), tuple(weights))


@pytest.mark.parametrize("weights", [[], [0, 0], [-1, 2], [True], [float("inf")]])
def test_invalid_normalization(weights):
    with pytest.raises(ValueError):
        normalize_weights(weights)


@pytest.mark.parametrize("q", [-1, 2, "NaN", True])
def test_invalid_quantile(q):
    with pytest.raises(ValueError):
        empirical_distribution([1]).quantile(q)


def test_intervals_and_empty_samples_fail():
    d = empirical_distribution([1])
    for low, high in [(2, 1), ("NaN", 1)]:
        with pytest.raises(ValueError):
            d.probability_between(low, high)
    for function, args in [
        (empirical_distribution, ([],)),
        (point_forecast_with_errors, (1, [])),
    ]:
        with pytest.raises(ValueError):
            function(*args)


def test_band_transformation_reuses_exact_inclusive_boundaries():
    root = Path(__file__).resolve().parents[1]
    _, questions = load_questions(root / "rounds/round_01", load_config(root))
    payout = questions["Q01"].payout
    f = Decimal("3")
    samples = [
        f,
        f + payout.bullseye_tolerance,
        f - payout.bullseye_tolerance,
        f + payout.bullseye_tolerance + Decimal(".000000001"),
        f + payout.partial_tolerance,
        f + payout.partial_tolerance + Decimal(".000000001"),
    ]
    d = DiscreteDistribution.from_weights(samples, [1, 1, 1, 1, 1, 5], normalize=True)
    assert distribution_band_probabilities(d, f, payout) == (
        Decimal(".3"),
        Decimal(".2"),
        Decimal(".5"),
    )
