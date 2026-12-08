"""Independent exact small-grid oracles for the v3 proposed policy."""

from decimal import Decimal as D
from fractions import Fraction as F
from itertools import product
from dataclasses import replace
import numpy as np
import pytest
from marketmind.return_first import (
    Opportunity,
    AllocationConstraints,
    SoftPolicy,
    solve_mean,
    solve_soft,
    joint_scenarios,
    shadow_metrics,
    fractional_cvar,
    alternative_diagnostics,
    propose_allocation,
    shadow_frontier,
)


def opp(q, p, g, lo=0, hi=4, **kwargs):
    return Opportunity(
        q,
        tuple(map(D, map(str, p))),
        tuple(map(D, map(str, g))),
        D(lo),
        D(hi),
        event_names=tuple(str(i) for i in range(len(p))),
        **kwargs,
    )


def exact_oracle(q, c, j, policy):
    """Fraction arithmetic and explicit legal vectors; no production scorer."""
    domains = []
    for x in q:
        if x.question_id in c.commitments:
            vals = [int(c.commitments[x.question_id] / c.quantum)]
        elif x.fixed_stake is not None:
            vals = [int(x.fixed_stake / c.quantum)]
        else:
            vals = list(
                range(int(x.minimum / c.quantum), int(x.maximum / c.quantum) + 1)
            ) + ([0] if x.optional else [])
        domains.append(sorted(set(vals)))
    probabilities = [F(str(v)) for v in j[0]]
    returns = [[F(str(v)) for v in row] for row in j[1]]
    rows = []
    for ticks in product(*domains):
        stakes = [F(str(c.quantum)) * x for x in ticks]
        spent = sum(stakes)
        b = F(str(c.bankroll))
        if spent > b or c.full_deployment and spent != b:
            continue
        profits = [
            sum(g * x for g, x in zip(row, stakes))
            + (b - spent if c.cash_retained else 0)
            - b
            for row in returns
        ]
        mean = sum(p * v for p, v in zip(probabilities, profits)) / b
        left = 1 - F(str(policy.alpha))
        weighted = F(0)
        for p, loss in sorted(
            zip(probabilities, [max(F(str(policy.tau)) - r / b, 0) for r in profits]),
            key=lambda x: -x[1],
        ):
            take = min(p, left)
            weighted += take * loss
            left -= take
            if not left:
                break
        rows.append((ticks, mean, weighted / (1 - F(str(policy.alpha)))))
    mmax = max(x[1] for x in rows)
    evaluated = [
        (
            x[0],
            x[1]
            - F(str(policy.lambda_)) * x[2]
            - F(str(policy.kappa)) * (mmax - x[1]) ** 2,
        )
        for x in rows
    ]
    return max(x[1] for x in evaluated), mmax


def test_fractional_atom_independent_hand_value_split_and_profitable():
    assert fractional_cvar([10, 4, 0], [0.02, 0.08, 0.90], ".95") == pytest.approx(6.4)
    assert fractional_cvar(
        [10, 4, 4, 0], [0.02, 0.03, 0.05, 0.90], ".95"
    ) == pytest.approx(6.4)
    assert fractional_cvar([-1, -2], [0.5, 0.5], ".95") == -1


@pytest.mark.parametrize("cash", [True, False])
@pytest.mark.parametrize("full", [True, False])
@pytest.mark.parametrize("lam", ["0", ".1", ".4"])
def test_sparse_milp_against_independent_fraction_enumeration(cash, full, lam):
    q = (
        opp("Q1", [0.5, 0.5], [3, 0], 2, 4),
        opp("Q2", [0.25, 0.75], [4, 0], 2, 4),
        opp("Q3", [1], [1.4], 1, 4),
    )
    c = AllocationConstraints(D(6), D(1), cash, full)
    p = SoftPolicy(lambda_=D(lam), alpha=D(".5"))
    joint = joint_scenarios(q, "independence_assumption")
    want, mmax = exact_oracle(q, c, joint, p)
    out = solve_soft(q, c, joint, p)
    assert float(out["maximum_mean"]["expected_net"] / c.bankroll) == pytest.approx(
        float(mmax)
    )
    assert (
        out["metrics"]["utility"]
        >= float(want) - out["solver"]["total_utility_error_bound"] - 1e-9
    )
    assert out["solver"]["tie_status"] == "RESOLVED_BOUNDED_LEXICOGRAPHIC"
    assert out["solver"]["matrix_nnz"] < 5000


