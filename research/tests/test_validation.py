"""Checks numeric, probability, question and round constraints."""

from dataclasses import replace
from decimal import Decimal as D

import pytest

from marketmind.models import Forecast, decimal, timestamp
from marketmind.validation import (
    forecast_errors,
    question_errors,
    probability_errors,
    round_errors,
)


@pytest.mark.parametrize(
    "values",
    [
        (D("-0.1"), D(".5"), D(".6")),
        (D("1.1"), D(0), D("-.1")),
        (D(".2"), D(".2"), D(".2")),
        (D("NaN"), D(0), D(1)),
        (D("Infinity"), D(0), D(1)),
        (None, D(".5"), D(".5")),
    ],
)
def test_invalid_probabilities(values):
    assert probability_errors(values)


def test_unknown_probabilities_and_rounding_tolerance():
    assert probability_errors((None, None, None)) == []
    assert (
        probability_errors((D(".3333333333"), D(".3333333333"), D(".3333333333"))) == []
    )
    assert probability_errors((D(0), D(0), D(1))) == []


@pytest.mark.parametrize(
    "stake,fragment",
    [(D(249), "below minimum"), (D(2501), "above maximum"), (D(-1), "negative")],
)
def test_stake_bounds(forecast, questions, config, stake, fragment):
    assert any(
        fragment in e
        for e in forecast_errors(replace(forecast, stake=stake), questions, config)
    )


def test_wip_zero_and_maximum(forecast, questions, config):
    assert round_errors([Forecast("Q01")], questions, config) == []
    assert round_errors([replace(forecast, stake=D(2500))], questions, config) == []
    assert round_errors([forecast], questions, config, final=True)


def test_over_budget(forecast, questions, config):
    portfolio = [replace(forecast, question_id=qid, stake=D(1100)) for qid in questions]
    assert any(
        "budget exceeded" in e for e in round_errors(portfolio, questions, config)
    )


def test_exact_final_budget(forecast, questions, config):
    portfolio = [replace(forecast, question_id=qid) for qid in questions]
    assert round_errors(portfolio, questions, config, final=True) == []


def test_duplicate_and_invalid_ids(question, questions, forecast, config):
    assert any(
        "Duplicate" in e
        for e in question_errors([question, question], config, complete=False)
    )
    assert any(
        "Duplicate" in e for e in round_errors([forecast, forecast], questions, config)
    )
    assert any(
        "Invalid" in e
        for e in question_errors(
            [replace(question, question_id="Q00")], config, complete=False
        )
    )
    assert forecast_errors(replace(forecast, question_id="Q99"), questions, config)


def test_complete_round_and_required_fields(question, config):
    assert any("exactly 10" in e for e in question_errors([question], config))
    assert any(
        "wording" in e
        for e in question_errors(
            [replace(question, wording="")], config, complete=False
        )
    )


def test_precision_negative_forecast_and_confidence(forecast, questions, config):
    assert forecast_errors(replace(forecast, forecast=D("3.11")), questions, config)
    assert forecast_errors(replace(forecast, forecast=D("NaN")), questions, config)
    assert not forecast_errors(
        replace(forecast, forecast=D("-0.10"), confidence=D("66.25")), questions, config
    )
    assert forecast_errors(replace(forecast, confidence=D(101)), questions, config)
    assert forecast_errors(replace(forecast, confidence=None), questions, config)


def test_placed_trade_commitment(forecast, questions, config, time_one):
    placed = replace(
        forecast, status="submitted", submitted_at=time_one, last_updated_at=time_one
    )
    assert not forecast_errors(placed, questions, config)
    assert forecast_errors(replace(placed, stake=D(0)), questions, config, placed)
    assert forecast_errors(
        replace(placed, status="draft", submitted_at=None), questions, config, placed
    )
    assert round_errors([], questions, config, previous={"Q01": placed})


@pytest.mark.parametrize("value", [True, None, "NaN", "inf", "abc"])
def test_numeric_data_rejects_invalid_values(value):
    with pytest.raises(ValueError):
        decimal(value)


def test_timezone_required():
    with pytest.raises(ValueError, match="timezone"):
        timestamp("2020-01-02T12:00:00")
    assert timestamp("2020-01-02T12:00:00+01:00").utcoffset().total_seconds() == 3600
