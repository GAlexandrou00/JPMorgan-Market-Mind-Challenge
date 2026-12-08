"""Exact source transforms: paired data remain paired through the real adapter."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import pytest
from marketmind.forecasting.datasets import transform_target_rows
from marketmind.forecasting.model_validation import (
    ForecastCase,
    point_baseline_evaluation,
)

T = datetime(2020, 1, 1, tzinfo=timezone.utc)
IDENTITY = {
    "expression_AST": {"op": "identity", "args": [{"component": "value", "unit": "u"}]},
    "scale": "1",
    "sign": 1,
}


def test_ratio_is_per_pair_not_ratio_of_means_and_declared_value_must_match():
    target = {
        **IDENTITY,
        "expression_AST": {
            "op": "ratio",
            "args": [{"component": "n", "unit": "u"}, {"component": "d", "unit": "u"}],
        },
    }
    rows = [
        {"row_id": "a", "components": {"n": "1", "d": "1"}},
        {"row_id": "b", "components": {"n": "9", "d": "3"}},
    ]
    result, receipt = transform_target_rows(rows, target)
    assert [Decimal(r["value"]) for r in result] == [1, 3]
    assert sum(Decimal(r["value"]) for r in result) / 2 == 2
    assert receipt["component_verified_count"] == 2
    assert receipt["input_rows_hash"] != receipt["output_rows_hash"]
    bad = deepcopy(rows)
    bad[0]["value"] = "1.5"
    with pytest.raises(ValueError, match="disagrees"):
        transform_target_rows(bad, target)
    bad[0]["components"]["d"] = "0"
    with pytest.raises(ValueError, match="Denominator"):
        transform_target_rows(bad, target)


def test_revision_sign_stage_and_release_pairing_preserved():
    row = {
        "row_id": "r",
        "earlier": {
            "value": "10",
            "stage": "OCTOBER",
            "target_period": "2020",
            "target_definition_version": "v",
            "unit": "u",
            "release_id": "oct",
        },
        "later": {
            "value": "8",
            "stage": "NOVEMBER",
            "target_period": "2020",
            "target_definition_version": "v",
            "unit": "u",
            "release_id": "nov",
        },
    }
    result, _ = transform_target_rows(
        [row], IDENTITY, adapter={"kind": "PAIRED_REVISION", "version": 1}
    )
    assert result[0]["value"] == "-2"
    bad = deepcopy(row)
    bad["later"]["target_period"] = "2021"
    with pytest.raises(ValueError, match="mismatch"):
        transform_target_rows(
            [bad], IDENTITY, adapter={"kind": "PAIRED_REVISION", "version": 1}
        )
    a = {
        "value": "2",
        "release_id": "release",
        "unit": "u",
        "revision_stage": "FIRST_REVISION",
        "target_period": "2020-02",
    }
    b = {
        "value": "-3",
        "release_id": "release",
        "unit": "u",
        "revision_stage": "SECOND_REVISION",
        "target_period": "2020-01",
    }
    row = {
        "row_id": "combined",
        "later_month_first_revision": a,
        "earlier_month_second_revision": b,
    }
    result, _ = transform_target_rows(
        [row], IDENTITY, adapter={"kind": "COMBINED_REVISION", "version": 1}
    )
    assert result[0]["value"] == "-1"
    bad = deepcopy(row)
    bad["earlier_month_second_revision"]["release_id"] = "different"
    with pytest.raises(ValueError):
        transform_target_rows(
            [bad], IDENTITY, adapter={"kind": "COMBINED_REVISION", "version": 1}
        )


def test_forecast_error_is_actual_minus_matched_available_forecast():
    common = {
        "target_definition_version": "v",
        "target_period": "2020-02",
        "target_vintage": "FIRST",
        "unit": "u",
    }
    actual = {**common, "value": "2", "available_at": "2020-03-01T00:00:00Z"}
    forecast = {
        **common,
        "forecast_value": "3",
        "forecast_available_at": "2020-02-01T00:00:00Z",
        "forecaster_id": "vendor",
        "horizon": "1month",
        "member_or_aggregate_definition": "median",
    }
    row = {
        "row_id": "r",
        "origin": "2020-02-02T00:00:00Z",
        "actual": actual,
        "forecast": forecast,
    }
    result, _ = transform_target_rows(
        [row], IDENTITY, adapter={"kind": "RELEASE_ERROR", "version": 1}
    )
    assert result[0]["value"] == "-1" and result[0]["available_at"].startswith(
        "2020-03-01"
    )
    bad = deepcopy(row)
    bad["forecast"]["forecast_available_at"] = "2020-02-03T00:00:00Z"
    with pytest.raises(ValueError, match="unavailable"):
        transform_target_rows(
            [bad], IDENTITY, adapter={"kind": "RELEASE_ERROR", "version": 1}
        )


def test_path_functional_requires_exact_resolution_and_keeps_open_denominator():
    row = {
        "row_id": "p",
        "resolution": "DAILY_OHLC",
        "functional": "RANGE_RATIO",
        "path": [
            {"open": "10", "high": "12", "low": "9", "close": "11"},
            {"open": "11", "high": "14", "low": "10", "close": "12"},
        ],
    }
    adapter = {
        "kind": "PATH_FUNCTIONAL",
        "version": 1,
        "expected_horizon": 2,
        "expected_resolution": "DAILY_OHLC",
    }
    result, _ = transform_target_rows([row], IDENTITY, adapter=adapter)
    assert result[0]["value"] == ".5" or Decimal(result[0]["value"]) == Decimal(".5")
    bad = deepcopy(row)
    bad["resolution"] = "DAILY_CLOSE"
    with pytest.raises(ValueError, match="resolution"):
        transform_target_rows([bad], IDENTITY, adapter=adapter)
    bad = deepcopy(row)
    bad["path"][1]["low"] = "20"
    with pytest.raises(ValueError, match="OHLC"):
        transform_target_rows([bad], IDENTITY, adapter=adapter)


def test_precomputed_nonidentity_needs_explicit_reference_not_fake_paired_claim():
    target = {
        **IDENTITY,
        "expression_AST": {
            "op": "signed_difference",
            "args": [{"component": "a", "unit": "u"}, {"component": "b", "unit": "u"}],
        },
    }
    with pytest.raises(ValueError, match="components"):
        transform_target_rows([{"row_id": "r", "value": "2"}], target)
    rows, receipt = transform_target_rows(
        [
            {
                "row_id": "r",
                "value": "2",
                "transform_ref": "source:exact-paired-transform",
            }
        ],
        target,
    )
    assert receipt["component_verified_count"] == 0 and receipt["precomputed_rows"] == 1
    assert rows[0]["transform_method"] == "PRECOMPUTED_WITH_SOURCE_TRANSFORM_REF"


def test_level_baselines_never_treat_residuals_as_levels_or_mix_different_horizons():
    cases = [
        ForecastCase(
            str(i),
            T + timedelta(days=i),
            T + timedelta(days=i, hours=1),
            str(100 + i),
            "100",
            target_definition_hash="target",
            resolver_id="publisher",
            horizon_id="1day",
            target_vintage="FIRST",
        )
        for i in range(5)
    ]
    result = point_baseline_evaluation(cases, cutoff=T + timedelta(days=10))
    assert result["n"] == 4 and result["target_source_horizon_verified"]
    assert result["rows"][0]["predictions"]["last"] == "100"
    assert result["metrics"]["last"]["bias"] == -1
    from dataclasses import replace

    mixed = cases + [replace(cases[-1], case_id="other", horizon_id="1month")]
    assert point_baseline_evaluation(mixed, cutoff=T + timedelta(days=10))["n"] == 4
    with pytest.raises(ValueError, match="Duplicate"):
        point_baseline_evaluation(cases + [cases[-1]], cutoff=T + timedelta(days=10))
