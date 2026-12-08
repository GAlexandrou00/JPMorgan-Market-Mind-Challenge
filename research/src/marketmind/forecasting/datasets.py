"""As-of scientific datasets and paired transformations with explicit timing evidence."""

from __future__ import annotations
from dataclasses import dataclass, replace
from datetime import datetime
from decimal import Decimal
from typing import Mapping
from ..models import decimal, timestamp
from .contracts import EvidenceClass, VintageEvidence, content_hash


@dataclass(frozen=True)
class ObservationRow:
    row_id: str
    series_id: str
    target_definition_version: str
    period_start: datetime
    period_end: datetime
    observed_at: datetime
    available_at: datetime | None
    vintage_id: str
    source_snapshot_hash: str
    value: Decimal
    unit: str
    reporting_rule_id: str
    vintage_evidence: VintageEvidence = VintageEvidence.UNKNOWN
    availability_status: str = "UNKNOWN"
    block_id: str | None = None
    dependency_available_at: tuple[datetime | None, ...] = ()

    def __post_init__(self):
        for name in ("period_start", "period_end", "observed_at"):
            object.__setattr__(self, name, timestamp(getattr(self, name)))
        if self.available_at is not None:
            object.__setattr__(self, "available_at", timestamp(self.available_at))
        object.__setattr__(self, "value", decimal(self.value))
        object.__setattr__(
            self, "vintage_evidence", VintageEvidence(self.vintage_evidence)
        )
        if self.period_end < self.period_start or self.availability_status not in {
            "KNOWN",
            "UNKNOWN",
        }:
            raise ValueError("Invalid observation period/status")
        if (self.available_at is not None) != (self.availability_status == "KNOWN"):
            raise ValueError("Availability clock/status disagree")
        if self.available_at is not None and self.available_at < self.observed_at:
            raise ValueError(
                "Observation available before it existed; use ExternalForecastRow"
            )
        for value in self.dependency_available_at:
            if value is not None:
                timestamp(value)


@dataclass(frozen=True)
class ExternalForecastRow:
    forecast_id: str
    forecaster_id: str
    forecast_published_at: datetime
    available_at: datetime | None
    target_time: datetime
    target_vintage: str
    origin: datetime
    horizon: str
    forecast_value: Decimal
    unit: str
    member_or_aggregate_definition: str
    source_snapshot_hash: str
    vintage_evidence: VintageEvidence = VintageEvidence.UNKNOWN
    availability_status: str = "UNKNOWN"

    def __post_init__(self):
        for name in ("forecast_published_at", "target_time", "origin"):
            object.__setattr__(self, name, timestamp(getattr(self, name)))
        if self.available_at is not None:
            object.__setattr__(self, "available_at", timestamp(self.available_at))
            if self.available_at < self.forecast_published_at:
                raise ValueError("Forecast availability precedes publication")
        object.__setattr__(self, "forecast_value", decimal(self.forecast_value))
        object.__setattr__(
            self, "vintage_evidence", VintageEvidence(self.vintage_evidence)
        )
        if (self.available_at is not None) != (self.availability_status == "KNOWN"):
            raise ValueError("Availability clock/status disagree")
        # A prediction for a future target is intentionally permitted.


@dataclass(frozen=True)
class DatasetManifest:
    target_hash: str
    origin: datetime
    row_ids: tuple[str, ...]
    row_hashes: tuple[str, ...]
    exclusions: Mapping[str, str]
    vintage_counts: Mapping[str, int]
    evidence_class: EvidenceClass
    independent_blocks: int
    transformations: tuple[str, ...] = ()
    selection_policy: str = "availability_v1"
    timing_eligibility: str = "UNKNOWN"

    @property
    def manifest_hash(self):
        return content_hash(self)


def eligible_rows(rows, origin, *, require_original=False, allow_proxy=False):
    """Select by actual information availability; unknown timing stays explicitly proxy.

    Ambiguous duplicate IDs fail. Version lineage must be resolved before this port.
    """
    rows, origin = tuple(rows), timestamp(origin)
    ids = [r.row_id if isinstance(r, ObservationRow) else r.forecast_id for r in rows]
    if len(set(ids)) != len(ids):
        raise ValueError("Duplicate scientific row ID")
    accepted, excluded = [], {}
    for row, rid in zip(rows, ids):
        availability = row.available_at
        if availability is None:
            if not allow_proxy:
                excluded[rid] = "UNKNOWN_AVAILABILITY"
                continue
        elif availability > origin:
            excluded[rid] = "NOT_AVAILABLE_AT_ORIGIN"
            continue
        if isinstance(row, ObservationRow):
            if row.observed_at > origin:
                excluded[rid] = "UNRESOLVED_TARGET"
                continue
            if any(
                t is None or timestamp(t) > origin for t in row.dependency_available_at
            ):
                excluded[rid] = "DEPENDENCY_UNAVAILABLE"
                continue
        if (
            require_original
            and row.vintage_evidence != VintageEvidence.VERIFIED_ORIGINAL
        ):
            excluded[rid] = "ORIGINAL_VINTAGE_UNVERIFIED"
            continue
        accepted.append(row)
    return tuple(accepted), excluded


