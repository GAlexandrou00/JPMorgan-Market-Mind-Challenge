"""Compares user-supplied stake allocations and supported expected returns."""

from dataclasses import asdict, replace
from decimal import Decimal
from typing import Iterable, Mapping

from .models import CompetitionConfig, Forecast, Question, decimal
from .scoring import UnsupportedMechanic, expected_value
from .validation import ValidationError, round_errors


def total_stake(forecasts: Iterable[Forecast]) -> Decimal:
    return sum((decimal(f.stake) for f in forecasts), Decimal(0))


def remaining_coins(
    forecasts: Iterable[Forecast], config: CompetitionConfig
) -> Decimal:
    return config.starting_coins_per_round - total_stake(forecasts)


def allocation_summary(
    forecasts: Iterable[Forecast],
    questions: Mapping[str, Question],
    config: CompetitionConfig,
    *,
    final: bool = False,
    previous: Mapping[str, Forecast] | None = None,
) -> dict:
    forecasts = list(forecasts)
    errors = round_errors(forecasts, questions, config, final=final, previous=previous)
    rows, unavailable = [], []
    totals = {
        key: Decimal(0)
        for key in (
            "expected_displayed_payout",
            "expected_gross_payout",
            "expected_profit",
        )
    }
    complete = {key: not errors for key in totals}
    for f in forecasts:
        row = asdict(f)
        row.update({key: None for key in totals})
        reason = None
        if f.stake == 0:
            row.update({key: Decimal(0) for key in totals})
        elif f.question_id not in questions:
            reason = "Unknown question"
        elif errors:
            reason = "Allocation has validation errors; correct them before interpreting expected values"
        else:
            try:
                ev = expected_value(f, questions[f.question_id].payout)
                row.update(asdict(ev))
                reason = ev.unavailable_reason
            except (UnsupportedMechanic, ValidationError, ValueError) as exc:
                reason = str(exc)
        for key in totals:
            if row[key] is None:
                complete[key] = False
            else:
                totals[key] += row[key]
        row["ev_unavailable_reason"] = reason
        if reason:
            unavailable.append(f"{f.question_id}: {reason}")
        rows.append(row)
    submitted = sum(f.status == "submitted" for f in forecasts)
    warnings = []
    remainder = remaining_coins(forecasts, config)
    if remainder > 0:
        warnings.append(
            f"{remainder} coins remain unallocated; unallocated coins are lost at lock"
        )
    if submitted < config.minimum_answers_for_next_balance:
        warnings.append(
            "No qualifying submission recorded yet for the next-round balance update"
        )
    return {
        "questions": rows,
        "total_allocated": total_stake(forecasts),
        "remaining_coins": remainder,
        "validation_errors": errors,
        "warnings": warnings,
        "ev_unavailable": unavailable,
        "submitted_answers": submitted,
        "participation_points_from_recorded_submissions": min(
            config.round_points_cap, submitted * config.points_per_answer
        ),
        "bonus_points": None,
        **{key: totals[key] if complete[key] else None for key in totals},
    }


def compare_allocations(
    allocations: Mapping[str, Mapping[str, object]],
    current: Mapping[str, Forecast],
    questions: Mapping[str, Question],
    config: CompetitionConfig,
) -> dict:
    summaries = {}
    for name, allocation in allocations.items():
        if not isinstance(allocation, Mapping):
            raise ValueError(f"Allocation {name!r} must map question IDs to stakes")
        unknown = set(allocation) - set(questions)
        forecasts = [
            replace(
                current.get(qid, Forecast(qid)),
                stake=decimal(allocation.get(qid, 0)),
                expected_gross_payout=None,
                expected_profit=None,
            )
            for qid in questions
        ]
        report = allocation_summary(forecasts, questions, config, previous=current)
        if unknown:
            report["validation_errors"].append(
                f"Unknown allocation IDs: {sorted(unknown)}"
            )
            for key in (
                "expected_displayed_payout",
                "expected_gross_payout",
                "expected_profit",
            ):
                report[key] = None
        summaries[name] = report
    return summaries


def rank_questions(
    forecasts: Iterable[Forecast],
    questions: Mapping[str, Question],
    config: CompetitionConfig,
) -> list[dict]:
    report = allocation_summary(forecasts, questions, config)
    if report["validation_errors"]:
        raise ValidationError(report["validation_errors"])
    rows = [
        {
            "question_id": row["question_id"],
            "expected_profit_per_coin": row["expected_profit"] / row["stake"],
        }
        for row in report["questions"]
        if row["stake"] > 0 and row["expected_profit"] is not None
    ]
    return sorted(
        rows, key=lambda row: (-row["expected_profit_per_coin"], row["question_id"])
    )
