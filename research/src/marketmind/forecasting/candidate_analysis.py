"""Read-only comparisons of admissible answers under explicit predictive laws."""

from dataclasses import dataclass
from decimal import Decimal
from typing import Mapping

from .distributions import DiscreteDistribution
from ..models import decimal, integer
from ..scoring import distribution_band_probabilities, displayed_payouts


@dataclass(frozen=True)
class CandidateMetrics:
    answer: Decimal
    bullseye: Decimal
    partial_only: Decimal
    miss: Decimal
    partial_or_better: Decimal
    outside_bullseye: Decimal
    expected_displayed_payout: Decimal
    displayed_payout_variance: Decimal
    gross_assumption_profit: Decimal
    profit_display_assumption_profit: Decimal


@dataclass(frozen=True)
class CandidateComparison:
    answer: Decimal
    by_model: Mapping[str, CandidateMetrics]
    minimum_bullseye: Decimal
    maximum_bullseye: Decimal
    maximum_miss: Decimal
    minimum_expected_displayed_payout: Decimal
    maximum_expected_displayed_payout: Decimal


def distribution_moments(distribution):
    """Moments include all finite tail mass, in the target's own units."""
    if not isinstance(distribution, DiscreteDistribution):
        raise ValueError("Expected a DiscreteDistribution")
    mean = sum(
        (v * w for v, w in zip(distribution.values, distribution.weights)), Decimal(0)
    )
    variance = sum(
        (
            w * (v - mean) ** 2
            for v, w in zip(distribution.values, distribution.weights)
        ),
        Decimal(0),
    )
    return mean, variance


def candidate_metrics(distribution, answer, payout, *, decimal_places):
    """Exact scoring. Profit results are explicitly conditional interpretations.

    This computes at the observed reference stake, never sets confidence,
    selects stakes, writes a forecast or confirms payout semantics.
    """
    places = integer(decimal_places)
    if places < 0 or places > 12:
        raise ValueError("Invalid decimal precision")
    answer = decimal(answer)
    quantum = Decimal(1).scaleb(-places)
    if answer != answer.quantize(quantum):
        raise ValueError("Answer exceeds official decimal precision")
    probs = distribution_band_probabilities(distribution, answer, payout)
    amounts = displayed_payouts(payout, payout.reference_stake)
    expected = sum((p * a for p, a in zip(probs, amounts)), Decimal(0))
    variance = sum(
        (p * (a - expected) ** 2 for p, a in zip(probs, amounts)), Decimal(0)
    )
    # If the display is profit on a win, stake is still lost on a miss.
    profit_style = (
        probs[0] * amounts[0]
        + probs[1] * amounts[1]
        + probs[2] * (amounts[2] - payout.reference_stake)
    )
    return CandidateMetrics(
        answer,
        *probs,
        probs[0] + probs[1],
        probs[1] + probs[2],
        expected,
        variance,
        expected - payout.reference_stake,
        profit_style,
    )


def compare_candidates(distributions, answers, payout, *, decimal_places):
    """Return all answer rows and model-sensitivity envelopes, without choosing.

    Models are sensitivity alternatives, NOT independent observations or a
    calibrated probability that a PMF is wrong. No normalization across models.
    Explicit conditional model weights belong in ensemble.combine upstream.
    """
    if not distributions or any(
        not isinstance(k, str) or not k.strip() for k in distributions
    ):
        raise ValueError("Nonempty labelled predictive laws required")
    answers = tuple(decimal(a) for a in answers)
    if not answers or len(set(answers)) != len(answers):
        raise ValueError("Nonempty unique candidate answers required")
    result = []
    for answer in answers:
        rows = {
            name: candidate_metrics(law, answer, payout, decimal_places=decimal_places)
            for name, law in distributions.items()
        }
        vals = tuple(rows.values())
        result.append(
            CandidateComparison(
                answer,
                rows,
                min(v.bullseye for v in vals),
                max(v.bullseye for v in vals),
                max(v.miss for v in vals),
                min(v.expected_displayed_payout for v in vals),
                max(v.expected_displayed_payout for v in vals),
            )
        )
    return tuple(result)