def freeze_dataset(
    rows,
    *,
    target_hash,
    origin,
    allow_proxy=False,
    require_original=False,
    transformations=(),
):
    selected, exclusions = eligible_rows(
        rows, origin, allow_proxy=allow_proxy, require_original=require_original
    )
    counts = {
        v.value: sum(r.vintage_evidence == v for r in selected) for v in VintageEvidence
    }
    original = selected and all(
        r.vintage_evidence == VintageEvidence.VERIFIED_ORIGINAL
        and r.available_at is not None
        for r in selected
    )
    evidence = (
        EvidenceClass.SPARSE_PROVISIONAL
        if original
        else EvidenceClass.CURRENT_VINTAGE_PROXY
    )
    if not selected:
        evidence = EvidenceClass.INELIGIBLE
    blocks = {
        getattr(r, "block_id", None)
        or getattr(r, "row_id", getattr(r, "forecast_id", ""))
        for r in selected
    }
    manifest = DatasetManifest(
        target_hash,
        timestamp(origin),
        tuple(getattr(r, "row_id", getattr(r, "forecast_id", "")) for r in selected),
        tuple(content_hash(r) for r in selected),
        exclusions,
        counts,
        evidence,
        len(blocks),
        tuple(transformations),
        timing_eligibility="ORIGINAL_VINTAGE_ELIGIBLE_UNEVALUATED"
        if original
        else "PROXY_OR_UNKNOWN_TIMING",
    )
    return selected, manifest


def paired_revisions(earlier, later, *, stage_pair):
    """Difference on exactly matching release IDs, never independent marginal draws."""
    if set(earlier) != set(later):
        raise ValueError("Incomplete paired revisions")
    if len(stage_pair) != 2 or stage_pair[0] == stage_pair[1]:
        raise ValueError("Distinct revision stages required")
    return tuple(
        (key, decimal(later[key]) - decimal(earlier[key])) for key in sorted(earlier)
    )


def paired_component_targets(rows, transform):
    """Keep source-synchronized component vectors intact."""
    from .contracts import evaluate_expression

    return tuple(evaluate_expression(transform, row) for row in rows)


def matched_release_errors(actuals, forecasts):
    if set(actuals) != set(forecasts):
        raise ValueError("Exact matched target/vintage forecast pairs required")
    return tuple(
        (key, decimal(actuals[key]) - decimal(forecasts[key]))
        for key in sorted(actuals)
    )


def asof_feature(rows, origin, *, k, K, floor=1e-6):
    """Lagged RMS ratio, from available resolved responses only (MODEL_LIBRARY L4)."""
    import numpy as np

    selected, _ = eligible_rows(rows, origin)
    selected = sorted(selected, key=lambda r: (r.available_at, r.row_id))
    if len(selected) < max(k, 2 * k):
        return None
    values = np.asarray([float(r.value) for r in selected[-K:]], dtype=float)
    numerator = float(np.sqrt(np.mean(values[-k:] ** 2)))
    denominator = max(float(np.sqrt(np.mean(values**2))), float(floor))
    return numerator / denominator