def test_p0_can_sacrifice_more_than_legacy_one_percent():
    q = (opp("risky", [0.5, 0.5], [4, 0], 4, 4), opp("safe", [1], [1.98], 4, 4))
    c = AllocationConstraints(D(4), D(1), True)
    out = solve_soft(q, c, joint_scenarios(q, "independence_assumption"))
    assert out["stakes"] == {"risky": D(0), "safe": D(4)}
    assert out["metrics"]["normalized_mean"] == 0.98
    assert out["policy_adoption"] == "PROVISIONAL_SHADOW_NOT_LIVE"


def test_optional_gap_full_deployment_and_commitments():
    q = (opp("Q1", [1], [2], 2, 4),)
    c = AllocationConstraints(D(1), D(1), True)
    assert solve_mean(q, c)["stakes"] == {"Q1": 0}
    with pytest.raises(ValueError, match="Infeasible"):
        solve_mean(q, replace(c, full_deployment=True))
    c = AllocationConstraints(D(4), D(1), True, commitments={"Q1": D(2)})
    assert solve_soft(q, c, joint_scenarios(q, "independence_assumption"))[
        "stakes"
    ] == {"Q1": 2}
    with pytest.raises(ValueError, match="grid"):
        solve_mean(q, replace(c, quantum=D("1.5")))


def test_nonpositive_mean_retention_vs_forfeiture_and_zero_downside():
    q = (opp("Q1", [1], [0.5]),)
    for cash, stake in [(True, 0), (False, 4)]:
        c = AllocationConstraints(D(4), D(1), cash)
        out = solve_soft(q, c, joint_scenarios(q, "independence_assumption"))
        assert out["stakes"]["Q1"] == stake
        assert out["metrics"]["normalized_mean"] <= 0
    q = (opp("Q1", [1], [2], 4, 4, optional=False),)
    c = AllocationConstraints(D(4), D(1), True)
    out = solve_soft(q, c, joint_scenarios(q, "independence_assumption"))
    assert out["metrics"]["shortfall_cvar"] == 0
    assert out["metrics"]["raw_loss_cvar"] == -1


def test_identical_marginal_means_have_different_named_joint_risk():
    q = (opp("Q1", [0.5, 0.5], [3, 0]), opp("Q2", [0.5, 0.5], [3, 0]))
    c = AllocationConstraints(D(4), D(1), True)
    s = {"Q1": D(2), "Q2": D(2)}
    p = SoftPolicy(alpha=D(".5"))
    independent = joint_scenarios(q, "independence_assumption")
    aligned = joint_scenarios(q, "comonotonic_stress")
    opposed = (np.array([0.5, 0.5]), np.array([[3, 0], [0, 3]]))
    metrics = [
        shadow_metrics(q, c, j, s, p, D(2)) for j in (opposed, independent, aligned)
    ]
    assert [x["normalized_mean"] for x in metrics] == [0.5, 0.5, 0.5]
    assert [x["shortfall_cvar"] for x in metrics] == [0, 0.5, 1]


