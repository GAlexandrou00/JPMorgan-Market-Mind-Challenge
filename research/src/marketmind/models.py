"""Defines typed competition, question, forecast, revision and result records plus numeric/time parsing."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Mapping


def decimal(value: object) -> Decimal:
    if isinstance(value, bool) or value is None:
        raise ValueError(f"Expected a finite number, got {value!r}")
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"Invalid numeric value: {value!r}") from exc
    if not result.is_finite():
        raise ValueError("NaN and infinity are not valid data")
    return result


def optional_decimal(value: object) -> Decimal | None:
    return None if value is None or value == "" else decimal(value)


def timestamp(value: object) -> datetime:
    try:
        result = (
            value if isinstance(value, datetime) else datetime.fromisoformat(str(value))
        )
    except ValueError as exc:
        raise ValueError(f"Invalid ISO timestamp: {value!r}") from exc
    if result.tzinfo is None or result.utcoffset() is None:
        raise ValueError("Timestamps must include a timezone")
    return result


def optional_timestamp(value: object) -> datetime | None:
    return None if value is None or value == "" else timestamp(value)


def boolean(value: object) -> bool:
    if type(value) is not bool:
        raise ValueError(f"Expected YAML true/false, got {value!r}")
    return value


def integer(value: object) -> int:
    number = decimal(value)
    if number != number.to_integral_value():
        raise ValueError(f"Expected an integer, got {value!r}")
    return int(number)


@dataclass(frozen=True)
class CompetitionConfig:
    name: str
    year: int
    total_rounds: int
    questions_per_round: int
    starting_coins_per_round: Decimal
    min_stake_per_trade: Decimal
    max_stake_per_trade: Decimal
    confidence_minimum: Decimal
    confidence_maximum: Decimal
    points_per_answer: int
    round_points_cap: int
    bonuses_per_round: int
    confidence_scoring_role_confirmed: bool
    minimum_answers_for_next_balance: int
    trades_removable_after_placement: bool

    @classmethod
    def from_mapping(cls, data: Mapping) -> "CompetitionConfig":
        c, r, s, p, f = (
            data[k]
            for k in ("competition", "rounds", "staking", "points", "confidence")
        )
        return cls(
            str(c["name"]),
            integer(c["year"]),
            integer(r["total"]),
            integer(r["questions_per_round"]),
            decimal(r["starting_coins_per_round"]),
            decimal(s["min_stake_per_trade"]),
            decimal(s["max_stake_per_trade"]),
            decimal(f["minimum"]),
            decimal(f["maximum"]),
            integer(p["points_per_answer"]),
            integer(p["round_points_cap"]),
            integer(p["bonuses_per_round"]),
            boolean(f["scoring_role_confirmed"]),
            integer(r["minimum_answers_for_next_balance"]),
            boolean(s["trades_removable_after_placement"]),
        )


@dataclass(frozen=True)
class BandDefinition:
    """Evidenced symmetric event predicate; relative denominators are explicit."""

    kind: str
    amount: Decimal
    unit: str = "TARGET_UNITS"
    reference: str | None = None
    lower_inclusive: bool = True
    upper_inclusive: bool = True
    evidence_refs: tuple[str, ...] = ()
    status: str = "CONDITIONAL"

    def __post_init__(self):
        object.__setattr__(self, "amount", decimal(self.amount))
        if self.amount < 0 or self.kind not in {"ABSOLUTE", "RELATIVE"}:
            raise ValueError("Invalid band kind/amount")
        if self.kind == "ABSOLUTE" and (
            self.unit != "TARGET_UNITS" or self.reference is not None
        ):
            raise ValueError("Absolute bands use target units without a denominator")
        if self.kind == "RELATIVE" and (
            self.unit not in {"FRACTION", "PERCENT"}
            or self.reference not in {"ANSWER", "ACTUAL"}
        ):
            raise ValueError("Relative band unit and denominator must be evidenced")
        if (
            type(self.lower_inclusive) is not bool
            or type(self.upper_inclusive) is not bool
        ):
            raise ValueError("Band endpoint conventions must be booleans")
        if (
            self.status not in {"VERIFIED", "CONDITIONAL"}
            or self.status == "VERIFIED"
            and not self.evidence_refs
        ):
            raise ValueError("Verified band requires evidence")

    @classmethod
    def from_mapping(cls, data):
        allowed = {
            "kind",
            "amount",
            "unit",
            "reference",
            "lower_inclusive",
            "upper_inclusive",
            "evidence_refs",
            "status",
        }
        if (
            not isinstance(data, Mapping)
            or set(data) - allowed
            or not {"kind", "amount"} <= set(data)
        ):
            raise ValueError("Unknown/missing band fields")
        return cls(**data)

    @property
    def coefficient(self):
        return self.amount / (100 if self.unit == "PERCENT" else 1)

    def contains(self, answer, actual):
        answer, actual = decimal(answer), decimal(actual)
        scale = (
            1
            if self.kind == "ABSOLUTE"
            else abs(answer if self.reference == "ANSWER" else actual)
        )
        width = self.coefficient * scale
        delta = actual - answer
        return (delta >= -width if self.lower_inclusive else delta > -width) and (
            delta <= width if self.upper_inclusive else delta < width
        )


@dataclass(frozen=True)
class PayoutDefinition:
    reference_stake: Decimal
    bullseye_tolerance: Decimal
    partial_tolerance: Decimal
    bullseye_payout_at_reference_stake: Decimal
    partial_payout_at_reference_stake: Decimal
    miss_payout_at_reference_stake: Decimal
    scaling_confirmed: bool = False
    scaling_rule: str | None = None
    scaling_confirmation_source: str | None = None
    payout_semantics: str = "unknown"
    semantics_confirmation_source: str | None = None
    band_definitions: tuple[BandDefinition, BandDefinition] | None = None

    @classmethod
    def from_mapping(cls, data: Mapping) -> "PayoutDefinition":
        keys = (
            "reference_stake",
            "bullseye_tolerance",
            "partial_tolerance",
            "bullseye_payout_at_reference_stake",
            "partial_payout_at_reference_stake",
            "miss_payout_at_reference_stake",
        )
        return cls(
            *(decimal(data[k]) for k in keys),
            boolean(data["scaling_confirmed"]),
            data.get("scaling_rule"),
            data.get("scaling_confirmation_source"),
            data["payout_semantics"],
            data.get("semantics_confirmation_source"),
            tuple(
                BandDefinition.from_mapping(data["bands"][tier])
                for tier in ("bullseye", "partial")
            )
            if data.get("bands") is not None
            else None,
        )


@dataclass(frozen=True)
class Question:
    question_id: str
    title: str
    wording: str
    analysis_category: str
    unit: str
    forecast_decimal_places: int
    resolution_authority: str
    resolution_definition: str
    payout: PayoutDefinition
    scheduled_at: datetime | None
    scheduled_date: str | None
    first_publication_only: bool | None
    source_document: str

    @classmethod
    def from_mapping(cls, data: Mapping) -> "Question":
        r = data["resolution"]
        first = r["first_publication_only"]
        if first is not None:
            boolean(first)
        return cls(
            data["question_id"],
            data["title"],
            data["wording"],
            data["analysis_category"],
            data["unit"],
            integer(data["forecast_decimal_places"]),
            r["authority"],
            r["definition"],
            PayoutDefinition.from_mapping(data["payout"]),
            optional_timestamp(r["scheduled_at"]),
            r["scheduled_date"],
            first,
            data["source"]["document"],
        )


@dataclass(frozen=True)
class Forecast:
    question_id: str
    forecast: Decimal | None = None
    stake: Decimal = Decimal(0)
    confidence: Decimal | None = None
    p_bullseye: Decimal | None = None
    p_partial_only: Decimal | None = None
    p_miss: Decimal | None = None
    expected_gross_payout: Decimal | None = None
    expected_profit: Decimal | None = None
    submitted_at: datetime | None = None
    last_updated_at: datetime | None = None
    status: str = "draft"

    @property
    def probabilities(self) -> tuple[Decimal | None, Decimal | None, Decimal | None]:
        return self.p_bullseye, self.p_partial_only, self.p_miss

    @classmethod
    def from_mapping(cls, data: Mapping) -> "Forecast":
        entered_stake = data.get("stake")
        return cls(
            data["question_id"],
            optional_decimal(data.get("forecast")),
            Decimal(0)
            if entered_stake is None or entered_stake == ""
            else decimal(entered_stake),
            optional_decimal(data.get("confidence")),
            *(
                optional_decimal(data.get(k))
                for k in (
                    "p_bullseye",
                    "p_partial_only",
                    "p_miss",
                    "expected_gross_payout",
                    "expected_profit",
                )
            ),
            optional_timestamp(data.get("submitted_at")),
            optional_timestamp(data.get("last_updated_at")),
            data.get("status", "draft"),
        )


@dataclass(frozen=True)
class ForecastRevision:
    timestamp: datetime
    decision: Forecast
    reason: str
    source_notes: str = ""
    previous_hash: str | None = None
    record_hash: str | None = None


@dataclass(frozen=True)
class Result:
    question_id: str
    actual_outcome: Decimal
    resolved_at: datetime
    resolution_source: str
    absolute_error: Decimal | None = None
    bullseye_hit: bool | None = None
    partial_hit: bool | None = None
    miss: bool | None = None
    stake_at_lock: Decimal | None = None
    payout: Decimal | None = None
    net_profit: Decimal | None = None
    notes: str = ""
