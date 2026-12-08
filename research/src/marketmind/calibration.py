"""Analyzes resolved submissions, exclusive event probabilities and revision performance."""

from collections import defaultdict
from decimal import Decimal

from .models import decimal
from .scoring import (
    EVENTS,
    UnsupportedMechanic,
    bands_for_payout,
    classify_outcome,
    expected_value,
    gross_and_profit,
    payout_for_event,
)
from .validation import probability_errors, require_valid


def brier_score(probabilities, event: str) -> Decimal:
    """Three-category Brier score, range 0–2; not a score of the raw continuous value."""
    require_valid(probability_errors(probabilities))
    if event not in EVENTS or any(p is None for p in probabilities):
        raise ValueError("Brier score requires a defined event and three probabilities")
    return sum(
        (
            (decimal(p) - int(name == event)) ** 2
            for name, p in zip(EVENTS, probabilities)
        ),
        Decimal(0),
    )


def _mean(values):
    values = [v for v in values if v is not None]
    return sum(values, Decimal(0)) / len(values) if values else None


def calibration_bins(observations, event: str, bins: int = 5):
    if event not in EVENTS or bins <= 0:
        raise ValueError("A defined event and positive bin count are required")
    groups = defaultdict(list)
    for row in observations:
        p = row["probabilities"][EVENTS.index(event)]
        if p is not None:
            groups[min(int(p * bins), bins - 1)].append(
                (p, Decimal(row["event"] == event))
            )
    return [
        {
            "lower": Decimal(i) / bins,
            "upper": Decimal(i + 1) / bins,
            "upper_inclusive": i == bins - 1,
            "count": len(groups[i]),
            "mean_probability": _mean([p for p, _ in groups[i]]),
            "observed_frequency": _mean([hit for _, hit in groups[i]]),
        }
        for i in range(bins)
    ]


def _metrics(rows):
    by_unit = defaultdict(list)
    for row in rows:
        by_unit[row["unit"]].append(row["absolute_error"])
    n = len(rows)
    paired = [
        row
        for row in rows
        if row["expected_displayed_payout"] is not None
        and row["observed_displayed_payout"] is not None
    ]
    supported_gross = [
        row
        for row in rows
        if row["expected_gross_payout"] is not None
        and row["observed_gross_payout"] is not None
    ]
    return {
        "count": n,
        "bullseye_rate": Decimal(sum(row["event"] == "bullseye" for row in rows)) / n
        if n
        else None,
        "partial_only_rate": Decimal(
            sum(row["event"] == "partial_only" for row in rows)
        )
        / n
        if n
        else None,
        "miss_rate": Decimal(sum(row["event"] == "miss" for row in rows)) / n
        if n
        else None,
        "mean_absolute_error_by_unit": {
            unit: {"count": len(values), "mean_absolute_error": _mean(values)}
            for unit, values in by_unit.items()
        },
        "mean_tolerance_normalized_error": _mean(
            [row["normalized_error"] for row in rows]
        ),
        "average_confidence": _mean([row["confidence"] for row in rows]),
        "mean_categorical_brier": _mean([row["brier"] for row in rows]),
        "brier_sample_count": sum(row["brier"] is not None for row in rows),
        "paired_expected_vs_observed_display_count": len(paired),
        "paired_expected_displayed_payout": sum(
            (row["expected_displayed_payout"] for row in paired), Decimal(0)
        )
        if paired
        else None,
        "paired_observed_displayed_payout": sum(
            (row["observed_displayed_payout"] for row in paired), Decimal(0)
        )
        if paired
        else None,
        "paired_expected_vs_observed_gross_count": len(supported_gross),
        "paired_expected_gross_payout": sum(
            (row["expected_gross_payout"] for row in supported_gross), Decimal(0)
        )
        if supported_gross
        else None,
        "paired_observed_gross_payout": sum(
            (row["observed_gross_payout"] for row in supported_gross), Decimal(0)
        )
        if supported_gross
        else None,
    }


def performance_report(observations):
    rows = list(observations)
    groups = {}
    for field in ("round", "category", "stake"):
        grouped = defaultdict(list)
        for row in rows:
            grouped[str(row[field])].append(row)
        groups[f"by_{field}"] = {
            key: _metrics(values) for key, values in sorted(grouped.items())
        }
    confidence = defaultdict(list)
    for row in rows:
        if row["confidence"] is not None:
            confidence[min(int(row["confidence"] / 20), 4)].append(row)
    return {
        "overall": _metrics(rows),
        **groups,
        "event_calibration": {event: calibration_bins(rows, event) for event in EVENTS},
        "confidence_groups": [
            {
                "lower": i * 20,
                "upper": (i + 1) * 20,
                "upper_inclusive": i == 4,
                **_metrics(confidence[i]),
            }
            for i in range(5)
        ],
        "interpretation": "Confidence is a stored slider value, not a probability. Counts are small; avoid mechanically extrapolating performance.",
    }


