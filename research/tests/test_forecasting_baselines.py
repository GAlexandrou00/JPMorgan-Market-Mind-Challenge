"""Checks simple baseline values and invalid-input handling."""

from decimal import Decimal
import pytest
from marketmind.forecasting.baselines import (
    last_observation,
    historical_mean,
    historical_median,
    rolling_mean,
    rolling_median,
    empirical_change,
)


def test_baselines_have_distinct_obvious_behavior():
    values = [1, 2, 9, 4]
    assert last_observation(values) == 4
    assert historical_mean(values) == 4
    assert historical_median(values) == 3
    assert rolling_mean(values, 2) == Decimal("6.5")
    assert rolling_median(values, 3) == 4
    assert empirical_change([10, 12, 14]) == 16
    assert empirical_change([10, 8, 6]) == 4


@pytest.mark.parametrize(
    "function", [last_observation, historical_mean, historical_median, empirical_change]
)
@pytest.mark.parametrize("values", [[], [True], ["NaN"], [1, float("inf")]])
def test_invalid_values(function, values):
    with pytest.raises(ValueError):
        function(values)


@pytest.mark.parametrize("window", [0, -1, 1.5, True, 5])
@pytest.mark.parametrize("function", [rolling_mean, rolling_median])
def test_window_rejection(function, window):
    with pytest.raises(ValueError):
        function([1, 2], window)


def test_empirical_change_requires_two_observations():
    with pytest.raises(ValueError):
        empirical_change([1])
