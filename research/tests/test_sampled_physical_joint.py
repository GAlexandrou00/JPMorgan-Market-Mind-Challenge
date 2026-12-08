"""D5/D8 sampled physical coupling through the canonical allocation port."""

from copy import deepcopy
from decimal import Decimal as D
import numpy as np
import pytest
from marketmind.forecasting.law_store import content_hash
from marketmind.forecasting.proposal import calculate_proposal_question
from marketmind.forecasting.joint import (
    sampled_physical_joint,
    physical_payoff_draws,
    compile_payoff_partition,
    validate_selected_physical_portfolio,
)
from marketmind.return_first import (
    compile_shadow_input,
    propose_allocation,
    solve_soft,
    SoftPolicy,
    joint_scenarios,
    shadow_metrics,
    _validate_joint,
)


def example(*, rho=0.25, void="0", full=True):
    law = {
        "type": "discrete",
        "nodes": [{"value": "0", "weight": ".5"}, {"value": "10", "weight": ".5"}],
    }
    payoff = {
        "reference_stake": "1000",
        "bullseye_tolerance": "0",
        "partial_tolerance": "1",
        "bullseye_payout_at_reference_stake": "3000",
        "partial_payout_at_reference_stake": "1500",
        "miss_payout_at_reference_stake": "0",
        "scaling_confirmed": True,
        "scaling_rule": "proportional",
        "scaling_confirmation_source": "SYNTHETIC",
        "payout_semantics": "gross",
        "semantics_confirmation_source": "SYNTHETIC",
    }
    questions = []
    marginals = []
    for qid in ("Q01", "Q02"):
        row = calculate_proposal_question(
            {
                "question_id": qid,
                "target_hash": "target",
                "data_hash": "data",
                "law": law,
                "answers": ["0"],
                "decimal_places": 0,
                "payoff": payoff,
                "void_probability": void,
                "void_gross_return": "1",
                "void_parameter_basis": {
                    "parameter_id": "void_probability",
                    "scope_model_hash": "target",
                    "value_or_distribution_ref": void,
                    "units": "probability",
                    "role": "PUBLICATION_STATUS_PROBABILITY",
                    "basis": "JUDGMENT",
                    "rationale": "Synthetic declared status law",
                    "integration_location": "PUBLICATION_BRANCH",
                },
            }
        )
        questions.append(
            {
                "question_id": qid,
                "probabilities": row["probabilities"],
                "displayed_payouts": {
                    "bullseye": "3000",
                    "partial_only": "1500",
                    "miss": "0",
                    "void": "1000",
                },
                "minimum_stake": "2",
                "maximum_stake": "4",
                "law_hash": row["law_hash"],
                "answer_ref": row["analysis_hash"],
                "probability_denominator": row["probability_denominator"],
            }
        )
        marginals.append(
            {
                "question_id": qid,
                "outcome_law": law,
                "outcome_law_hash": content_hash(law),
                "law_package_hash": row["law_hash"],
                "publication_branch": row["publication_branch"],
                "probability_denominator": row["probability_denominator"],
                "answer": "0",
                "payoff": payoff,
                "analysis_hash": row["analysis_hash"],
                "void_probability": void,
                "void_gross_return": "1",
            }
        )
    recipe = {
        "schema_version": 1,
        "kind": "PHYSICAL_COPULA_V1",
        "question_ids": ["Q01", "Q02"],
        "correlation": [[1, rho], [rho, 1]],
        "marginals": marginals,
        "input_hash": content_hash("synthetic-physical-data"),
        "basis": "PREDECLARED_FACTOR_STRESS",
        "seed": 2026,
        "start_draws": 65536,
        "max_validation_draws": 65536,
        "selection_delta": 0.0001,
        "validation_delta": 0.0001,
        "copula_kind": "gaussian",
        "df": None,
    }
    data = {
        "schema_version": 2,
        "bankroll": "4",
        "planning_coin_quantum": "1",
        "mechanics": {
            "status": "conditional",
            "evidence": "SYNTHETIC",
            "scaling": "proportional",
            "payout_semantics": "gross",
            "cash_retained": True,
        },
        "allow_conditional_planning": True,
        "full_deployment": full,
        "questions": questions,
        "include_frontier": False,
        "include_sensitivities": False,
        "policy": {"dependence_mode": "physical_copula"},
        "sampled_joint_recipe": recipe,
    }
    return data


