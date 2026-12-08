"""Provides simple historical and rolling point-prediction baselines."""

from decimal import Decimal
from statistics import median

from ..models import decimal


def _values(values):
    result = tuple(decimal(value) for value in values)
    if not result:
        raise ValueError("At least one observation is required")
    return result


def _window(values, window):
    if type(window) is not int or window < 1:
        raise ValueError("Window must be a positive integer")
    result = _values(values)
    if len(result) < window:
        raise ValueError("Insufficient observations for the requested window")
    return result[-window:]


def last_observation(values):
    return _values(values)[-1]


def historical_mean(values):
    values = _values(values)
    return sum(values, Decimal(0)) / len(values)


def historical_median(values):
    return median(_values(values))


def rolling_mean(values, window):
    return historical_mean(_window(values, window))


def rolling_median(values, window):
    return historical_median(_window(values, window))


def empirical_change(values):
    """One-step point baseline: last level plus mean adjacent change.

    Requires comparable, equally spaced observations; no horizon extrapolation.
    """
    values = _values(values)
    if len(values) < 2:
        raise ValueError("At least two observations are required")
    changes = tuple(b - a for a, b in zip(values, values[1:]))
    return values[-1] + historical_mean(changes)