def round_observations(number, questions, locked, results):
    rows = []
    for result in results:
        forecast = locked.get(result.question_id)
        if forecast is None:
            continue
        q = questions[result.question_id]
        event = classify_outcome(forecast.forecast, result.actual_outcome, q.payout)
        expected_display = expected_gross = expected_profit = observed_gross = (
            observed_profit
        ) = None
        reason = None
        try:
            ev = expected_value(forecast, q.payout)
            expected_display, expected_gross, expected_profit = (
                ev.expected_displayed_payout,
                ev.expected_gross_payout,
                ev.expected_profit,
            )
            reason = ev.unavailable_reason
        except UnsupportedMechanic as exc:
            reason = str(exc)
        if result.payout is not None:
            observed_gross, observed_profit = gross_and_profit(
                result.payout, forecast.stake, event, q.payout
            )
        error = forecast.forecast - result.actual_outcome
        partial_band = bands_for_payout(q.payout)[1]
        if partial_band.kind == "ABSOLUTE":
            normalization_width = partial_band.coefficient
        else:
            reference = (
                forecast.forecast
                if partial_band.reference == "ANSWER"
                else result.actual_outcome
            )
            normalization_width = partial_band.coefficient * abs(reference)
        # A zero-width band has no meaningful error scale, even for an exact hit.
        normalized_error = (
            abs(error) / normalization_width if normalization_width else None
        )
        rows.append(
            {
                "round": number,
                "question_id": q.question_id,
                "category": q.analysis_category,
                "unit": q.unit,
                "forecast": forecast.forecast,
                "actual": result.actual_outcome,
                "error": error,
                "absolute_error": abs(error),
                "normalized_error": normalized_error,
                "normalization_width": normalization_width,
                "event": event,
                "stake": forecast.stake,
                "confidence": forecast.confidence,
                "probabilities": forecast.probabilities,
                "brier": brier_score(forecast.probabilities, event)
                if all(p is not None for p in forecast.probabilities)
                else None,
                "expected_displayed_payout": expected_display,
                "expected_gross_payout": expected_gross,
                "expected_profit": expected_profit,
                "observed_displayed_payout": result.payout,
                "observed_gross_payout": observed_gross,
                "observed_profit": observed_profit,
                "ev_unavailable_reason": reason,
            }
        )
    return rows


def revision_review(revisions, questions, results, *, locked_at):
    actuals = {r.question_id: r.actual_outcome for r in results}
    groups = defaultdict(list)
    excluded_drafts = 0
    for revision in revisions:
        f = revision.decision
        if revision.timestamp >= locked_at or f.question_id not in actuals:
            continue
        if f.status != "submitted":
            excluded_drafts += 1
            continue
        groups[f.question_id].append(revision)
    comparisons = []
    for qid, history in groups.items():
        q, actual = questions[qid], actuals[qid]
        history.sort(key=lambda r: r.timestamp)
        for before, after in zip(history, history[1:]):
            events = [
                classify_outcome(r.decision.forecast, actual, q.payout)
                for r in (before, after)
            ]
            errors = [abs(r.decision.forecast - actual) for r in (before, after)]
            scores = [
                brier_score(r.decision.probabilities, event)
                if all(p is not None for p in r.decision.probabilities)
                else None
                for r, event in zip((before, after), events)
            ]
            payouts, profits = [], []
            for r, event in zip((before, after), events):
                try:
                    value = payout_for_event(q.payout, r.decision.stake, event)
                    _, profit = gross_and_profit(
                        value, r.decision.stake, event, q.payout
                    )
                    payouts.append(value)
                    profits.append(profit)
                except UnsupportedMechanic:
                    payouts.append(None)
                    profits.append(None)
            comparisons.append(
                {
                    "question_id": qid,
                    "unit": q.unit,
                    "before": before.timestamp,
                    "after": after.timestamp,
                    "after_reason": after.reason,
                    "absolute_error_improvement": errors[0] - errors[1],
                    "brier_improvement": scores[0] - scores[1]
                    if all(s is not None for s in scores)
                    else None,
                    "modeled_displayed_payout_change": payouts[1] - payouts[0]
                    if all(p is not None for p in payouts)
                    else None,
                    "modeled_profit_change": profits[1] - profits[0]
                    if all(p is not None for p in profits)
                    else None,
                }
            )
    return {
        "comparisons": comparisons,
        "comparison_count": len(comparisons),
        "improved_error_count": sum(
            row["absolute_error_improvement"] > 0 for row in comparisons
        ),
        "worsened_error_count": sum(
            row["absolute_error_improvement"] < 0 for row in comparisons
        ),
        "draft_revisions_not_evaluated": excluded_drafts,
        "interpretation": "Positive error/Brier improvement means better. Payout changes are modeled only with supported mechanics; they are not observed trade results.",
    }