def test_sampled_joint_requires_registered_tolerance_and_keeps_canonical_means():
    data = example()
    q, c, p = compile_shadow_input(data)
    joint = sampled_physical_joint(data["sampled_joint_recipe"], q)
    _validate_joint(q, joint)
    assert joint[2]["mean_authority"] == "CANONICAL_FROZEN_MARGINALS"
    assert joint[2]["maximum_marginal_error"] <= joint[2]["marginal_tolerance"]
    with pytest.raises(ValueError, match="frozen marginals"):
        _validate_joint(q, joint[:2])
    bad = deepcopy(joint[2])
    bad["marginal_tolerance"] = 0.99
    with pytest.raises(ValueError, match="Uncertified"):
        _validate_joint(q, (joint[0], joint[1], bad))
    a = shadow_metrics(q, c, joint, {"Q01": "2", "Q02": "2"}, p, D(2))
    b = shadow_metrics(
        q,
        c,
        joint_scenarios(q, "independence_assumption"),
        {"Q01": "2", "Q02": "2"},
        p,
        D(2),
    )
    assert a["expected_net"] == b["expected_net"] == 2


def test_population_validation_is_independent_and_unresolved_at_registered_cap():
    out = propose_allocation(example())
    assert out["status"] == "NUMERICAL_PRECISION_UNRESOLVED"
    assert out["selected"]["status"] == "NUMERICAL_PRECISION_UNRESOLVED"
    receipt = out["independent_numerical_validation"]
    assert receipt["selection_validation_streams_independent"]
    assert receipt["checks"][0]["n"] == 65536 and receipt["utility_error_bound"] > 0.001
    assert not out["population_optimum_claimed"]
    assert (
        out["selected"]["solver"]["certificate_scope"]
        == "SAMPLED_CVAR_TABLE_WITH_CANONICAL_MARGINAL_MEANS"
    )


def test_sampling_is_reproducible_with_different_selection_and_validation_streams():
    data = example(void=".1")
    q, _, _ = compile_shadow_input(data)
    recipe = data["sampled_joint_recipe"]
    a = physical_payoff_draws(recipe, q, 65536, stream="selection")
    b = physical_payoff_draws(recipe, q, 65536, stream="selection")
    v = physical_payoff_draws(recipe, q, 65536, stream="validation")
    assert np.array_equal(a[0], b[0]) and not np.array_equal(a[0], v[0])
    assert abs(np.mean(a[0][:, 0] == 3) - 0.1) < 0.01
    assert not a[2]["payoff_rank_coupling"] and not a[2]["complete_laws_trimmed"]


def test_physical_common_quantile_is_not_payoff_rank_alignment():
    data = example(rho=1)
    data["sampled_joint_recipe"]["correlation"] = [[1, 1], [1, 1]]
    laws = [
        {
            "type": "discrete",
            "nodes": [
                {"value": "-2", "weight": ".5"},
                {"value": "0", "weight": ".25"},
                {"value": "2", "weight": ".25"},
            ],
        },
        {
            "type": "discrete",
            "nodes": [
                {"value": "-2", "weight": ".25"},
                {"value": "0", "weight": ".25"},
                {"value": "2", "weight": ".5"},
            ],
        },
    ]
    for raw, m, law in zip(
        data["questions"], data["sampled_joint_recipe"]["marginals"], laws
    ):
        m["outcome_law"] = law
        m["outcome_law_hash"] = content_hash(law)
        row = calculate_proposal_question(
            {
                "question_id": m["question_id"],
                "target_hash": "target",
                "data_hash": "data",
                "law": law,
                "answers": ["0"],
                "decimal_places": 0,
                "payoff": m["payoff"],
            }
        )
        m.update(
            analysis_hash=row["analysis_hash"],
            publication_branch=row["publication_branch"],
            probability_denominator=row["probability_denominator"],
            law_package_hash=row["law_hash"],
        )
        raw.update(
            probabilities=row["probabilities"],
            law_hash=m["law_package_hash"],
            answer_ref=m["analysis_hash"],
            probability_denominator=row["probability_denominator"],
        )
    q, _, _ = compile_shadow_input(data)
    events, _, receipt = physical_payoff_draws(data["sampled_joint_recipe"], q, 65536)
    # Both have .25bullseye, but their physical quantile bands are disjoint.
    assert np.mean((events[:, 0] == 0) & (events[:, 1] == 0)) < 0.001
    aligned = joint_scenarios(q, "comonotonic_stress")
    assert sum(
        aligned[0][(aligned[1][:, 0] == 3) & (aligned[1][:, 1] == 3)]
    ) == pytest.approx(0.25)


