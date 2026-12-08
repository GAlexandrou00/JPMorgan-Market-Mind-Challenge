"""Versioned scientific contracts for proposal calculations, never approval authority.

Canonical numerical identities exclude evidence acquisition and payoff lineage.  All
records retain provenance separately; hashes establish identity, not source truth.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, fields, is_dataclass
from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum
from hashlib import sha256
import json
from typing import Any, Mapping

from ..models import decimal, timestamp


class EvidenceClass(str, Enum):
    REALTIME_EVALUATED = "REALTIME_EVALUATED"
    CURRENT_VINTAGE_PROXY = "CURRENT_VINTAGE_PROXY"
    RELATED_TARGET_PROXY = "RELATED_TARGET_PROXY"
    SPARSE_PROVISIONAL = "SPARSE_PROVISIONAL"
    JUDGMENTAL = "JUDGMENTAL"
    INELIGIBLE = "INELIGIBLE"


class VintageEvidence(str, Enum):
    VERIFIED_ORIGINAL = "VERIFIED_ORIGINAL"
    PUBLISHER_CLAIM = "PUBLISHER_CLAIM"
    CURRENT_VINTAGE_PROXY = "CURRENT_VINTAGE_PROXY"
    UNKNOWN = "UNKNOWN"


def canonical(value: Any) -> Any:
    if is_dataclass(value):
        value = asdict(value)
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, Decimal):
        value = decimal(value)
        if not value:
            return "0"
        # Decimal.normalize() uses the ambient precision and can silently hash
        # two distinct high-precision inputs as the same number.
        sign, digits, exponent = value.as_tuple()
        digits = list(digits)
        while len(digits) > 1 and digits[-1] == 0:
            digits.pop()
            exponent += 1
        return str(Decimal((sign, tuple(digits), exponent)))
    if isinstance(value, datetime):
        return timestamp(value).astimezone(timezone.utc).isoformat()
    if isinstance(value, Mapping):
        if any(not isinstance(k, str) for k in value):
            raise ValueError("Canonical mapping keys must be strings")
        return {k: canonical(v) for k, v in sorted(value.items())}
    if isinstance(value, (list, tuple)):
        return [canonical(v) for v in value]
    if isinstance(value, float):
        if not __import__("math").isfinite(value):
            raise ValueError("Nonfinite number")
        return str(decimal(value).normalize())
    if value is None or isinstance(value, (str, int, bool)):
        return value
    raise ValueError(f"Unsupported canonical value {type(value).__name__}")


def canonical_bytes(value: Any) -> bytes:
    return json.dumps(
        canonical(value),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode()


def content_hash(value: Any) -> str:
    return sha256(canonical_bytes(value)).hexdigest()


def strict_from_mapping(cls, data: Mapping[str, Any]):
    if not isinstance(data, Mapping):
        raise ValueError("A record must be a mapping")
    unknown = set(data) - {f.name for f in fields(cls)}
    if unknown:
        raise ValueError(f"Unknown {cls.__name__} fields: {sorted(unknown)}")
    try:
        return cls(**data)
    except TypeError as exc:
        raise ValueError(f"Invalid or missing {cls.__name__} fields: {exc}") from exc


def _nonempty(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} required")


@dataclass(frozen=True)
class EvidenceRef:
    snapshot_hash: str
    source_id: str
    origin: str
    locator_kind: str
    locator: str
    accessed_at: datetime
    published_at: datetime | None = None
    available_at: datetime | None = None
    availability_status: str = "UNKNOWN"

    def __post_init__(self):
        for name in ("snapshot_hash", "source_id", "origin", "locator_kind", "locator"):
            _nonempty(getattr(self, name), name)
        if len(self.snapshot_hash) != 64 or any(
            c not in "0123456789abcdef" for c in self.snapshot_hash
        ):
            raise ValueError("SHA256 snapshot hash required")
        object.__setattr__(self, "accessed_at", timestamp(self.accessed_at))
        for name in ("published_at", "available_at"):
            if getattr(self, name) is not None:
                object.__setattr__(self, name, timestamp(getattr(self, name)))
        if self.availability_status not in {"KNOWN", "UNKNOWN"}:
            raise ValueError("Unknown availability status")
        if (self.available_at is not None) != (self.availability_status == "KNOWN"):
            raise ValueError("Availability clock/status disagree")


@dataclass(frozen=True)
class CapturedField:
    field_name: str
    raw_display: str
    parsed_value: Any
    status: str
    evidence_refs: tuple[str, ...]
    independent_check_ref: str | None = None
    conflict_refs: tuple[str, ...] = ()

    def __post_init__(self):
        if self.status not in {
            "VERIFIED",
            "TRANSCRIBED",
            "AMBIGUOUS",
            "UNREADABLE",
            "ABSENT",
        }:
            raise ValueError("Invalid captured field status")
        if self.status == "VERIFIED" and (
            not self.evidence_refs
            or not self.independent_check_ref
            or self.conflict_refs
        ):
            raise ValueError(
                "Verified extraction needs evidence, independent check and no conflict"
            )
        if self.status in {"UNREADABLE", "ABSENT"} and self.parsed_value is not None:
            raise ValueError("Unavailable value must be null")


@dataclass(frozen=True)
class ReportingRule:
    kind: str = "EXACT_DISCRETE"
    quantum: Decimal | None = None
    tie_rule: str = "HALF_UP"
    negative_value_rule: str = "SYMMETRIC"
    status: str = "VERIFIED"
    evidence_refs: tuple[str, ...] = ()
    version: str = "reporting_v1"
    endpoint_bins: Mapping[str, Any] | None = None

    def __post_init__(self):
        if self.kind not in {
            "EXACT_DISCRETE",
            "CONTINUOUS",
            "ROUND",
            "TRUNCATE",
            "OTHER",
        }:
            raise ValueError("Invalid reporting rule")
        if self.quantum is not None:
            q = decimal(self.quantum)
            if q <= 0:
                raise ValueError("Positive reporting quantum required")
            object.__setattr__(self, "quantum", q)
        if self.kind in {"ROUND", "TRUNCATE"} and self.quantum is None:
            raise ValueError("Reporting transform requires its own quantum")
        if self.tie_rule not in {"HALF_UP", "HALF_EVEN", "HALF_DOWN", "UNKNOWN"}:
            raise ValueError("Unsupported tie rule")
        if self.status not in {"VERIFIED", "TRANSCRIBED", "AMBIGUOUS", "UNKNOWN"}:
            raise ValueError("Invalid publisher reporting status")
        if self.kind == "OTHER" and self.status == "VERIFIED":
            raise ValueError("Unregistered reporting operation cannot be verified")
        if (
            self.kind == "ROUND"
            and self.status == "VERIFIED"
            and self.tie_rule == "UNKNOWN"
        ):
            raise ValueError("Verified rounding requires its tie convention")


_TARGET_LINEAGE_FIELDS = frozenset(
    {
        "exact_wording_ref",
        "evidence_refs",
        "evidence",
        "independent_check_ref",
        "conflict_refs",
        "snapshot_hash",
        "source_snapshot_hash",
        "capture_hash",
        "evidence_hash",
        "acquired_at",
        "accessed_at",
        "checked_at",
    }
)


def semantic_target_projection(target):
    """Keep target/resolver/component clocks, excluding acquisition lineage only."""
    if is_dataclass(target):
        target = asdict(target)
    if isinstance(target, Mapping):
        return {
            k: semantic_target_projection(v)
            for k, v in target.items()
            if k not in _TARGET_LINEAGE_FIELDS
        }
    if isinstance(target, (list, tuple)):
        return [semantic_target_projection(v) for v in target]
    return target


@dataclass(frozen=True)
class ScientificTarget:
    competition_id: str
    round_id: str
    question_id: str
    definition_version: str
    variable_id: str
    expression_AST: Mapping[str, Any]
    resolver_selector: Mapping[str, Any]
    physical_unit: str
    information_cutoff: datetime
    reporting_rule: ReportingRule | Mapping[str, Any]
    physical_support: tuple[Decimal | None, Decimal | None] = (None, None)
    scale: Decimal = Decimal(1)
    sign: int = 1
    components: tuple[str, ...] = ()
    denominator_definition: str | None = None
    observation_period: str = "UNKNOWN"
    publication_clock: str = "UNKNOWN"
    revision_policy: str = "UNKNOWN"
    exact_wording_ref: str | None = None
    calendar: Mapping[str, Any] | None = None

    def __post_init__(self):
        for name in (
            "competition_id",
            "round_id",
            "question_id",
            "definition_version",
            "variable_id",
            "physical_unit",
        ):
            _nonempty(getattr(self, name), name)
        object.__setattr__(
            self, "information_cutoff", timestamp(self.information_cutoff)
        )
        object.__setattr__(self, "scale", decimal(self.scale))
        if self.scale <= 0 or type(self.sign) is not int or self.sign not in {-1, 1}:
            raise ValueError("Invalid scale/sign")
        if isinstance(self.reporting_rule, Mapping):
            object.__setattr__(
                self,
                "reporting_rule",
                strict_from_mapping(ReportingRule, self.reporting_rule),
            )
        support = tuple(
            None if x is None else decimal(x) for x in self.physical_support
        )
        if len(support) != 2 or (
            all(x is not None for x in support) and support[0] >= support[1]
        ):
            raise ValueError("Invalid physical support")
        object.__setattr__(self, "physical_support", support)
        validate_expression(self.expression_AST)
        validate_target_units(self.expression_AST, self.physical_unit, self.scale)
        if not self.resolver_selector:
            raise ValueError("Scientific resolver required")
        resolver = (
            self.resolver_selector
            if isinstance(self.resolver_selector, ResolverSelector)
            else ResolverSelector.from_mapping(self.resolver_selector)
        )
        object.__setattr__(self, "resolver_selector", asdict(resolver))
        if self.calendar is not None:
            from zoneinfo import ZoneInfo

            if not isinstance(self.calendar, Mapping):
                raise ValueError("Typed calendar required")
            if self.calendar.get("timezone") is not None:
                ZoneInfo(self.calendar["timezone"])
            sessions = self.calendar.get("session_count")
            if sessions is not None and (type(sessions) is not int or sessions < 0):
                raise ValueError("Nonnegative integer session horizon required")
        forbidden = {
            "bands",
            "payout",
            "payoff",
            "stake",
            "confidence",
            "answer_domain",
        }
        if forbidden.intersection(self.expression_AST) or forbidden.intersection(
            self.resolver_selector
        ):
            raise ValueError("Payoff fields forbidden in scientific target")

    @property
    def semantic_hash(self):
        # Acquisition locator and wording bytes are lineage, not semantic identity.
        return content_hash(semantic_target_projection(self))


EXPRESSION_ARITY = {
    "identity": 1,
    "signed_difference": 2,
    "sum": None,
    "ratio": 2,
    "min": None,
    "max": None,
    "range": None,
    "absolute_maximum": None,
    "count": None,
    "share": 2,
}


def validate_expression(ast):
    if not isinstance(ast, Mapping) or set(ast) - {"op", "args", "unit", "component"}:
        raise ValueError("Unknown target expression field")
    if "component" in ast:
        if set(ast) - {"component", "unit"} or not isinstance(ast["component"], str):
            raise ValueError("Invalid component leaf")
        return
    op = ast.get("op")
    args = ast.get("args")
    if op not in EXPRESSION_ARITY or not isinstance(args, (list, tuple)) or not args:
        raise ValueError("Unregistered target expression")
    arity = EXPRESSION_ARITY[op]
    if arity is not None and len(args) != arity:
        raise ValueError("Invalid expression arity")
    for arg in args:
        validate_expression(arg)
    units = [arg.get("unit") for arg in args]
    if op not in {"ratio", "share", "count"} and len(set(units)) > 1:
        raise ValueError("Target expression dimension mismatch")


def evaluate_expression(ast, components):
    validate_expression(ast)
    if "component" in ast:
        return decimal(components[ast["component"]])
    values = [evaluate_expression(a, components) for a in ast["args"]]
    op = ast["op"]
    if op == "identity":
        return values[0]
    if op == "signed_difference":
        return values[0] - values[1]
    if op == "sum":
        return sum(values, Decimal(0))
    if op in {"ratio", "share"}:
        if values[1] <= 0:
            raise ValueError("Denominator must be positive")
        result = values[0] / values[1]
        if op == "share" and not 0 <= result <= 1:
            raise ValueError("Share outside support")
        return result
    if op == "min":
        return min(values)
    if op == "max":
        return max(values)
    if op == "range":
        return max(values) - min(values)
    if op == "absolute_maximum":
        return max(map(abs, values))
    if op == "count":
        return Decimal(len(values))
    raise ValueError("Unregistered expression")


_RATE_UNITS = {
    "percent": Decimal(".01"),
    "percentage_point": Decimal(".01"),
    "percentage_points": Decimal(".01"),
    "pp": Decimal(".01"),
    "%": Decimal(".01"),
    "bps": Decimal(".0001"),
    "basis_point": Decimal(".0001"),
    "basis_points": Decimal(".0001"),
    "proportion": Decimal(1),
    "fraction": Decimal(1),
    "ratio": Decimal(1),
    "share": Decimal(1),
}


def unit_conversion_factor(source_unit, target_unit):
    """Only declared exact unit identities; no learned/proxy unit conversions."""
    if source_unit == target_unit:
        return Decimal(1)
    if source_unit in _RATE_UNITS and target_unit in _RATE_UNITS:
        return _RATE_UNITS[source_unit] / _RATE_UNITS[target_unit]
    raise ValueError(f"Unregistered unit conversion {source_unit!r} to {target_unit!r}")


def validate_target_units(ast, physical_unit, scale):
    def output(node):
        if node.get("unit"):
            return node["unit"]
        if "component" in node:
            return None
        op = node["op"]
        units = [output(a) for a in node["args"]]
        if op == "count":
            return "count"
        if op in {"ratio", "share"}:
            return (
                "proportion" if units[0] is not None and units[0] == units[1] else None
            )
        return units[0] if units and all(u == units[0] for u in units) else None

    source = output(ast)
    if source is None or source == physical_unit:
        return
    expected = unit_conversion_factor(source, physical_unit)
    if decimal(scale) != expected:
        raise ValueError("Scientific scale disagrees with exact target unit conversion")


@dataclass(frozen=True)
class ParameterBasis:
    parameter_id: str
    scope_model_hash: str
    value_or_distribution_ref: Any
    units: str
    role: str
    basis: str
    data_manifest_and_rows: tuple[str, ...] = ()
    estimator_or_prior_version: str | None = None
    fit_origin: datetime | None = None
    uncertainty_method_or_absence: str = "NOT_ESTIMATED"
    rationale: str = ""
    alternatives_refs: tuple[str, ...] = ()
    integration_location: str | None = None

    def __post_init__(self):
        if self.basis not in {
            "ESTIMATED",
            "PREDECLARED_PRIOR",
            "DESIGN_DEFAULT",
            "JUDGMENT",
            "SENSITIVITY_ONLY",
        }:
            raise ValueError("Unknown parameter basis")
        if not self.rationale or not self.parameter_id:
            raise ValueError("Parameter identity/rationale required")
        if self.basis == "ESTIMATED" and (
            not self.data_manifest_and_rows
            or not self.estimator_or_prior_version
            or not self.fit_origin
        ):
            raise ValueError(
                "Estimated parameter needs eligible rows, estimator and origin"
            )
        if self.basis == "PREDECLARED_PRIOR" and not self.estimator_or_prior_version:
            raise ValueError("Prior version required")
        if self.fit_origin is not None:
            object.__setattr__(self, "fit_origin", timestamp(self.fit_origin))

        def reject_boolean(value):
            if isinstance(value, bool):
                raise ValueError("Boolean is not an influential numeric parameter")
            if isinstance(value, Mapping):
                for v in value.values():
                    reject_boolean(v)
            elif isinstance(value, (tuple, list)):
                for v in value:
                    reject_boolean(v)

        reject_boolean(self.value_or_distribution_ref)
        canonical(self.value_or_distribution_ref)


def validate_parameter_registry(influential_ids, records, uncertainty_channels=()):
    records = tuple(records)
    ids = [r.parameter_id for r in records]
    if len(set(ids)) != len(ids) or set(influential_ids) != set(ids):
        raise ValueError("Unregistered or duplicate influential parameter")
    channels = [r.integration_location for r in records if r.integration_location]
    if len(set(uncertainty_channels)) != len(tuple(uncertainty_channels)):
        raise ValueError("Duplicate uncertainty integration")
    return content_hash(records)


@dataclass(frozen=True)
class ReleaseUseReceipt:
    event_id: str
    target_hash: str
    due_at: datetime
    available_at_status: str
    acquisition_ref: str | None
    acquisition_status: str
    materiality: str
    disposition: str
    claim_refs: tuple[str, ...]
    affected_feature_or_branch_refs: tuple[str, ...]
    rationale: str
    reviewer_ref: str | None
    assessed_at: datetime
    supersedes: str | None = None

    def __post_init__(self):
        for name in ("due_at", "assessed_at"):
            object.__setattr__(self, name, timestamp(getattr(self, name)))
        if self.materiality not in {"CRITICAL", "DISCRETIONARY"}:
            raise ValueError("Invalid release materiality")
        if self.disposition not in {
            "USED_INPUT",
            "USED_SCENARIO",
            "ASSESSED_NO_CHANGE",
            "UNASSESSED",
            "UNAVAILABLE",
        }:
            raise ValueError("Invalid release disposition")
        if self.available_at_status not in {"KNOWN", "UNKNOWN"}:
            raise ValueError("Invalid release availability status")
        if self.acquisition_status not in {
            "ACQUIRED",
            "UNAVAILABLE",
            "FAILED",
            "STALE",
            "UNKNOWN",
        }:
            raise ValueError("Invalid release acquisition status")

    def satisfied(self, cutoff, assessed_by=None):
        if self.due_at > timestamp(cutoff):
            return True
        return (
            self.acquisition_status == "ACQUIRED"
            and self.acquisition_ref is not None
            and bool(self.claim_refs)
            and self.reviewer_ref is not None
            # Source availability is checked at the information origin.
            # Analytical assessment may honestly happen later; only a
            # separately trusted acceptance/deadline can bound that clock.
            and (assessed_by is None or self.assessed_at <= timestamp(assessed_by))
            and (
                (
                    self.disposition in {"USED_INPUT", "USED_SCENARIO"}
                    and bool(self.affected_feature_or_branch_refs)
                )
                or (
                    self.disposition == "ASSESSED_NO_CHANGE"
                    and bool(self.rationale.strip())
                )
            )
        )


def require_release_coverage(releases, cutoff, target_hash, *, assessed_by=None):
    failures = [
        r.event_id
        for r in releases
        if r.target_hash != target_hash
        or (r.materiality == "CRITICAL" and not r.satisfied(cutoff, assessed_by))
    ]
    if failures:
        raise ValueError("Critical releases not assessed: " + ", ".join(failures))
    return content_hash(tuple(releases))


@dataclass(frozen=True)
class SelectionReceipt:
    preregistration_hash: str
    information_origin: datetime
    common_inner_row_ids: tuple[str, ...]
    common_outer_row_ids: tuple[str, ...]
    eligibility_exclusions: Mapping[str, Any]
    primary_proper_loss: str
    complexity_ordering: tuple[str, ...]
    selector_version: str
    selected_recipe: str
    metric_summaries: Mapping[str, Any]
    evaluation_status: str = "EXPLORATORY"

    def __post_init__(self):
        object.__setattr__(
            self, "information_origin", timestamp(self.information_origin)
        )
        if self.primary_proper_loss not in {
            "LOG_MASS",
            "LOG_DENSITY",
            "CRPS",
            "RPS",
            "BRIER",
        }:
            raise ValueError("Proper primary loss required")
        if self.selector_version != "one_se_block_v1":
            raise ValueError("Unknown selector")
        if self.selected_recipe not in self.complexity_ordering:
            raise ValueError("Selected recipe not preregistered")
        if self.evaluation_status not in {
            "EXPLORATORY",
            "PROSPECTIVE_FROZEN",
            "NESTED_OUTER",
            "NO_ELIGIBLE_OUTER_FOLDS",
        }:
            raise ValueError("Invalid selection evidence class")


def scientific_computation_key(
    *, target, rows, transforms, parameters, protocol, code, environment, seed
):
    """Callers supply the scientific projection, never mixed official pages."""
    return content_hash(
        {
            "target": target.semantic_hash
            if isinstance(target, ScientificTarget)
            else target,
            "rows": rows,
            "transforms": transforms,
            "parameters": parameters,
            "protocol": protocol,
            "code": code,
            "environment": environment,
            "seed": seed,
        }
    )


@dataclass(frozen=True)
class ResolverSelector:
    publisher: str
    url: str | None = None
    series_id: str | None = None
    table_id: str | None = None
    cell_id: str | None = None
    row: str | int | None = None
    column: str | int | None = None
    population: str | None = None
    geography: str | None = None
    perimeter: str | None = None
    release: str | None = None
    stage: str | None = None
    target_period: str | None = None
    required_source_timing: str | None = None
    extraction_formula: Mapping[str, Any] | None = None
    evidence_refs: tuple[str, ...] = ()
    status: str = "EXACT"

    def __post_init__(self):
        _nonempty(self.publisher, "resolver publisher")
        if not any((self.url, self.series_id, self.table_id, self.cell_id)):
            raise ValueError(
                "Resolver requires an exact URL/series/table/cell identity"
            )
        if isinstance(self.row, bool) or isinstance(self.column, bool):
            raise ValueError("Boolean resolver selector")
        if self.status not in {"EXACT", "PROXY", "UNKNOWN"}:
            raise ValueError("Invalid resolver match status")
        if self.extraction_formula is not None:
            validate_expression(self.extraction_formula)

    @classmethod
    def from_mapping(cls, data):
        data = dict(data)
        aliases = {
            "URL": "url",
            "series": "series_id",
            "table": "table_id",
            "cell": "cell_id",
            "field": "column",
            "source_url": "url",
            "evidence": "evidence_refs",
        }
        for old, new in aliases.items():
            if old in data:
                if new in data and data[new] != data[old]:
                    raise ValueError("Conflicting resolver selector aliases")
                data[new] = data.pop(old)
        return strict_from_mapping(cls, data)


@dataclass(frozen=True)
class AnswerDomain:
    minimum: Decimal | None = None
    maximum: Decimal | None = None
    quantum: Decimal | None = None
    values: tuple[Decimal, ...] = ()
    integer: bool = False
    status: str = "UNKNOWN"
    evidence_refs: tuple[str, ...] = ()

    def __post_init__(self):
        if type(self.integer) is not bool:
            raise ValueError("Answer integer flag must be boolean")
        if self.status not in {"VERIFIED", "CONDITIONAL", "UNKNOWN"}:
            raise ValueError("Invalid answer-domain status")
        for name in ("minimum", "maximum", "quantum"):
            if getattr(self, name) is not None:
                object.__setattr__(self, name, decimal(getattr(self, name)))
        object.__setattr__(self, "values", tuple(decimal(x) for x in self.values))
        if (self.minimum is None) != (self.maximum is None):
            raise ValueError("Both answer bounds required")
        if self.minimum is not None and self.minimum > self.maximum:
            raise ValueError("Reversed answer bounds")
        if self.quantum is not None and self.quantum <= 0:
            raise ValueError("Positive answer quantum required")
        if self.minimum is not None and self.quantum is None:
            raise ValueError("Bounded answer grid requires its own quantum")
        if not self.values and self.minimum is None and self.status != "UNKNOWN":
            raise ValueError("Known domain needs range or explicit values")
        if len(set(self.values)) != len(self.values):
            raise ValueError("Duplicate answer-domain values")
        for value in self.values:
            if not self.contains(value):
                raise ValueError("Answer set disagrees with its bounds/quantum")
        if self.integer and any(
            x != x.to_integral_value()
            for x in (
                *self.values,
                *(() if self.minimum is None else (self.minimum, self.maximum)),
            )
        ):
            raise ValueError("Noninteger answer in integer domain")

    def contains(self, value):
        value = decimal(value)
        if self.minimum is not None and not self.minimum <= value <= self.maximum:
            return False
        if (
            self.quantum is not None
            and (value - (self.minimum or Decimal(0))) % self.quantum
        ):
            return False
        if self.values and value not in self.values:
            return False
        return not self.integer or value == value.to_integral_value()

    @classmethod
    def from_mapping(cls, data):
        return strict_from_mapping(cls, data)


@dataclass(frozen=True)
class PayoffContract:
    answer_domain: AnswerDomain | Mapping[str, Any] | None
    reference_stake: Decimal
    bands: Mapping[str, Any]
    gross_returns: Mapping[str, Decimal | None]
    scaling_rule: str = "UNKNOWN"
    confidence_role: str = "UNKNOWN"
    void_rule: str = "UNKNOWN"
    void_gross_return: Decimal | None = None
    status: str = "CONDITIONAL"
    conditional_case_id: str | None = None
    evidence_refs: tuple[str, ...] = ()

    def __post_init__(self):
        object.__setattr__(self, "reference_stake", decimal(self.reference_stake))
        if self.reference_stake <= 0:
            raise ValueError("Positive payoff reference stake required")
        if isinstance(self.answer_domain, Mapping):
            object.__setattr__(
                self, "answer_domain", AnswerDomain.from_mapping(self.answer_domain)
            )
        if self.status not in {"VERIFIED", "CONDITIONAL", "UNKNOWN"}:
            raise ValueError("Invalid payoff status")
        if self.scaling_rule not in {"PROPORTIONAL", "FIXED_REFERENCE_ONLY", "UNKNOWN"}:
            raise ValueError("Unregistered stake scaling")
        if self.void_rule not in {"ZERO_GROSS", "REFUND", "EXPLICIT", "UNKNOWN"}:
            raise ValueError("Unregistered void rule")
        if self.void_gross_return is not None:
            object.__setattr__(
                self, "void_gross_return", decimal(self.void_gross_return)
            )
            if self.void_gross_return < 0:
                raise ValueError("Negative void gross return")
        if self.void_rule == "EXPLICIT" and self.void_gross_return is None:
            raise ValueError("Explicit void accounting missing")
        if set(self.gross_returns) - {
            "bullseye",
            "partial_only",
            "miss",
            "void",
        } or not {"bullseye", "partial_only", "miss"} <= set(self.gross_returns):
            raise ValueError("Exclusive payoff tier gross returns required")
        returns = {
            k: None if v is None else decimal(v) for k, v in self.gross_returns.items()
        }
        if any(v is not None and v < 0 for v in returns.values()):
            raise ValueError("Negative gross return")
        object.__setattr__(self, "gross_returns", returns)
        if self.status == "VERIFIED" and (
            self.answer_domain is None
            or self.answer_domain.status != "VERIFIED"
            or any(v is None for v in returns.values())
            or self.scaling_rule == "UNKNOWN"
        ):
            raise ValueError(
                "Unknown decision fields cannot yield verified payoff readiness"
            )
        # Band validation stays in canonical scoring; this contract does not
        # implement a parallel tolerance engine.
        from ..scoring import BandDefinition

        if set(self.bands) != {"bullseye", "partial"}:
            raise ValueError("Bullseye and cumulative-partial bands required")
        parsed = {
            k: (v if isinstance(v, BandDefinition) else BandDefinition.from_mapping(v))
            for k, v in self.bands.items()
        }
        b, p = parsed["bullseye"], parsed["partial"]
        if (b.kind, b.unit, b.reference) != (
            p.kind,
            p.unit,
            p.reference,
        ) or b.amount > p.amount:
            raise ValueError("Incompatible or reversed payoff bands")
        if b.amount == p.amount and (
            (b.lower_inclusive and not p.lower_inclusive)
            or (b.upper_inclusive and not p.upper_inclusive)
        ):
            raise ValueError("Bullseye must be a subset of partial")
        if self.status == "VERIFIED" and any(
            band.status != "VERIFIED" for band in parsed.values()
        ):
            raise ValueError(
                "Conditional band interpretation cannot be a verified payoff contract"
            )
        object.__setattr__(self, "bands", parsed)

    @classmethod
    def from_mapping(cls, data):
        return strict_from_mapping(cls, data)


@dataclass(frozen=True)
class RoundMechanics:
    bankroll: Decimal | None
    cash_retained: bool | None
    full_deployment: bool | None
    stake_minimum: Decimal | None = None
    stake_maximum: Decimal | None = None
    stake_quantum: Decimal | None = None
    required_question_ids: tuple[str, ...] = ()
    commitments: Mapping[str, Decimal] = None
    removal_allowed: bool | None = None
    lock_at: datetime | None = None
    lock_timezone: str | None = None
    lock_status: str = "UNKNOWN"
    status: str = "CONDITIONAL"
    evidence_refs: tuple[str, ...] = ()
    quantum_status: str = "UNKNOWN"

    def __post_init__(self):
        for name in ("cash_retained", "full_deployment", "removal_allowed"):
            value = getattr(self, name)
            if value is not None and type(value) is not bool:
                raise ValueError("Mechanics flags must be boolean or unknown")
        for name in ("bankroll", "stake_minimum", "stake_maximum", "stake_quantum"):
            value = getattr(self, name)
            if value is not None:
                object.__setattr__(self, name, decimal(value))
        if self.bankroll is not None and self.bankroll <= 0:
            raise ValueError("Positive bankroll required")
        if self.stake_minimum is not None and self.stake_minimum < 0:
            raise ValueError("Negative stake minimum")
        if self.stake_maximum is not None and (
            self.stake_maximum < 0
            or (
                self.stake_minimum is not None
                and self.stake_maximum < self.stake_minimum
            )
        ):
            raise ValueError("Invalid stake bounds")
        if self.stake_quantum is not None and self.stake_quantum <= 0:
            raise ValueError("Positive coin quantum required")
        if self.status not in {
            "VERIFIED",
            "CONDITIONAL",
            "UNKNOWN",
        } or self.quantum_status not in {"VERIFIED", "PLANNING_CONVENTION", "UNKNOWN"}:
            raise ValueError("Invalid mechanics status")
        if self.status == "VERIFIED" and any(
            v is None
            for v in (
                self.bankroll,
                self.cash_retained,
                self.full_deployment,
                self.stake_quantum,
            )
        ):
            raise ValueError("Unknown global mechanics cannot be verified")
        commitments = {k: decimal(v) for k, v in (self.commitments or {}).items()}
        if any(
            v < 0 or (self.stake_quantum is not None and v % self.stake_quantum)
            for v in commitments.values()
        ):
            raise ValueError("Illegal commitment quantum")
        if self.bankroll is not None and sum(commitments.values()) > self.bankroll:
            raise ValueError("Commitments exceed bankroll")
        object.__setattr__(self, "commitments", commitments)
        if len(set(self.required_question_ids)) != len(self.required_question_ids):
            raise ValueError("Duplicate required question")
        if self.lock_status not in {"KNOWN", "UNKNOWN"}:
            raise ValueError("Invalid lock clock status")
        if (self.lock_at is not None) != (self.lock_status == "KNOWN"):
            raise ValueError("Official lock clock/status disagree")
        if self.lock_at is not None:
            object.__setattr__(self, "lock_at", timestamp(self.lock_at))
            if not self.lock_timezone:
                raise ValueError("Named official lock timezone required")
            from zoneinfo import ZoneInfo

            ZoneInfo(self.lock_timezone)

    @classmethod
    def from_mapping(cls, data):
        return strict_from_mapping(cls, data)


@dataclass(frozen=True)
class Claim:
    claim_id: str
    kind: str
    value: Any
    unit: str | None
    target_scope: str
    evidence_refs: tuple[str, ...] = ()
    published_at: datetime | None = None
    available_at: datetime | None = None
    accessed_at: datetime | None = None
    independent_check_refs: tuple[str, ...] = ()
    status: str = "UNKNOWN"
    assumptions: tuple[str, ...] = ()
    linked_model_inputs: tuple[str, ...] = ()
    rationale: str | None = None

    def __post_init__(self):
        _nonempty(self.claim_id, "claim identity")
        _nonempty(self.target_scope, "claim target scope")
        if self.kind not in {
            "OFFICIAL_TRANSCRIPTION",
            "OBSERVATION",
            "ASSUMPTION",
            "MODEL_HYPOTHESIS",
            "MODEL_OUTPUT",
            "JUDGMENT",
        }:
            raise ValueError("Invalid claim kind")
        if self.status not in {
            "VERIFIED",
            "TRANSCRIBED",
            "CONDITIONAL",
            "UNKNOWN",
            "CONTRADICTED",
        }:
            raise ValueError("Invalid claim status")
        if isinstance(self.value, bool):
            raise ValueError("Boolean cannot be a numerical claim")
        for name in ("published_at", "available_at", "accessed_at"):
            if getattr(self, name) is not None:
                object.__setattr__(self, name, timestamp(getattr(self, name)))
        if self.status == "VERIFIED" and (
            not self.evidence_refs or not self.independent_check_refs
        ):
            raise ValueError("Verified claim requires source and independent check")
        if self.kind == "JUDGMENT" and not self.rationale:
            raise ValueError("Judgment requires a rationale, not a fake source")
        canonical(self.value)

    @classmethod
    def from_mapping(cls, data):
        return strict_from_mapping(cls, data)


@dataclass(frozen=True)
class SourceCheck:
    source_id: str
    status: str
    checked_at: datetime
    snapshot_ref: str | None
    error: str | None = None
    access_scope: str = "ORIGINAL_BODY"

    def __post_init__(self):
        _nonempty(self.source_id, "source identity")
        object.__setattr__(self, "checked_at", timestamp(self.checked_at))
        if self.status not in {
            "SUCCESS",
            "UNCHANGED",
            "FAILURE",
            "STALE",
            "UNAVAILABLE",
            "UNSUPPORTED",
        }:
            raise ValueError("Invalid source acquisition status")
        if self.status in {"SUCCESS", "UNCHANGED"} and (
            not self.snapshot_ref or self.error
        ):
            raise ValueError(
                "Successful source check needs an intact snapshot and no failure"
            )
        if self.access_scope not in {
            "ORIGINAL_BODY",
            "ANCHORED_SNAPSHOT",
            "EXCERPT",
            "UNAVAILABLE",
        }:
            raise ValueError("Invalid acquired-source scope")


@dataclass(frozen=True)
class SourceCoverage:
    source_plan_hash: str
    required_source_ids: tuple[str, ...]
    checks: tuple[SourceCheck | Mapping[str, Any], ...]
    scan_started_at: datetime
    scan_completed_at: datetime
    cutoff: datetime
    required_predicates: Mapping[str, bool | None]

    def __post_init__(self):
        for name in ("scan_started_at", "scan_completed_at", "cutoff"):
            object.__setattr__(self, name, timestamp(getattr(self, name)))
        if self.scan_completed_at < self.scan_started_at:
            raise ValueError("Source scan chronology reversed")
        checks = tuple(
            strict_from_mapping(SourceCheck, r) if isinstance(r, Mapping) else r
            for r in self.checks
        )
        object.__setattr__(self, "checks", checks)
        if len({r.source_id for r in checks}) != len(checks) or len(
            set(self.required_source_ids)
        ) != len(self.required_source_ids):
            raise ValueError("Duplicate coverage source")
        if any(
            v is not None and type(v) is not bool
            for v in self.required_predicates.values()
        ):
            raise ValueError("Coverage predicates must be boolean/unknown")
        if any(
            not self.scan_started_at <= r.checked_at <= self.scan_completed_at
            for r in checks
        ):
            raise ValueError("Acquisition check lies outside scan occurrence")

    @property
    def complete(self):
        by = {r.source_id: r for r in self.checks}
        return (
            bool(self.required_source_ids)
            and all(
                s in by
                and by[s].status in {"SUCCESS", "UNCHANGED"}
                and by[s].access_scope in {"ORIGINAL_BODY", "ANCHORED_SNAPSHOT"}
                for s in self.required_source_ids
            )
            and all(v is True for v in self.required_predicates.values())
        )

    @classmethod
    def from_mapping(cls, data):
        return strict_from_mapping(cls, data)


def answer_domain_from_question(question):
    domain = question.get("answer_domain")
    if domain is not None:
        return AnswerDomain.from_mapping(domain)
    # An evaluated candidate set is an explicit planning domain, never evidence
    # that the website's legal answer domain is exhausted.
    return AnswerDomain(
        values=tuple(question.get("answers", ())),
        status="CONDITIONAL" if question.get("answers") else "UNKNOWN",
    )


def payoff_contract_from_question(question):
    from ..models import PayoutDefinition
    from ..validation import payout_errors, require_valid

    raw = question.get("payoff", {})
    allowed = ({f.name for f in fields(PayoutDefinition)} - {"band_definitions"}) | {
        "bands"
    }
    if set(raw) - allowed:
        raise ValueError(
            "Unregistered payoff fields: " + ",".join(sorted(set(raw) - allowed))
        )
    payout = PayoutDefinition.from_mapping(raw)
    require_valid(payout_errors(payout))
    bands = raw.get("bands") or {
        "bullseye": {
            "kind": "ABSOLUTE",
            "amount": str(payout.bullseye_tolerance),
            "unit": "TARGET_UNITS",
        },
        "partial": {
            "kind": "ABSOLUTE",
            "amount": str(payout.partial_tolerance),
            "unit": "TARGET_UNITS",
        },
    }
    amounts = {
        "bullseye": payout.bullseye_payout_at_reference_stake,
        "partial_only": payout.partial_payout_at_reference_stake,
        "miss": payout.miss_payout_at_reference_stake,
    }
    gross = {
        k: None
        if payout.payout_semantics == "unknown"
        else (
            v
            + (
                payout.reference_stake
                if payout.payout_semantics == "profit" and k != "miss"
                else 0
            )
        )
        / payout.reference_stake
        for k, v in amounts.items()
    }
    domain = answer_domain_from_question(question)
    verified = (
        domain.status == "VERIFIED"
        and payout.payout_semantics != "unknown"
        and payout.scaling_confirmed
        and bool(raw.get("bands"))
        and all(v.get("status") == "VERIFIED" for v in raw["bands"].values())
    )
    void = question.get("void_gross_return")
    return PayoffContract(
        domain,
        payout.reference_stake,
        bands,
        gross,
        "PROPORTIONAL"
        if payout.scaling_confirmed and payout.scaling_rule == "proportional"
        else "UNKNOWN",
        void_rule="EXPLICIT" if void is not None else "UNKNOWN",
        void_gross_return=void,
        status="VERIFIED" if verified else "CONDITIONAL",
        conditional_case_id=None if verified else "DISPLAYED_PAYOUT_PLANNING",
        evidence_refs=tuple(
            str(s)
            for s in (
                payout.scaling_confirmation_source,
                payout.semantics_confirmation_source,
            )
            if s
        ),
    )


def round_mechanics_from_mapping(raw, *, official_lock=None, questions=()):
    allowed = {
        "bankroll",
        "cash_retained",
        "full_deployment",
        "stake_minimum",
        "stake_maximum",
        "stake_quantum",
        "required_question_ids",
        "commitments",
        "removal_allowed",
        "lock_at",
        "lock_timezone",
        "lock_status",
        "status",
        "evidence_refs",
        "quantum_status",
        "evidence",
        "scaling",
        "payout_semantics",
    }
    if set(raw) - allowed:
        raise ValueError("Unregistered round mechanics fields")
    data = {
        k: v for k, v in raw.items() if k in {f.name for f in fields(RoundMechanics)}
    }
    data.setdefault("bankroll", None)
    data.setdefault("cash_retained", None)
    data.setdefault("full_deployment", None)
    data["status"] = str(data.get("status", "CONDITIONAL")).upper()
    if "evidence" in raw:
        data["evidence_refs"] = (*data.get("evidence_refs", ()), str(raw["evidence"]))
    if data.get("stake_quantum") is not None:
        data.setdefault("quantum_status", "PLANNING_CONVENTION")
    if official_lock and official_lock.get("status") in {"KNOWN", "VERIFIED"}:
        data.update(
            lock_at=official_lock.get("at"),
            lock_timezone=official_lock.get("timezone", official_lock.get("zone")),
            lock_status="KNOWN",
        )
    data.setdefault(
        "required_question_ids",
        tuple(q["question_id"] for q in questions if q.get("optional") is False),
    )
    commitments = {
        q["question_id"]: q.get("commitment", q.get("fixed_stake"))
        for q in questions
        if q.get("commitment", q.get("fixed_stake")) is not None
    }
    if commitments:
        data["commitments"] = {**data.get("commitments", {}), **commitments}
    return RoundMechanics.from_mapping(data)