def transform_target_rows(rows, target, *, adapter=None):
    """Execute a versioned row transform before fitting, preserving paired inputs.

    Raw vectors stay in lineage. Already-derived nonidentity responses need an
    explicit source transform reference and are never claimed component-verified.
    """
    from copy import deepcopy
    from .contracts import evaluate_expression, validate_expression

    rows = tuple(deepcopy(r) for r in rows)
    input_rows_hash = content_hash(rows)
    expression = target.get("expression_AST", target.get("expression"))
    validate_expression(expression)
    adapter = dict(adapter or {"kind": "TARGET_AST", "version": 1})
    allowed = {"kind", "version", "expected_horizon", "expected_resolution"}
    if (
        set(adapter) - allowed
        or adapter.get("version") != 1
        or type(adapter.get("version")) is not int
    ):
        raise ValueError("Unregistered scientific dataset adapter")
    kind = adapter.get("kind")
    kinds = {
        "TARGET_AST",
        "RELEASE_ERROR",
        "LEVEL_CHANGE",
        "PAIRED_REVISION",
        "COMBINED_REVISION",
        "SNAPSHOT_CHANGE",
        "RATIO",
        "SHARE",
        "PATH_FUNCTIONAL",
        "COUNT_LEVEL",
        "CATEGORY_LEVEL",
        "LEVEL",
    }
    if kind not in kinds:
        raise ValueError("Unregistered scientific family transform")
    scale = decimal(target.get("scale", "1"))
    sign = target.get("sign", 1)
    if type(sign) is not int or sign not in {-1, 1} or scale <= 0:
        raise ValueError("Invalid scientific scale/sign")
    if len({r.get("row_id") for r in rows}) != len(rows) or any(
        not r.get("row_id") for r in rows
    ):
        raise ValueError("Unique scientific row IDs required before transformation")
    methods = []
    derived = []

    def number(part):
        if isinstance(part, Mapping):
            if "value" not in part:
                raise ValueError("Source component value missing")
            return decimal(part["value"])
        return decimal(part)

    def pair(left, right, fields, *, required=()):
        if not isinstance(left, Mapping) or not isinstance(right, Mapping):
            raise ValueError("Paired source records required")
        for field in required:
            if left.get(field) is None or right.get(field) is None:
                raise ValueError("Missing paired source identity " + field)
        for field in fields:
            if (
                left.get(field) is not None
                and right.get(field) is not None
                and left[field] != right[field]
            ):
                raise ValueError("Paired source identity mismatch: " + field)

    def components_clock(row, parts):
        # Availability of a derived historical response is no earlier than any
        # contributing record. An unknown component clock remains unknown.
        if any(isinstance(p, Mapping) for p in parts):
            clocks = [
                p.get("available_at", p.get("forecast_available_at"))
                for p in parts
                if isinstance(p, Mapping)
            ]
            if clocks and all(t is not None for t in clocks):
                row["available_at"] = max(timestamp(t) for t in clocks).isoformat()
                row["availability_status"] = "KNOWN"
            elif clocks:
                row["available_at"] = None
                row["availability_status"] = "UNKNOWN"

    for row in rows:
        method = kind
        parts = []
        if kind == "TARGET_AST":
            if isinstance(row.get("components"), Mapping):
                value = (
                    evaluate_expression(expression, row["components"]) * scale * sign
                )
                method = "EXECUTED_TARGET_AST_V1"
            elif "raw_value" in row and expression.get("op") == "identity":
                value = number(row["raw_value"]) * scale * sign
                method = "EXECUTED_IDENTITY_SCALE_V1"
            elif row.get("transform_ref") and "value" in row:
                value = decimal(row["value"])
                method = "PRECOMPUTED_WITH_SOURCE_TRANSFORM_REF"
            elif (
                expression.get("op") == "identity"
                and scale == 1
                and sign == 1
                and "value" in row
            ):
                value = decimal(row["value"])
                method = "IDENTITY_REPORTED_RESPONSE_V1"
            else:
                raise ValueError(
                    "Raw components or explicit source transform reference required"
                )
        elif kind == "RELEASE_ERROR":
            actual, forecast = row["actual"], row["forecast"]
            parts = [actual, forecast]
            pair(
                actual,
                forecast,
                (
                    "target_definition_version",
                    "target_period",
                    "target_vintage",
                    "unit",
                ),
                required=(
                    "target_definition_version",
                    "target_period",
                    "target_vintage",
                ),
            )
            origin = row.get("origin", forecast.get("origin"))
            available = forecast.get(
                "forecast_available_at", forecast.get("available_at")
            )
            if (
                origin is not None
                and available is not None
                and timestamp(available) > timestamp(origin)
            ):
                raise ValueError("Forecast was unavailable at its historical origin")
            value = number(actual) - decimal(
                forecast.get("forecast_value", forecast.get("value"))
            )
            if (
                not forecast.get("forecaster_id")
                or not forecast.get("horizon")
                or not forecast.get("member_or_aggregate_definition")
            ):
                row["source_match_status"] = "PROXY_UNVERIFIED_FORECAST_IDENTITY"
        elif kind in {"LEVEL_CHANGE", "SNAPSHOT_CHANGE"}:
            earlier, later = row["origin_snapshot"], row["target_snapshot"]
            parts = [earlier, later]
            pair(
                earlier,
                later,
                ("provider", "perimeter", "unit", "snapshot_clock"),
                required=("provider", "perimeter", "unit"),
            )
            value = number(later) - number(earlier)
        elif kind == "PAIRED_REVISION":
            earlier, later = row["earlier"], row["later"]
            parts = [earlier, later]
            pair(
                earlier,
                later,
                ("pair_id", "target_period", "target_definition_version", "unit"),
                required=("target_period", "target_definition_version", "unit"),
            )
            if (
                earlier.get("stage") is None
                or later.get("stage") is None
                or earlier["stage"] == later["stage"]
            ):
                raise ValueError("Distinct exact publication stages required")
            value = number(later) - number(earlier)
        elif kind == "COMBINED_REVISION":
            a, b = (
                row["later_month_first_revision"],
                row["earlier_month_second_revision"],
            )
            parts = [a, b]
            pair(a, b, ("release_id", "unit"), required=("release_id", "unit"))
            if (
                a.get("revision_stage") != "FIRST_REVISION"
                or b.get("revision_stage") != "SECOND_REVISION"
            ):
                raise ValueError("Exact combined revision stages required")
            if (
                not a.get("target_period")
                or not b.get("target_period")
                or a["target_period"] <= b["target_period"]
            ):
                raise ValueError(
                    "Combined revisions must preserve later/earlier month ordering"
                )
            value = number(a) + number(b)
        elif kind in {"RATIO", "SHARE"}:
            numerator, denominator = row["numerator"], row["denominator"]
            parts = [numerator, denominator]
            pair(
                numerator,
                denominator,
                ("sample_id", "target_period", "target_definition_version"),
                required=("sample_id", "target_period"),
            )
            d = number(denominator)
            if d <= 0:
                raise ValueError("Ratio denominator must be positive")
            value = number(numerator) / d
            if kind == "SHARE" and not 0 <= value <= 1:
                raise ValueError("Share outside physical support")
        elif kind == "PATH_FUNCTIONAL":
            path = row.get("path")
            functional = row.get("functional")
            if not isinstance(path, (list, tuple)) or not path:
                raise ValueError("Complete path required")
            if (
                adapter.get("expected_horizon") is None
                or len(path) != adapter["expected_horizon"]
            ):
                raise ValueError("Exact path horizon/session count required")
            resolution = row.get("resolution")
            if not resolution or resolution != adapter.get("expected_resolution"):
                raise ValueError("Path resolution mismatch")
            if resolution not in {"DAILY_OHLC", "DAILY_CLOSE"}:
                raise ValueError("Unregistered path resolution")
            closes = [number(day["close"]) for day in path]
            if any(c <= 0 for c in closes):
                raise ValueError("Positive path prices required")
            if resolution == "DAILY_CLOSE" and functional not in {
                "CLOSING_LEVEL",
                "MAX_ABS_CLOSE_RETURN",
            }:
                raise ValueError("Closing data cannot establish intraday extrema")
            if resolution == "DAILY_OHLC":
                opens = [number(day["open"]) for day in path]
                highs = [number(day["high"]) for day in path]
                lows = [number(day["low"]) for day in path]
                if any(
                    l > min(o, c) or h < max(o, c) or l <= 0
                    for o, h, l, c in zip(opens, highs, lows, closes)
                ):
                    raise ValueError("Incoherent observed OHLC path")
            if functional == "CLOSING_LEVEL":
                value = closes[-1]
            elif functional == "RANGE":
                value = max(highs) - min(lows)
            elif functional == "RANGE_RATIO":
                value = (max(highs) - min(lows)) / opens[0]
            elif functional == "MAX_ABS_CLOSE_RETURN":
                previous = number(row["previous_close"])
                if previous <= 0:
                    raise ValueError("Positive observed previous close required")
                value = max(
                    abs(c / p - 1) for p, c in zip([previous, *closes[:-1]], closes)
                )
            else:
                raise ValueError("Unregistered exact path functional")
        else:
            value = decimal(row["value"])
            if kind == "COUNT_LEVEL" and (
                value < 0 or value != value.to_integral_value()
            ):
                raise ValueError("Nonnegative exact count required")
        if kind != "TARGET_AST":
            value *= scale * sign
        if "value" in row and decimal(row["value"]) != value:
            raise ValueError(
                "Supplied derived value disagrees with executed source transform"
            )
        components_clock(row, parts)
        row["value"] = str(value)
        row["transform_ref"] = content_hash(
            {
                "adapter": adapter,
                "expression": expression,
                "scale": scale,
                "sign": sign,
                "input": {
                    k: v for k, v in row.items() if k not in {"value", "transform_ref"}
                },
            }
        )
        row["transform_method"] = method
        derived.append(row)
        methods.append(method)
    return tuple(derived), {
        "adapter_version": "scientific_row_transform_v1",
        "adapter": adapter,
        "methods": methods,
        "input_rows_hash": input_rows_hash,
        "output_rows_hash": content_hash(derived),
        "row_count": len(derived),
        "component_verified_count": sum(
            m
            not in {
                "PRECOMPUTED_WITH_SOURCE_TRANSFORM_REF",
                "IDENTITY_REPORTED_RESPONSE_V1",
            }
            for m in methods
        ),
        "precomputed_rows": sum(
            m == "PRECOMPUTED_WITH_SOURCE_TRANSFORM_REF" for m in methods
        ),
    }