def test_stale_law_answer_or_probability_vector_cannot_use_a_tolerant_sample():
    data = example()
    data["sampled_joint_recipe"]["marginals"][0]["answer"] = "10"
    # Same .5probability here, but the bound calculation identity must still match.
    data["sampled_joint_recipe"]["marginals"][0]["analysis_hash"] = "other-analysis"
    with pytest.raises(ValueError, match="vector drift"):
        propose_allocation(data)
    data = example()
    data["questions"][0]["probabilities"] = {
        "bullseye": ".5001",
        "partial_only": "0",
        "miss": ".4999",
        "void": "0",
    }
    with pytest.raises(ValueError, match="reproduce canonical"):
        propose_allocation(data)


def test_t_copula_uses_its_matching_df_and_keeps_unseen_tail_in_complete_law():
    data = example()
    recipe = data["sampled_joint_recipe"]
    recipe.update(copula_kind="student_t", df=8, basis="PREDECLARED_T_COPULA_STRESS")
    q, _, _ = compile_shadow_input(data)
    _, _, receipt = physical_payoff_draws(recipe, q, 65536)
    assert receipt["sampling"]["df"] == 8
    law = {
        "type": "discrete",
        "nodes": [
            {"value": "0", "weight": ".999999999999999999999999999999"},
            {"value": "1000000", "weight": "1e-30"},
        ],
    }
    partition = compile_payoff_partition(law, "0", recipe["marginals"][0]["payoff"])
    assert partition["positive_atoms"] == 2 and partition["full_law_retained"]


def test_validation_doubles_through_full_d8_cap_without_reselecting_stakes():
    data = example()
    data["sampled_joint_recipe"]["max_validation_draws"] = 1048576
    out = propose_allocation(data)
    validation = out["independent_numerical_validation"]
    assert [r["n"] for r in validation["checks"]] == [
        65536,
        131072,
        262144,
        524288,
        1048576,
    ]
    assert (
        validation["selected_stakes_frozen"]
        and validation["status"] == "NUMERICAL_PRECISION_UNRESOLVED"
    )
    bounds = [r["precision"]["utility_error_bound"] for r in validation["checks"]]
    assert all(b < a for a, b in zip(bounds, bounds[1:]))


def test_zero_probability_payoff_states_do_not_widen_constant_refund_precision():
    out = propose_allocation(example(void="1"))
    assert out["independent_numerical_validation"]["status"] == "VERIFIED_NUMERICAL"
    assert out["independent_numerical_validation"]["utility_error_bound"] == 0
    assert out["selected"]["metrics"]["expected_net"] == 0


def test_unknown_publication_mass_stays_conditioned_in_sampling_and_reported_mean():
    from marketmind.forecasting.publication import (
        compile_publication_branch,
        predictive_package_hash,
    )

    data = example()
    branch = compile_publication_branch()
    for raw, m in zip(data["questions"], data["sampled_joint_recipe"]["marginals"]):
        m.update(
            publication_branch=branch,
            probability_denominator="GIVEN_VALID_RESOLUTION",
            void_probability="0",
            law_package_hash=predictive_package_hash(m["outcome_law"], branch),
        )
        raw.update(
            law_hash=m["law_package_hash"],
            probability_denominator="GIVEN_VALID_RESOLUTION",
        )
    out = propose_allocation(data)
    assert (
        out["expectation_condition"]["kind"]
        == "GIVEN_VALID_RESOLUTION_FOR_DECLARED_SUBSET"
    )
    bad = deepcopy(data)
    bad["sampled_joint_recipe"]["marginals"][0]["probability_denominator"] = (
        "UNCONDITIONAL"
    )
    with pytest.raises(ValueError, match="Unknown void"):
        propose_allocation(bad)
