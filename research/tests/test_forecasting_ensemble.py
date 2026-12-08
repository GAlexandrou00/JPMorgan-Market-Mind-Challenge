"""Checks labelled mixtures and explicit weight validation."""

from decimal import Decimal
import pytest
from marketmind.forecasting.distributions import empirical_distribution
from marketmind.forecasting.ensemble import combine


def components():
    return {
        "baseline": empirical_distribution([0]),
        "candidate": empirical_distribution([10, 20]),
    }


def test_explicit_mixture_preserves_labels_and_weights():
    result = combine(components(), {"candidate": 3, "baseline": 1}, normalize=True)
    assert result.labels == ("baseline", "candidate")
    assert result.weights == (Decimal(".25"), Decimal(".75"))
    assert result.distribution.cdf(0) == Decimal(".25")
    assert result.distribution.cdf(10) == Decimal(".625")
    assert result == combine(components(), {"baseline": ".25", "candidate": ".75"})


@pytest.mark.parametrize(
    "weights",
    [
        {},
        {"baseline": 1},
        {"baseline": -1, "candidate": 2},
        {"baseline": 0, "candidate": 0},
        {"baseline": "NaN", "candidate": 1},
        {"baseline": 1, "candidate": 3},
    ],
)
def test_no_silent_weight_fitting_or_normalization(weights):
    with pytest.raises(ValueError):
        combine(components(), weights)


def test_empty_and_invalid_components():
    with pytest.raises(ValueError):
        combine({}, {}, normalize=True)
    with pytest.raises(ValueError):
        combine({"bad": [1]}, {"bad": 1})