def test_alternative_includes_unfunded_opportunity_and_exact_regret():
    q = (opp("Q1", [1], [2]), opp("Q2", [1], [1]))
    alt = (q[0], replace(q[1], gross_per_coin=(D(4),)))
    c = AllocationConstraints(D(4), D(1), True)
    s = {"Q1": D(4), "Q2": D(0)}
    out = alternative_diagnostics(
        q,
        c,
        s,
        [
            {
                "scenario_id": "unfunded",
                "scope": "ONE_QUESTION_AT_A_TIME",
                "evidence_basis": "Synthetic changed law",
                "opportunities": alt,
            }
        ],
    )
    row = out["alternatives"][0]
    assert row["fixed_plan_mean"] == 4
    assert row["regret_lower"] == row["regret_upper"] == 8
    assert row["comparator"]["stakes"] == {"Q1": 0, "Q2": 4}
    with pytest.raises(ValueError, match="SAME"):
        alternative_diagnostics(q, c, s, [{"opportunities": alt[:1]}])


def test_tie_prefers_fewer_changes_then_lexicographic_stakes():
    q = (
        opp("Q1", [1], [2], current_stake=D(0)),
        opp("Q2", [1], [2], current_stake=D(4)),
    )
    c = AllocationConstraints(D(4), D(1), True)
    out = solve_soft(q, c, joint_scenarios(q, "independence_assumption"))
    assert out["stakes"] == {"Q1": 0, "Q2": 4}


def test_schema2_void_and_pure_mean_comparator_are_separate_from_live_policy():
    d = {
        "schema_version": 2,
        "bankroll": "4",
        "planning_coin_quantum": "1",
        "mechanics": {
            "status": "conditional",
            "evidence": "Synthetic planning",
            "scaling": "proportional",
            "payout_semantics": "gross",
            "cash_retained": True,
        },
        "allow_conditional_planning": True,
        "include_frontier": False,
        "include_sensitivities": False,
        "questions": [
            {
                "question_id": "Q1",
                "probabilities": {
                    "bullseye": ".5",
                    "partial_only": ".2",
                    "miss": ".2",
                    "void": ".1",
                },
                "displayed_payouts": {
                    "bullseye": "3000",
                    "partial_only": "1500",
                    "miss": "0",
                    "void": "1000",
                },
                "minimum_stake": "2",
                "maximum_stake": "4",
            }
        ],
    }
    out = propose_allocation(d)
    assert out["entry_status"] == "PROPOSED_NOT_ENTERED"
    assert not out["official_records_changed"]
    assert out["common_rank_payoff_stress"]["states"] == 4
    assert out["maximum_expected_net"] == D("3.6")
    d["mechanics"].pop("cash_retained")
    with pytest.raises(ValueError, match="cash"):
        propose_allocation(d)


def test_capped_solver_discloses_unresolved_tie_and_frontier_gaps():
    q = (opp("Q1", [0.5, 0.5], [3, 0]), opp("Q2", [1], [1.4]))
    c = AllocationConstraints(D(4), D(1), True)
    p = SoftPolicy(max_calls=1)
    j = joint_scenarios(q, "independence_assumption")
    out = solve_soft(q, c, j, p)
    assert out["status"] == "APPROXIMATE_WITH_BOUND"
    assert out["solver"]["tie_status"] == "UNRESOLVED"
    f = shadow_frontier(q, c, j, p, selected=out)
    assert f["unsolved_cells"] and f["coverage_utility_bound"] is None


def test_wrong_joint_marginal_rejected_even_same_mean():
    q = (opp("Q1", [0.5, 0.5], [3, 0]),)
    c = AllocationConstraints(D(4), D(1), True)
    with pytest.raises(ValueError, match="marginals"):
        solve_soft(q, c, (np.array([1.0]), np.array([[1.5]])))


def test_exact_mean_tie_preserves_current_vector_or_fewest_changes():
    q = (
        opp("Q1", [1], [2], current_stake=D(2)),
        opp("Q2", [1], [2], current_stake=D(2)),
    )
    c = AllocationConstraints(D(4), D(1), True, True)
    assert solve_mean(q, c)["stakes"] == {"Q1": 2, "Q2": 2}
    q = tuple(replace(x, current_stake=D(1)) for x in q)
    # One changed stake is better than changing both; lexicographic Q1 remains1.
    assert solve_mean(q, c)["stakes"] == {"Q1": 1, "Q2": 3}


