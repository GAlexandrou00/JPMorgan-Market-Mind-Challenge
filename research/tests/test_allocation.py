"""Checks allocation totals, commitments and supported comparisons."""

from dataclasses import replace
from decimal import Decimal as D

from marketmind.allocation import (
    allocation_summary,
    compare_allocations,
    rank_questions,
    remaining_coins,
    total_stake,
)


def test_total_and_remaining(forecast, config):
    assert (
        total_stake([forecast, replace(forecast, question_id="Q02", stake=D(2500))])
        == 3500
    )
    assert remaining_coins([forecast], config) == 9000


def test_maximum_allocation(forecast, questions, config):
    portfolio = [
        replace(forecast, question_id=qid, stake=D(2500)) for qid in list(questions)[:4]
    ]
    report = allocation_summary(portfolio, questions, config, final=True)
    assert report["total_allocated"] == 10000
    assert report["remaining_coins"] == 0
    assert report["validation_errors"] == []


def test_over_budget_summary(forecast, questions, config):
    portfolio = [replace(forecast, question_id=qid, stake=D(1100)) for qid in questions]
    report = allocation_summary(portfolio, questions, config)
    assert report["validation_errors"]
    assert report["expected_gross_payout"] is None


def test_comparison_and_unknowns(forecast, questions, config):
    current = {qid: replace(forecast, question_id=qid) for qid in questions}
    report = compare_allocations(
        {"A": {"Q01": 1000}, "B": {"Q01": 1250}, "C": {"Q99": 1000}},
        current,
        questions,
        config,
    )
    assert report["A"]["total_allocated"] == 1000
    assert report["A"]["expected_displayed_payout"] == D("1592.50")
    assert report["A"]["expected_profit"] is None
    assert report["B"]["expected_displayed_payout"] is None
    assert report["B"]["ev_unavailable"]
    assert report["C"]["validation_errors"]
    assert report["C"]["expected_displayed_payout"] is None


def test_no_partial_portfolio_ev(forecast, questions, config):
    report = allocation_summary(
        [forecast, replace(forecast, question_id="Q02", stake=D(1250))],
        questions,
        config,
    )
    assert report["expected_displayed_payout"] is None
    assert report["questions"][0]["expected_displayed_payout"] is not None


def test_ranking_requires_supported_accounting(forecast, questions, config):
    assert rank_questions([forecast], questions, config) == []
    confirmed = {
        qid: replace(
            q,
            payout=replace(
                q.payout,
                payout_semantics="gross",
                semantics_confirmation_source="Synthetic evidence",
            ),
        )
        for qid, q in questions.items()
    }
    assert rank_questions([forecast], confirmed, config)[0][
        "expected_profit_per_coin"
    ] == D(".5925")
