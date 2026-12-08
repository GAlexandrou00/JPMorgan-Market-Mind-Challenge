"""Combines labelled distributions using explicit supplied weights."""

from dataclasses import dataclass
from decimal import Decimal
from typing import Mapping

from .distributions import DiscreteDistribution, normalize_weights
from ..models import decimal


@dataclass(frozen=True)
class Ensemble:
    distribution: DiscreteDistribution
    labels: tuple[str, ...]
    weights: tuple[Decimal, ...]


def combine(
    distributions: Mapping[str, DiscreteDistribution],
    weights: Mapping[str, object],
    *,
    normalize=False,
) -> Ensemble:
    """Mixture of labelled distributions; opt in to normalization explicitly."""
    labels = tuple(distributions)
    if (
        not labels
        or set(labels) != set(weights)
        or any(not isinstance(s, str) or not s.strip() for s in labels)
    ):
        raise ValueError("Nonempty labels and matching weight keys required")
    raw = tuple(decimal(weights[label]) for label in labels)
    normalized = normalize_weights(raw) if normalize else raw
    if any(w < 0 for w in normalized) or sum(normalized, Decimal(0)) != 1:
        raise ValueError("Mixture weights must be nonnegative and sum exactly to one")
    values, masses = [], []
    for label, weight in zip(labels, normalized):
        distribution = distributions[label]
        if not isinstance(distribution, DiscreteDistribution):
            raise ValueError("Each member must be a DiscreteDistribution")
        values.extend(distribution.values)
        masses.extend(weight * mass for mass in distribution.weights)
    # Only numerical rounding is corrected; the source weights above remain exposed.
    result = DiscreteDistribution.from_weights(values, masses, normalize=True)
    return Ensemble(result, labels, normalized)
