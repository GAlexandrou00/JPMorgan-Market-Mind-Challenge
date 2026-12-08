"""Read-only bullseye-objective diagnostics for explicit stake plans.

Flags are process review screens, not calibrated certainty or stake recommendations.
No payout scaling, optimization, decision writer or outcome-based ranking is used.
"""

from decimal import Decimal, localcontext
from .models import decimal


def bullseye_alignment_review(
    rows, *, bankroll, high_stake_at=None, majority_floor="0.5"
):
    """Audit a complete explicit plan against a stated bullseye priority.

    Default high-stake screen is the equal-share bankroll per question. The 50%
    floor distinguishes majority from submajority bullseye estimates; it never
    establishes that a forecast is safe. Stress floors are sensitivity bounds,
    not confidence bounds. Missing probabilities remain unknown.
    """
    rows = list(rows)
    budget, floor = decimal(bankroll), decimal(majority_floor)
    if not rows or budget <= 0 or not Decimal(0) < floor < Decimal(1):
        raise ValueError("Positive bankroll, rows and a probability floor required")
    ids = [r["question_id"] for r in rows]
    if len(set(ids)) != len(ids):
        raise ValueError("Duplicate question IDs")
    with localcontext() as ctx:
        ctx.prec = 1000
        threshold = (
            decimal(high_stake_at) if high_stake_at is not None else budget / len(rows)
        )
        if threshold <= 0:
            raise ValueError("Positive high-stake screen required")
        detail = []
        total = Decimal(0)
        weighted = {k: Decimal(0) for k in ("bullseye", "partial_only", "miss")}
        complete = True
        low_total = Decimal(0)
        large_low_total = Decimal(0)
        for r in rows:
            stake = decimal(r["stake"])
            total += stake
            if stake < 0:
                raise ValueError("Negative stake")
            probs = [
                None if r.get(k) is None else decimal(r[k])
                for k in ("p_bullseye", "p_partial_only", "p_miss")
            ]
            if any(p is not None and not Decimal(0) <= p <= Decimal(1) for p in probs):
                raise ValueError("Invalid probability")
            if all(p is not None for p in probs) and abs(sum(probs) - 1) > Decimal(
                "1e-9"
            ):
                raise ValueError("Exclusive event probabilities must sum to one")
            large = stake >= threshold
            flags = []
            b, p, m = probs
            stress = (
                None
                if r.get("stress_bullseye_floor") is None
                else decimal(r["stress_bullseye_floor"])
            )
            if stress is not None and not Decimal(0) <= stress <= Decimal(1):
                raise ValueError("Invalid stress probability")
            if all(x is not None for x in probs):
                for key, prob in zip(weighted, probs):
                    weighted[key] += stake * prob
            elif stake > 0:
                complete = False
            if b is not None and b < floor:
                low_total += stake
                if large:
                    large_low_total += stake
                    flags.append("LARGE_STAKE_SUBMAJORITY_BULLSEYE")
            if large:
                if b is None:
                    flags.append("LARGE_STAKE_BULLSEYE_UNKNOWN")
                if stress is None:
                    flags.append("LARGE_STAKE_STRESS_FLOOR_UNKNOWN")
                elif stress < floor:
                    flags.append("LARGE_STAKE_SUBMAJORITY_UNDER_STRESS")
                if r.get("probability_calibrated") is not True:
                    flags.append("LARGE_STAKE_UNCALIBRATED_PROBABILITY")
            bc = pc = None
            if (
                b is not None
                and p is not None
                and r.get("bullseye_reward_at_reference") is not None
                and r.get("partial_reward_at_reference") is not None
            ):
                rb, rp = (
                    decimal(r["bullseye_reward_at_reference"]),
                    decimal(r["partial_reward_at_reference"]),
                )
                if rb < 0 or rp < 0:
                    raise ValueError("Negative reward")
                bc, pc = b * rb, p * rp
                if pc > bc:
                    flags.append("REFERENCE_EXPECTATION_PARTIAL_DOMINATED")
            detail.append(
                {
                    "question_id": r["question_id"],
                    "stake": stake,
                    "p_bullseye": b,
                    "stress_bullseye_floor": stress,
                    "high_stake": large,
                    "review_flags": flags,
                    "bullseye_expected_reference_component": bc,
                    "partial_expected_reference_component": pc,
                }
            )
        if total > budget:
            raise ValueError("Plan exceeds bankroll")
        return {
            "objective": "bullseye_priority",
            "bankroll": budget,
            "total_stake": total,
            "unallocated": budget - total,
            "high_stake_screen": threshold,
            "majority_screen": floor,
            "screens_are_not_certainty_thresholds": True,
            "expected_stake_by_event": weighted if complete else None,
            "stake_weighted_bullseye_probability": weighted["bullseye"] / total
            if complete and total
            else None,
            "stake_on_submajority_bullseye_questions": low_total,
            "large_stake_on_submajority_bullseye_questions": large_low_total,
            "questions": detail,
            "calibration_claim": False,
            "official_decisions_changed": False,
        }
