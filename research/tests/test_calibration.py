"""Checks event scoring, calibration, revision comparisons and captured submissions."""

from dataclasses import replace
from datetime import timedelta
from decimal import Decimal as D

import pytest

from marketmind.calibration import (
    brier_score,
    calibration_bins,
    performance_report,
    revision_review,
    round_observations,
)
from marketmind.models import BandDefinition, ForecastRevision, Result


def test_categorical_brier_has_explicit_event():
    assert brier_score((D(1), D(0), D(0)), "bullseye") == 0
    assert brier_score((D(1), D(0), D(0)), "miss") == 2
    with pytest.raises(ValueError):
        brier_score((D(1), D(0), D(0)), "continuous_outcome")
    with pytest.raises(ValueError):
        brier_score((None, None, None), "bullseye")


def test_empty_metrics_do_not_invent_performance():
    report = performance_report([])
    assert report["overall"]["count"] == 0
    assert report["overall"]["bullseye_rate"] is None
    assert report["overall"]["mean_categorical_brier"] is None


def test_calibration_and_mixed_units(forecast, questions, time_one):
    questions = {
        **questions,
        "Q02": replace(questions["Q02"], unit="USD", analysis_category="Other"),
    }
    other = replace(
        forecast,
        question_id="Q02",
        forecast=D(10),
        confidence=D(100),
        p_bullseye=D(0),
        p_partial_only=D(0),
        p_miss=D(1),
    )
    results = [
        Result("Q01", D("3.2"), time_one, "Synthetic source", payout=D(2500)),
        Result("Q02", D(12), time_one, "Synthetic source", payout=D(0)),
    ]
    rows = round_observations(1, questions, {"Q01": forecast, "Q02": other}, results)
    report = performance_report(rows)
    assert report["overall"]["bullseye_rate"] == D(".5")
    assert report["overall"]["miss_rate"] == D(".5")
    assert set(report["overall"]["mean_absolute_error_by_unit"]) == {"percent", "USD"}
    assert report["confidence_groups"][-1]["count"] == 1
    assert report["confidence_groups"][3]["count"] == 1
    assert report["event_calibration"]["miss"][-1]["count"] == 1
    assert report["event_calibration"]["miss"][-1]["observed_frequency"] == 1
    assert report["overall"]["paired_expected_vs_observed_display_count"] == 2
    assert report["overall"]["paired_expected_vs_observed_gross_count"] == 0


def test_unsubmitted_outcomes_not_treated_as_forecasts(forecast, questions, time_one):
    assert (
        round_observations(
            1, questions, {}, [Result("Q01", D(3), time_one, "Synthetic source")]
        )
        == []
    )


@pytest.mark.parametrize("reference,width", [("ANSWER", D("2")), ("ACTUAL", D("2.4"))])
def test_error_normalization_uses_explicit_relative_band(
    forecast, questions, time_one, reference, width
):
    payout = replace(
        questions["Q01"].payout,
        band_definitions=(
            BandDefinition("RELATIVE", D(".1"), unit="FRACTION", reference=reference),
            BandDefinition("RELATIVE", D(".2"), unit="FRACTION", reference=reference),
        ),
    )
    question = replace(questions["Q01"], payout=payout)
    entry = replace(forecast, forecast=D(10))
    row = round_observations(
        1,
        {"Q01": question},
        {"Q01": entry},
        [Result("Q01", D(12), time_one, "Synthetic source")],
    )[0]
    assert row["normalization_width"] == width
    assert row["normalized_error"] == D(2) / width


def test_zero_relative_width_has_no_normalized_error(forecast, questions, time_one):
    payout = replace(
        questions["Q01"].payout,
        band_definitions=(
            BandDefinition("RELATIVE", D(".1"), unit="FRACTION", reference="ANSWER"),
            BandDefinition("RELATIVE", D(".2"), unit="FRACTION", reference="ANSWER"),
        ),
    )
    question = replace(questions["Q01"], payout=payout)
    entry = replace(forecast, forecast=D(0))
    row = round_observations(
        1,
        {"Q01": question},
        {"Q01": entry},
        [Result("Q01", D(0), time_one, "Synthetic source")],
    )[0]
    assert row["normalized_error"] is None


def test_revision_improvement_and_lock_cutoff(forecast, questions, time_one):
    first = replace(forecast, status="submitted", submitted_at=time_one)
    second = replace(first, forecast=D("3.2"))
    later = replace(second, forecast=D("3.3"))
    revisions = [
        ForecastRevision(time_one, first, "Placed"),
        ForecastRevision(time_one + timedelta(hours=1), second, "Evidence"),
        ForecastRevision(time_one + timedelta(days=2), later, "After lock"),
    ]
    result = Result("Q01", D("3.3"), time_one + timedelta(days=3), "Synthetic source")
    report = revision_review(
        revisions, questions, [result], locked_at=time_one + timedelta(days=1)
    )
    assert report["comparison_count"] == 1
    assert report["comparisons"][0]["absolute_error_improvement"] == D(".1")
    assert report["comparisons"][0]["modeled_displayed_payout_change"] == 750
    assert report["comparisons"][0]["modeled_profit_change"] is None
