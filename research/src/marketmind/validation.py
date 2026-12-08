"""Checks definitions, numeric inputs, probabilities, stakes and round consistency."""

import re
from decimal import Decimal
from typing import Iterable, Mapping

from .models import (
    CompetitionConfig,
    Forecast,
    PayoutDefinition,
    Question,
    decimal,
    timestamp,
)

PROBABILITY_TOLERANCE = Decimal("0.000000001")


class ValidationError(ValueError):
    def __init__(self, errors: Iterable[str]):
        self.errors = list(errors)
        super().__init__("; ".join(self.errors))


def require_valid(errors: list[str]) -> None:
    if errors:
        raise ValidationError(errors)


def probability_errors(probabilities: Iterable[Decimal | None]) -> list[str]:
    values = tuple(probabilities)
    if len(values) != 3:
        return ["Exactly three outcome probabilities are required"]
    if all(v is None for v in values):
        return []
    if any(v is None for v in values):
        return ["Provide all three probabilities or leave all three unknown"]
    try:
        numbers = tuple(decimal(v) for v in values)
    except ValueError as exc:
        return [str(exc)]
    errors = []
    if any(v < 0 or v > 1 for v in numbers):
        errors.append("Probabilities must be between 0 and 1")
    if abs(sum(numbers) - 1) > PROBABILITY_TOLERANCE:
        errors.append("Probabilities must sum to 1 (partial-only excludes bullseye)")
    return errors


def config_errors(config: CompetitionConfig) -> list[str]:
    errors = []
    if not config.name.strip():
        errors.append("Competition name is required")
    if min(config.total_rounds, config.questions_per_round, config.year) <= 0:
        errors.append("Round count, question count and year must be positive")
    if (
        not 0
        < config.min_stake_per_trade
        <= config.max_stake_per_trade
        <= config.starting_coins_per_round
    ):
        errors.append("Invalid minimum/maximum stake or round budget")
    if config.confidence_minimum > config.confidence_maximum:
        errors.append("Confidence bounds are reversed")
    if not 1 <= config.minimum_answers_for_next_balance <= config.questions_per_round:
        errors.append("Invalid participation minimum")
    return errors


def payout_errors(payout: PayoutDefinition) -> list[str]:
    errors = []
    for key in (
        "reference_stake",
        "bullseye_tolerance",
        "partial_tolerance",
        "bullseye_payout_at_reference_stake",
        "partial_payout_at_reference_stake",
        "miss_payout_at_reference_stake",
    ):
        try:
            decimal(getattr(payout, key))
        except ValueError as exc:
            errors.append(f"{key}: {exc}")
    if errors:
        return errors
    if payout.reference_stake <= 0:
        errors.append("Reference stake must be positive")
    if payout.band_definitions is None and (
        not 0 <= payout.bullseye_tolerance <= payout.partial_tolerance
        or payout.partial_tolerance <= 0
    ):
        errors.append("Invalid bullseye/partial tolerance ordering")
    if payout.band_definitions is not None:
        from .models import BandDefinition

        bands = payout.band_definitions
        if len(bands) != 2 or not all(isinstance(b, BandDefinition) for b in bands):
            errors.append("Two typed bullseye/partial bands required")
        else:
            bull, partial = bands
            if (bull.kind, bull.unit, bull.reference) != (
                partial.kind,
                partial.unit,
                partial.reference,
            ) or bull.amount > partial.amount:
                errors.append(
                    "Bullseye band must nest within the same partial event convention"
                )
            if bull.amount == partial.amount and (
                (bull.lower_inclusive and not partial.lower_inclusive)
                or (bull.upper_inclusive and not partial.upper_inclusive)
            ):
                errors.append(
                    "Bullseye endpoints must be a subset of partial endpoints"
                )
    if (
        min(
            payout.bullseye_payout_at_reference_stake,
            payout.partial_payout_at_reference_stake,
            payout.miss_payout_at_reference_stake,
        )
        < 0
    ):
        errors.append("Displayed payouts cannot be negative")
    if type(payout.scaling_confirmed) is not bool:
        errors.append("Scaling confirmation must be a boolean")
    if payout.scaling_confirmed:
        if payout.scaling_rule != "proportional":
            errors.append(
                "Confirmed scaling rule is unsupported; implement it explicitly"
            )
        if (
            not payout.scaling_confirmation_source
            or not payout.scaling_confirmation_source.strip()
        ):
            errors.append("Confirmed scaling requires an evidence source")
    elif payout.scaling_rule is not None:
        errors.append("An unconfirmed scaling rule must remain null")
    if payout.payout_semantics not in {"unknown", "gross", "profit"}:
        errors.append("Payout semantics must be unknown, gross or profit")
    elif (
        payout.payout_semantics != "unknown"
        and not payout.semantics_confirmation_source
    ):
        errors.append("Confirmed payout semantics require an evidence source")
    return errors