def test_epsilon_constraints_find_unsupported_frontier_point_and_adapt():
    q = (
        opp("middle", [0.5, 0.5], [2.6, 0.2], 4, 4),
        opp("risky", [0.5, 0.5], [4, 0], 4, 4),
    )
    c = AllocationConstraints(D(4), D(1), True)
    j = joint_scenarios(q, "independence_assumption")
    p = SoftPolicy(alpha=D(".5"), max_calls=250, time_limit=20)
    ceiling = solve_soft(q, c, j, p, objective="mean", risk_ceiling=D(".8"))
    floor = solve_soft(q, c, j, p, objective="risk", mean_floor=D("1.6"))
    assert ceiling["stakes"] == floor["stakes"] == {"middle": 4, "risky": 0}
    f = shadow_frontier(q, c, j, p)
    assert any(
        point["result"]["stakes"] == ceiling["stakes"] for point in f["nondominated"]
    )
    assert f["adaptive_bisections"]
    assert (
        f["coverage_utility_bound"] is not None
        and f["coverage_bound_includes_solver_error"]
    )


def test_aspirational_frontier_covers_its_actual_shortfall_range():
    q = (opp("Q1", [0.5, 0.5], [2, 0], 4, 4),)
    c = AllocationConstraints(D(4), D(1), True)
    j = joint_scenarios(q, "independence_assumption")
    f = shadow_frontier(q, c, j, SoftPolicy(tau=D(".25"), max_calls=200, time_limit=20))
    assert f["risk_grid_max"] == "1.25"
    assert any(
        p.get("limit") == D("1.25") for p in f["points"] if p["kind"] == "risk_ceiling"
    )


def test_expired_global_budget_keeps_all_fixed_rescores_and_certified_regret_bounds():
    import time
    from marketmind.return_first import policy_sensitivities

    q = (opp("Q1", [1], [2]), opp("Q2", [1], [1]))
    alt = (q[0], replace(q[1], gross_per_coin=(D(4),)))
    c = AllocationConstraints(D(4), D(1), True)
    s = {"Q1": "4", "Q2": "0"}
    out = alternative_diagnostics(
        q,
        c,
        s,
        [
            {
                "scenario_id": "unfunded",
                "scope": "ONE_QUESTION_AT_A_TIME",
                "evidence_basis": "Synthetic",
                "opportunities": alt,
            }
        ],
        deadline=time.monotonic() - 1,
    )
    row = out["alternatives"][0]
    assert row["fixed_plan_mean"] == 4 and row["status"] == "NOT_OPTIMIZED_WITH_BOUND"
    assert row["regret_lower"] == 0 and row["regret_upper"] >= 8
    assert row["comparator"]["opportunity_scope"] == "ALL_CONFIGURED_QUESTIONS"
    sensitivity = policy_sensitivities(
        q,
        c,
        joint_scenarios(q, "independence_assumption"),
        deadline=time.monotonic() - 1,
    )
    assert len(sensitivity["one_factor"]) == 10
    assert all(
        r["status"] == "NOT_OPTIMIZED" for r in sensitivity["one_factor"].values()
    )


def test_local_refinement_keeps_the_global_chord_certificate_honest():
    q = (opp("risky", [0.5, 0.5], [4, 0], 4, 4), opp("safe", [1], [1.98], 4, 4))
    c = AllocationConstraints(D(4), D(1), True)
    p = SoftPolicy()
    out = solve_soft(q, c, joint_scenarios(q, "independence_assumption"), p)
    receipt = out["solver"]
    assert receipt["local_refinement"].startswith("REFINED")
    assert receipt["local_knot_spacing"] <= 0.001000001
    assert receipt["global_max_knot_spacing"] > 0.004
    assert receipt["pwl_utility_error_bound"] == pytest.approx(
        float(p.kappa) * receipt["global_max_knot_spacing"] ** 2 / 4
    )


