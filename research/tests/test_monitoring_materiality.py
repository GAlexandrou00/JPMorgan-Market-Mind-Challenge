"""Checks configured thresholds and unclassified evidence."""

import pytest
from marketmind.monitoring.materiality import ChangeRule, classify_change


def test_no_rule_or_missing_data_requires_review():
    assert classify_change(1, 999).level == "unclassified"
    assert classify_change(1, 999).requires_review
    rule = ChangeRule("synthetic_variable", 2, 5)
    assert classify_change(None, 4, rule).level == "unclassified"
    assert (
        classify_change(
            0, 1, ChangeRule("synthetic_variable", ".1", ".5", "relative")
        ).level
        == "unclassified"
    )


def test_explicit_absolute_relative_rules_and_inclusive_thresholds():
    rule = ChangeRule("synthetic_variable", 2, 5)
    assert classify_change(10, 11, rule).level == "low"
    assert not classify_change(10, 11, rule).requires_review
    assert classify_change(10, 8, rule).level == "medium"
    assert classify_change(10, 15, rule).level == "high"
    relative = ChangeRule("synthetic_variable", ".1", ".5", "relative")
    assert classify_change(-10, -11, relative).level == "medium"
    assert classify_change(10, 15, relative).level == "high"


@pytest.mark.parametrize(
    "medium,high,mode",
    [
        (-1, 2, "absolute"),
        (3, 2, "absolute"),
        ("NaN", 2, "absolute"),
        (1, 2, "unknown"),
    ],
)
def test_invalid_rules(medium, high, mode):
    with pytest.raises(ValueError):
        ChangeRule("synthetic_variable", medium, high, mode)


def test_nonfinite_evidence_is_not_quiet_news():
    with pytest.raises(ValueError):
        classify_change("inf", 1, ChangeRule("synthetic_variable", 1, 2))
