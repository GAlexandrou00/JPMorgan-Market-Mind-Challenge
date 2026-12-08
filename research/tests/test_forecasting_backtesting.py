"""Checks historical cutoffs, delayed releases, revisions and evaluation metrics."""

from datetime import datetime, timezone
from decimal import Decimal
import pytest
from marketmind.forecasting.backtesting import (
    Observation,
    Target,
    expanding_window_splits,
    rolling_window_splits,
    error_metrics,
    evaluate,
)


def t(day):
    return datetime(2020, 1, day, tzinfo=timezone.utc)


def inputs():
    # Vintage value for Jan 1 is revised on Jan 5; Jan 2 release is delayed.
    return [
        Observation(t(1), t(1), 1),
        Observation(t(1), t(5), 100),
        Observation(t(2), t(4), 2),
        Observation(t(3), t(3), 3),
        Observation(t(7), t(7), 999),
    ]


def test_expanding_and_rolling_exclude_future_and_unavailable_vintages():
    targets = [Target(t(2), t(3), 3), Target(t(4), t(5), 4), Target(t(6), t(7), 6)]
    folds = expanding_window_splits(inputs(), targets)
    assert [[o.value for o in f.train] for f in folds] == [[1], [1, 2, 3], [100, 2, 3]]
    rolling = rolling_window_splits(inputs(), targets, window=2)
    assert [[o.value for o in f.train] for f in rolling] == [[1], [2, 3], [2, 3]]
    for fold in folds:
        assert all(
            o.observed_at <= fold.target.cutoff and o.available_at <= fold.target.cutoff
            for o in fold.train
        )


def test_callbacks_receive_only_as_of_training_and_shared_comparison_counts():
    seen = []

    def last(train, cutoff, target_time):
        assert all(o.available_at <= cutoff and o.observed_at <= cutoff for o in train)
        assert target_time > cutoff
        seen.append([o.value for o in train])
        return train[-1].value

    targets = [Target(t(2), t(3), 3), Target(t(4), t(5), 4)]
    result = evaluate(
        inputs(),
        iter(targets),
        {
            "last": last,
            "mean": lambda train, c, y: sum(o.value for o in train) / len(train),
        },
    )
    assert seen == [[1], [1, 2, 3]]
    assert result["last"]["metrics"] == {
        "count": 2,
        "mae": Decimal("1.5"),
        "rmse": Decimal("2.5").sqrt(),
        "bias": Decimal("-1.5"),
    }
    assert result["mean"]["train_counts"] == result["last"]["train_counts"] == (1, 3)
    assert result["last"]["requested_count"] == 2
    assert result["last"]["evaluated_count"] == 2
    restricted = evaluate(inputs(), targets, {"last": last}, min_train=2)
    assert restricted["last"]["evaluated_count"] == 1
    assert restricted["last"]["requested_count"] == 2


def test_future_value_does_not_change_earlier_prediction():
    target = [Target(t(2), t(3), 0)]
    model = {"last": lambda train, c, y: train[-1].value}
    original = evaluate(inputs(), target, model)
    changed = evaluate(inputs() + [Observation(t(2), t(8), -999999)], target, model)
    assert original == changed


@pytest.mark.parametrize(
    "actual,predicted", [([], []), ([1], []), ([float("inf")], [1]), ([1], [True])]
)
def test_invalid_metrics(actual, predicted):
    with pytest.raises(ValueError):
        error_metrics(actual, predicted)


def test_invalid_time_and_split_inputs():
    with pytest.raises(ValueError):
        Observation("2020-01-01", t(2), 1)
    with pytest.raises(ValueError):
        Observation(t(2), t(1), 1)
    with pytest.raises(ValueError):
        Target(t(2), t(2), 1)
    target = [Target(t(4), t(5), 1)]
    with pytest.raises(ValueError):
        expanding_window_splits([inputs()[0], inputs()[0]], target)
    with pytest.raises(ValueError):
        expanding_window_splits(inputs(), target * 2)
    with pytest.raises(ValueError):
        rolling_window_splits(inputs(), target, window=1, min_train=2)
    with pytest.raises(ValueError):
        evaluate(inputs(), target, {}, min_train=1)
    with pytest.raises(ValueError):
        evaluate([], target, {"last": lambda *a: 1})