def question_errors(
    questions: Iterable[Question], config: CompetitionConfig, *, complete: bool = True
) -> list[str]:
    questions = list(questions)
    errors = []
    seen = set()
    if complete and len(questions) != config.questions_per_round:
        errors.append(
            f"Complete round requires exactly {config.questions_per_round} questions"
        )
    for q in questions:
        if q.question_id in seen:
            errors.append(f"Duplicate question ID: {q.question_id}")
        seen.add(q.question_id)
        if (
            not re.fullmatch(r"Q\d{2}", q.question_id)
            or not 1 <= int(q.question_id[1:]) <= config.questions_per_round
        ):
            errors.append(f"Invalid question ID: {q.question_id}")
        for key in (
            "title",
            "wording",
            "unit",
            "resolution_authority",
            "resolution_definition",
            "source_document",
        ):
            value = getattr(q, key)
            if not isinstance(value, str) or not value.strip():
                errors.append(f"{q.question_id}: required field {key} is missing")
        if q.forecast_decimal_places < 0:
            errors.append(f"{q.question_id}: negative forecast precision")
        errors.extend(f"{q.question_id}: {e}" for e in payout_errors(q.payout))
    return errors


def forecast_errors(
    forecast: Forecast,
    questions: Mapping[str, Question],
    config: CompetitionConfig,
    previous: Forecast | None = None,
) -> list[str]:
    errors = []
    q = questions.get(forecast.question_id)
    if q is None:
        errors.append(f"Unknown question ID: {forecast.question_id}")
    errors.extend(probability_errors(forecast.probabilities))
    try:
        stake = decimal(forecast.stake)
    except ValueError as exc:
        return errors + [str(exc)]
    if stake < 0:
        errors.append("Stake cannot be negative")
    if stake > 0 and stake < config.min_stake_per_trade:
        errors.append(f"Stake below minimum {config.min_stake_per_trade}")
    if stake > config.max_stake_per_trade:
        errors.append(f"Stake above maximum {config.max_stake_per_trade}")
    if forecast.status not in {"draft", "submitted"}:
        errors.append("Status must be draft or submitted")
    if stake > 0 and (forecast.forecast is None or forecast.confidence is None):
        errors.append("A trade needs a forecast and confidence")
    if forecast.confidence is not None:
        try:
            confidence = decimal(forecast.confidence)
            if not config.confidence_minimum <= confidence <= config.confidence_maximum:
                errors.append("Confidence outside configured bounds")
        except ValueError as exc:
            errors.append(str(exc))
    if forecast.forecast is not None:
        try:
            number = decimal(forecast.forecast)
            if (
                q
                and number * (10**q.forecast_decimal_places)
                != (number * (10**q.forecast_decimal_places)).to_integral_value()
            ):
                errors.append(
                    f"Forecast exceeds {q.forecast_decimal_places} decimal places"
                )
        except ValueError as exc:
            errors.append(str(exc))
    elif any(p is not None for p in forecast.probabilities):
        errors.append("Probabilities require a forecast")
    if forecast.status == "submitted" and (stake <= 0 or forecast.submitted_at is None):
        errors.append(
            "Submitted trade requires a positive stake and submission timestamp"
        )
    if forecast.status == "draft" and forecast.submitted_at is not None:
        errors.append("Draft cannot carry a submission timestamp")
    for value in (forecast.submitted_at, forecast.last_updated_at):
        if value is not None:
            try:
                timestamp(value)
            except ValueError as exc:
                errors.append(str(exc))
    if (
        forecast.submitted_at
        and forecast.last_updated_at
        and forecast.submitted_at > forecast.last_updated_at
    ):
        errors.append("Submission time cannot be after the revision time")
    if previous and previous.status == "submitted":
        if not config.trades_removable_after_placement and (
            stake < config.min_stake_per_trade or forecast.status != "submitted"
        ):
            errors.append("Placed trade cannot be removed or demoted to a draft")
        if forecast.submitted_at != previous.submitted_at:
            errors.append("Original submission timestamp must be preserved")
    return [f"{forecast.question_id}: {e}" for e in errors]


def round_errors(
    forecasts: Iterable[Forecast],
    questions: Mapping[str, Question],
    config: CompetitionConfig,
    *,
    final: bool = False,
    previous: Mapping[str, Forecast] | None = None,
) -> list[str]:
    forecasts = list(forecasts)
    errors, seen = [], set()
    total = Decimal(0)
    for forecast in forecasts:
        if forecast.question_id in seen:
            errors.append(f"Duplicate forecast ID: {forecast.question_id}")
        seen.add(forecast.question_id)
        errors.extend(
            forecast_errors(
                forecast, questions, config, (previous or {}).get(forecast.question_id)
            )
        )
        try:
            total += decimal(forecast.stake)
        except ValueError:
            pass
    if total > config.starting_coins_per_round:
        errors.append(
            f"Round budget exceeded: {total} > {config.starting_coins_per_round}"
        )
    if final and total != config.starting_coins_per_round:
        errors.append(
            f"Final allocation must equal {config.starting_coins_per_round}; found {total}"
        )
    for key, old in (previous or {}).items():
        if old.status == "submitted" and key not in seen:
            errors.append(f"{key}: placed trade omitted from proposed allocation")
    return errors
