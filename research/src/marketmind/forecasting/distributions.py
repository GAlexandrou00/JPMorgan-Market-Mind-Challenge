"""Provides finite weighted empirical distributions, CDFs, quantiles and point-plus-error samples."""

from dataclasses import dataclass
from decimal import Decimal

from ..models import decimal


def normalize_weights(weights):
    """Explicit normalization; the largest weight absorbs Decimal rounding."""
    weights = tuple(decimal(w) for w in weights)
    if not weights or any(w < 0 for w in weights):
        raise ValueError("Nonempty nonnegative weights required")
    total = sum(weights, Decimal(0))
    if total <= 0:
        raise ValueError("Positive total weight required")
    result = [w / total for w in weights]
    pivot = max(range(len(weights)), key=weights.__getitem__)
    result[pivot] = Decimal(1) - sum(result[:pivot] + result[pivot + 1 :], Decimal(0))
    return tuple(result)


@dataclass(frozen=True)
class DiscreteDistribution:
    values: tuple[Decimal, ...]
    weights: tuple[Decimal, ...]

    def __post_init__(self):
        values = tuple(decimal(v) for v in self.values)
        weights = tuple(decimal(w) for w in self.weights)
        if not values or len(values) != len(weights):
            raise ValueError("Matching nonempty values and weights required")
        if any(w < 0 for w in weights) or sum(weights, Decimal(0)) != 1:
            raise ValueError("Weights must be nonnegative and sum exactly to one")
        object.__setattr__(self, "values", values)
        object.__setattr__(self, "weights", weights)

    @classmethod
    def from_weights(cls, values, weights, *, normalize=False):
        return cls(
            tuple(values), normalize_weights(weights) if normalize else tuple(weights)
        )

    def cdf(self, value):
        value = decimal(value)
        return sum(
            (w for v, w in zip(self.values, self.weights) if v <= value), Decimal(0)
        )

    def probability_between(self, lower, upper, *, inclusive=True):
        """Closed interval by default; inclusive=False means both endpoints open."""
        lower, upper = decimal(lower), decimal(upper)
        if lower > upper or type(inclusive) is not bool:
            raise ValueError("Invalid interval")
        return sum(
            (
                w
                for v, w in zip(self.values, self.weights)
                if (lower <= v <= upper if inclusive else lower < v < upper)
            ),
            Decimal(0),
        )

    def quantile(self, probability):
        """Inverse empirical CDF; q=0 returns the smallest positive-mass value."""
        probability = decimal(probability)
        if not 0 <= probability <= 1:
            raise ValueError("Quantile probability must be in [0,1]")
        points = sorted((v, w) for v, w in zip(self.values, self.weights) if w > 0)
        cumulative = Decimal(0)
        for value, weight in points:
            cumulative += weight
            if cumulative >= probability:
                return value
        return points[-1][0]


def empirical_distribution(samples):
    samples = tuple(samples)
    return DiscreteDistribution.from_weights(
        samples, [1] * len(samples), normalize=True
    )


def point_forecast_with_errors(point_forecast, errors):
    """Errors must be actual minus vintage prediction for comparable targets/horizons.

    No centering, rescaling, independence or Normality is assumed by this function.
    """
    point = decimal(point_forecast)
    return empirical_distribution(point + decimal(error) for error in errors)
