"""Applies explicitly configured change thresholds."""

from dataclasses import dataclass
from decimal import Decimal

from ..models import decimal


@dataclass(frozen=True)
class ChangeRule:
    """Thresholds are in variable units for absolute, fraction units for relative."""

    variable: str
    medium: Decimal
    high: Decimal
    mode: str = "absolute"

    def __post_init__(self):
        medium, high = decimal(self.medium), decimal(self.high)
        if (
            not isinstance(self.variable, str)
            or not self.variable.strip()
            or self.mode not in {"absolute", "relative"}
        ):
            raise ValueError("Named variable and supported rule mode required")
        if not 0 <= medium <= high:
            raise ValueError("Require 0 <= medium <= high")
        object.__setattr__(self, "medium", medium)
        object.__setattr__(self, "high", high)


@dataclass(frozen=True)
class Materiality:
    level: str
    requires_review: bool
    reason: str
    change: Decimal | None = None


def classify_change(old, new, rule: ChangeRule | None = None):
    if rule is None:
        return Materiality("unclassified", True, "No researched rule configured")
    if not isinstance(rule, ChangeRule):
        raise ValueError("Expected a ChangeRule")
    if old is None or new is None:
        return Materiality("unclassified", True, "Old/new value missing")
    old, new = decimal(old), decimal(new)
    change = abs(new - old)
    if rule.mode == "relative":
        if old == 0:
            return Materiality(
                "unclassified", True, "Relative change undefined at zero"
            )
        change /= abs(old)
    level = (
        "high" if change >= rule.high else "medium" if change >= rule.medium else "low"
    )
    return Materiality(
        level, level != "low", "Explicit configured rule applied", change
    )