def cost_matched_shadow_comparison(corpus):
    """Compare frozen arms on identical cases/allowances; never adopt a policy.

    Supplied journal references are evidence identities, not external attestation.
    Retrospective/replay rows remain mechanics diagnostics even with early dates.
    Missing arms and failed cases remain in the report rather than survivorship
    filtering. Proper losses reuse the full-law scientific scoring implementation.
    """
    from math import isfinite
    from .forecasting.model_validation import proper_loss
    from .forecasting.proposal import resolve_law, timestamp, content_hash

    arms = corpus.get("arms", [])
    mode = corpus.get("mode")
    if (
        mode not in {"PROSPECTIVE", "FROZEN_REPLAY"}
        or len(set(arms)) != len(arms)
        or len(arms) < 2
    ):
        raise ValueError(
            "Named distinct shadow arms and explicit prospective/replay mode required"
        )
    rows = corpus.get("rows", [])
    groups = {}
    scored = []
    seen = set()
    common = (
        "target_hash",
        "information_cutoff",
        "information_hash",
        "required_coverage_hash",
        "allowance",
        "primary_loss",
        "metric_group",
    )
    dimensions = {"requests", "bytes", "compute_seconds", "elapsed_seconds"}
    for row in rows:
        key = (row["case_id"], row["arm_id"])
        if row["arm_id"] not in arms or key in seen:
            raise ValueError("Unknown/duplicate shadow case arm")
        seen.add(key)
        group = groups.setdefault(row["case_id"], {})
        if any(row.get(k) is None for k in common):
            raise ValueError("Missing matching contract")
        if group and any(row[k] != next(iter(group.values()))[k] for k in common):
            raise ValueError("Shadow arms not cost/information matched")
        if set(row["allowance"]) != dimensions or set(row["usage"]) != dimensions:
            raise ValueError(
                "Exact shared allowance/observed usage dimensions required"
            )
        for dimension in dimensions:
            budget = decimal(row["allowance"][dimension])
            used = row["usage"][dimension]
            if budget < 0 or used is not None and not 0 <= decimal(used) <= budget:
                raise ValueError("Shadow usage exceeds matched allowance")
        if (
            row.get("critical_defects", 0) < 0
            or type(row.get("critical_defects", 0)) is not int
        ):
            raise ValueError("Observed nonnegative defect count required")
        item = {
            "case_id": row["case_id"],
            "arm_id": row["arm_id"],
            "metric_group": row["metric_group"],
            "status": row["status"],
            "usage": row["usage"],
            "critical_defects": row.get("critical_defects", 0),
            "loss": None,
        }
        if row["status"] == "COMPLETE":
            for previous in group.values():
                if previous["status"] == "COMPLETE" and any(
                    previous.get(k) != row.get(k)
                    for k in ("actual", "outcome_available_at", "reporting_quantum")
                ):
                    raise ValueError(
                        "Shadow arms must score the same actual/reporting event"
                    )
            law = row["law"]
            journal = row["freeze_receipt"]
            if not journal.get("journal_ref") or journal.get(
                "law_hash"
            ) != content_hash(law):
                raise ValueError("Frozen law/journal binding required")
            freeze = timestamp(journal["accepted_at"])
            available = timestamp(row["outcome_available_at"])
            if (
                timestamp(row["information_cutoff"]) > freeze
                or mode == "PROSPECTIVE"
                and freeze >= available
            ):
                raise ValueError("Prospective freeze must precede outcome availability")
            loss = proper_loss(
                resolve_law(law),
                row["actual"],
                kind=row["primary_loss"],
                reporting_quantum=row.get("reporting_quantum"),
            )
            item["loss"] = str(loss)
            item["finite_loss"] = isfinite(loss)
        elif row["status"] not in {"INCOMPLETE", "FAILED", "UNAVAILABLE"}:
            raise ValueError("Unknown shadow case status")
        group[row["arm_id"]] = row
        scored.append(item)
    missing = {
        case: sorted(set(arms) - set(group))
        for case, group in groups.items()
        if set(arms) != set(group)
    }
    by_key = {(r["case_id"], r["arm_id"]): r for r in scored}
    pairs = []
    for case, group in groups.items():
        if set(group) != set(arms):
            continue
        base = by_key[(case, arms[0])]
        for arm in arms[1:]:
            other = by_key[(case, arm)]
            eligible = all(r.get("finite_loss", False) for r in (base, other))
            pairs.append(
                {
                    "case_id": case,
                    "baseline_arm": arms[0],
                    "comparison_arm": arm,
                    "metric_group": base["metric_group"],
                    "loss_improvement": str(
                        decimal(base["loss"]) - decimal(other["loss"])
                    )
                    if eligible
                    else None,
                    "eligible_pair": eligible,
                }
            )
    return {
        "kind": "ShadowComparison",
        "mode": mode,
        "claim_scope": "PROSPECTIVE_SUPPLIED_RECEIPTS"
        if mode == "PROSPECTIVE"
        else "FROZEN_MECHANICS_ONLY",
        "case_count": len(groups),
        "rows": scored,
        "missing_arms": missing,
        "paired_losses": pairs,
        "automatic_adoption": False,
        "provider_attestation": False,
        "calibration_established": False,
        "corpus_hash": content_hash(corpus),
    }
