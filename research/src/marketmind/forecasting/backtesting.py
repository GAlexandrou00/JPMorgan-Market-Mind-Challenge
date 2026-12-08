"""Provides availability-aware rolling-origin splits, model comparisons and error metrics."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Callable, Iterable, Mapping

from ..models import decimal, timestamp


@dataclass(frozen=True)
class Observation:
    """A historical vintage. Later versions may share observed_at.

    available_at is when this exact value was obtainable, not its reference date.
    """

    observed_at: datetime
    available_at: datetime
    value: Decimal

    def __post_init__(self):
        object.__setattr__(self, "observed_at", timestamp(self.observed_at))
        object.__setattr__(self, "available_at", timestamp(self.available_at))
        object.__setattr__(self, "value", decimal(self.value))
        if self.available_at < self.observed_at:
            raise ValueError("Observation availability cannot precede observation time")


@dataclass(frozen=True)
class Target:
    cutoff: datetime
    observed_at: datetime
    actual: Decimal

    def __post_init__(self):
        object.__setattr__(self, "cutoff", timestamp(self.cutoff))
        object.__setattr__(self, "observed_at", timestamp(self.observed_at))
        object.__setattr__(self, "actual", decimal(self.actual))
        if self.cutoff >= self.observed_at:
            raise ValueError("Forecast cutoff must precede target observation")


@dataclass(frozen=True)
class Fold:
    train: tuple[Observation, ...]
    target: Target


def rolling_origin_splits(
    observations: Iterable[Observation],
    targets: Iterable[Target],
    *,
    min_train=1,
    window=None,
):
    """Expanding by default; window chooses the latest N available observation dates.

    Latest available vintage per observed_at wins. Ambiguous duplicate vintages fail.
    A value available exactly at cutoff is included; callers must use actual receipt
    time and move cutoff earlier if publication ordering is uncertain.
    """
    if type(min_train) is not int or min_train < 1:
        raise ValueError("min_train must be a positive integer")
    if window is not None and (type(window) is not int or window < min_train):
        raise ValueError("Window must be an integer at least min_train")
    observations, targets = tuple(observations), tuple(targets)
    seen = set()
    for observation in observations:
        key = (observation.observed_at, observation.available_at)
        if key in seen:
            raise ValueError("Duplicate observation vintage")
        seen.add(key)
    if any(b.cutoff <= a.cutoff for a, b in zip(targets, targets[1:])):
        raise ValueError("Target cutoffs must increase strictly")
    folds = []
    for target in targets:
        available = {}
        for observation in observations:
            if (
                observation.observed_at <= target.cutoff
                and observation.available_at <= target.cutoff
            ):
                old = available.get(observation.observed_at)
                if old is None or observation.available_at > old.available_at:
                    available[observation.observed_at] = observation
        train = tuple(available[key] for key in sorted(available))
        if window is not None:
            train = train[-window:]
        if len(train) >= min_train:
            folds.append(Fold(train, target))
    return tuple(folds)


def expanding_window_splits(observations, targets, *, min_train=1):
    return rolling_origin_splits(observations, targets, min_train=min_train)


def rolling_window_splits(observations, targets, *, window, min_train=1):
    return rolling_origin_splits(
        observations, targets, min_train=min_train, window=window
    )


def error_metrics(actuals, predictions):
    """Bias is prediction minus actual; metrics require comparable target units."""
    actuals = tuple(decimal(a) for a in actuals)
    predictions = tuple(decimal(p) for p in predictions)
    if not actuals or len(actuals) != len(predictions):
        raise ValueError("Matching nonempty actuals and predictions required")
    errors = tuple(p - a for a, p in zip(actuals, predictions))
    n = len(errors)
    return {
        "count": n,
        "mae": sum(map(abs, errors), Decimal(0)) / n,
        "rmse": (sum((e * e for e in errors), Decimal(0)) / n).sqrt(),
        "bias": sum(errors, Decimal(0)) / n,
    }


def evaluate(
    observations, targets, models: Mapping[str, Callable], *, min_train=1, window=None
):
    """Evaluate all supplied models on the same folds.

    Callback receives ONLY available training vintages, cutoff and target time.
    It must fit transformations within that fold. Closures/external data can still
    leak; this utility cannot police them. Actuals are withheld until prediction.
    """
    if not models or any(
        not isinstance(label, str) or not label.strip() for label in models
    ):
        raise ValueError("Explicit model labels required")
    targets = tuple(targets)
    folds = rolling_origin_splits(
        observations, targets, min_train=min_train, window=window
    )
    if not folds:
        raise ValueError("No eligible evaluation folds")
    result = {}
    for label, model in models.items():
        predictions = tuple(
            decimal(model(f.train, f.target.cutoff, f.target.observed_at))
            for f in folds
        )
        result[label] = {
            "metrics": error_metrics([f.target.actual for f in folds], predictions),
            "predictions": predictions,
            "cutoffs": tuple(f.target.cutoff for f in folds),
            "train_counts": tuple(len(f.train) for f in folds),
            "requested_count": len(targets),
            "evaluated_count": len(folds),
        }
    return result
