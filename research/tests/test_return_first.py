"""Checks discrete-tail math, optimality, constraints, dependence and no writers."""

from decimal import Decimal as D
from itertools import product
import copy
import numpy as np
import pytest
from marketmind.return_first import (
    parse_opportunities,
    maximum_expected_return,
    joint_scenarios,
    tail_metrics,
    propose_allocation,
    expected_net,
)


def data():
    return dict(
        schema_version=1,
        bankroll=1000,
        planning_coin_quantum=1,
        mechanics=dict(
            status="verified",
            evidence="Synthetic verified accounting",
            scaling="proportional",
            payout_semantics="gross",
        ),
        policy=dict(
            cvar_confidence=".95",
            maximum_expected_profit_sacrifice_fraction=".01",
            minimum_relative_cvar_improvement=".05",
            dependence_mode="independence_assumption",
        ),
        questions=[
            dict(
                question_id="Q01",
                probabilities=dict(bullseye=".5", partial_only=0, miss=".5"),
                displayed_payouts=dict(bullseye=3000, partial_only=1500, miss=0),
                minimum_stake=0,
                maximum_stake=1000,
            ),
            dict(
                question_id="Q02",
                probabilities=dict(bullseye=1, partial_only=0, miss=0),
                displayed_payouts=dict(bullseye=1400, partial_only=1000, miss=0),
                minimum_stake=0,
                maximum_stake=1000,
            ),
        ],
    )


def test_fractional_atom_cvar_is_not_conditional_mean_beyond_var():
    x = tail_metrics(np.array([0.03, 0.97]), np.array([[0], [1]]), [100], 100, D(".95"))
    assert x["conditional_value_at_risk_loss"] == pytest.approx(60)
    assert x["value_at_risk_loss"] == 0


def test_return_first_bound_and_risk_reduction():
    d = data()
    out = propose_allocation(d)
    assert out["maximum_expected_net"] == 500
    assert out["maximum_expected_profit_stakes"] == {"Q01": 1000, "Q02": 0}
    assert out["stakes"] == {"Q01": 950, "Q02": 50}
    assert out["selected_expected_net"] == 495
    assert out["selected_metrics"]["conditional_value_at_risk_loss"] == pytest.approx(
        930
    )
    assert not out["official_records_changed"]


def test_no_mean_sacrifice_without_material_risk_gain():
    d = data()
    d["policy"]["minimum_relative_cvar_improvement"] = ".10"
    out = propose_allocation(d)
    assert out["selected_plan"] == "maximum_expected_profit"
    assert out["stakes"]["Q01"] == 1000


def test_zero_sacrifice_and_equal_mean_safe_tie():
    d = data()
    d["policy"]["maximum_expected_profit_sacrifice_fraction"] = 0
    d["questions"][1]["displayed_payouts"]["bullseye"] = 1500
    out = propose_allocation(d)
    assert out["selected_expected_net"] == 500
    assert out["stakes"] == {"Q01": 0, "Q02": 1000}


def test_global_grid_optimum_against_exhaustive_small_portfolios():
    d = data()
    d["planning_coin_quantum"] = 50
    out = propose_allocation(d)
    q = parse_opportunities(d)
    joint = joint_scenarios(q, "independence_assumption")
    candidates = []
    for x in range(0, 1001, 50):
        s = {"Q01": D(x), "Q02": D(1000 - x)}
        if expected_net(q, s, D(1000)) >= out["expected_net_floor"]:
            candidates.append(
                tail_metrics(*joint, [x, 1000 - x], 1000, D(".95"))[
                    "conditional_value_at_risk_loss"
                ]
            )
    assert out["risk_candidate_metrics"][
        "conditional_value_at_risk_loss"
    ] == pytest.approx(min(candidates))


def test_dependence_changes_risk_but_not_mean():
    d = data()
    d["questions"][1] = copy.deepcopy(d["questions"][0])
    d["questions"][1]["question_id"] = "Q02"
    q = parse_opportunities(d)
    a = tail_metrics(
        *joint_scenarios(q, "independence_assumption"), [500, 500], 1000, D(".5")
    )
    b = tail_metrics(
        *joint_scenarios(q, "comonotonic_stress"), [500, 500], 1000, D(".5")
    )
    assert a["expected_gross"] == b["expected_gross"]
    assert a["conditional_value_at_risk_loss"] < b["conditional_value_at_risk_loss"]


def test_joint_states_must_match_marginals():
    q = parse_opportunities(data())
    with pytest.raises(ValueError, match="marginals"):
        joint_scenarios(
            q,
            "provided_joint",
            explicit_states=[
                dict(probability=1, events={"Q01": "bullseye", "Q02": "bullseye"})
            ],
        )


def test_conditional_mechanics_need_explicit_planning_permission():
    d = data()
    d["mechanics"]["status"] = "conditional"
    with pytest.raises(ValueError, match="enabled"):
        parse_opportunities(d)
    d["allow_conditional_planning"] = True
    assert propose_allocation(d)["status"] == "CONDITIONAL_PROPOSAL"


@pytest.mark.parametrize("bad", [None, "NaN", True, "1.1", "-.1"])
def test_bad_probabilities_refused(bad):
    d = data()
    d["questions"][0]["probabilities"]["bullseye"] = bad
    with pytest.raises((ValueError, TypeError)):
        parse_opportunities(d)


def test_budget_and_grid_refused():
    q = parse_opportunities(data())
    with pytest.raises(ValueError):
        maximum_expected_return(q, D(3000), D(1))
    with pytest.raises(ValueError):
        maximum_expected_return(q, D("1000.5"), D(1))


def test_input_order_does_not_change_deterministic_proposal():
    d = data()
    a = propose_allocation(d)
    d["questions"].reverse()
    b = propose_allocation(d)
    assert a == b


def test_policy_result_is_a_snapshot_not_a_mutable_input_alias():
    d = data()
    a = propose_allocation(d)
    d["policy"]["maximum_expected_profit_sacrifice_fraction"] = ".02"
    assert a["policy"]["maximum_expected_profit_sacrifice_fraction"] == ".01"


def test_profit_display_counts_returned_stake_only_for_wins():
    d = data()
    d["mechanics"]["payout_semantics"] = "profit"
    q = parse_opportunities(d)[0]
    assert q.gross_per_coin == (D(4), D("2.5"), D(0))


def test_tiny_joint_probability_is_not_silently_dropped():
    d = data()
    d["questions"][0]["probabilities"] = dict(bullseye="1e-400", partial_only=0, miss=1)
    with pytest.raises(ValueError, match="underflow"):
        joint_scenarios(parse_opportunities(d), "independence_assumption")


def test_negative_optimal_profit_cannot_be_sacrificed_further():
    d = data()
    d["questions"][0]["displayed_payouts"]["bullseye"] = 1500
    d["questions"][1]["displayed_payouts"]["bullseye"] = 900
    d["questions"][1]["displayed_payouts"]["partial_only"] = 500
    out = propose_allocation(d)
    assert out["maximum_expected_net"] == -100
    assert out["allowed_expected_profit_sacrifice"] == 0