def test_equal_payoff_atoms_merge_exactly_without_changing_tail_metrics():
    q = (
        opp("Q1", [0.25, 0.25, 0.5], [3, 3, 0]),
        opp("Q2", [0.25, 0.25, 0.5], [3, 3, 0]),
    )
    merged = joint_scenarios(q, "independence_assumption")
    assert len(merged[0]) == 4 and sorted(merged[0]) == [0.25] * 4
    # Independent raw nine-event oracle retains distinct equal-valued tiers.
    raw = [
        (a * b, [x, y])
        for a, x in zip((0.25, 0.25, 0.5), (3, 3, 0))
        for b, y in zip((0.25, 0.25, 0.5), (3, 3, 0))
    ]
    raw_joint = (np.array([p for p, _ in raw]), np.array([r for _, r in raw]))
    c = AllocationConstraints(D(4), D(1), True)
    stakes = {"Q1": D(2), "Q2": D(2)}
    a = shadow_metrics(q, c, merged, stakes, SoftPolicy(), D(2))
    b = shadow_metrics(q, c, raw_joint, stakes, SoftPolicy(), D(2))
    for key in ("normalized_mean", "shortfall_cvar", "probability_net_loss"):
        assert a[key] == b[key]
    bad = (opp("bad", [-0.1, 1.1], [3, 0]),)
    with pytest.raises(ValueError, match="marginal"):
        joint_scenarios(bad, "independence_assumption")


def test_loss_probability_uses_exact_coin_boundary_despite_float_near_tie():
    q = (opp("Q1", [1], [".99999999999999999999"], 4, 4, optional=False),)
    c = AllocationConstraints(D(4), D(1), True)
    mean = solve_mean(q, c)["expected_net"]
    out = shadow_metrics(
        q,
        c,
        joint_scenarios(q, "independence_assumption"),
        {"Q1": D(4)},
        SoftPolicy(),
        mean,
    )
    assert out["expected_net"] < 0 and out["probability_net_loss"] == 1
    assert out["loss_indicator_arithmetic"] == "DECIMAL_COIN_VALUES"


def test_frontier_subsolve_bounds_name_the_actual_optimized_objective():
    q = (opp("Q1", [0.5, 0.5], [3, 0]), opp("Q2", [1], [1.4]))
    c = AllocationConstraints(D(4), D(1), True)
    j = joint_scenarios(q, "independence_assumption")
    for objective in ("mean", "risk"):
        result = solve_soft(q, c, j, objective=objective)
        assert result["solver"]["optimized_objective"] == objective
        assert result["solver"]["total_utility_error_bound"] is None
        assert result["solver"]["certified_utility_upper_bound"] is None
    result = solve_soft(q, c, j)
    assert (
        result["solver"]["certified_utility_upper_bound"]
        >= result["metrics"]["utility"] - 1e-7
    )
    assert result["solver"]["total_utility_error_bound"] is not None


def test_common_rank_preserves_tiny_tail_and_repairs_only_serialization_residual():
    q = opp(
        "Q1",
        [
            ".2609970674486803519061583578",
            ".4897360703812316715542521996",
            ".2492668621700879765395894428",
        ],
        ["4.7", "1.85", "0"],
    )
    p, r = joint_scenarios((q,), "comonotonic_stress")
    assert p.sum() == pytest.approx(1)
    assert len(p) == 3
    tail = opp("tail", [".5", ".5", "1e-40"], ["0", "1", "2"])
    p, r = joint_scenarios((tail,), "comonotonic_stress")
    assert p[r[:, 0] == 2].sum() == pytest.approx(1e-40, rel=1e-12, abs=0)
