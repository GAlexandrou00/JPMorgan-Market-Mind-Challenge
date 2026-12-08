"""Integrated M/N boundary tests using synthetic question data only.

Run with the configured forecasting analysis interpreter and source roots; the
legacy orchestrator virtualenv deliberately has no numerical dependencies.
"""

import copy
from pathlib import Path
import sys
from datetime import datetime, timedelta, timezone
import pytest

# Cross-repository scientific owner is imported, never copied into orchestrator.
sys.path.insert(
    0, str(Path(__file__).parents[2] / "research" / "src")
)
from marketmind.forecasting.proposal import calculate_proposal_question
from marketmind_orchestrator.proposal_pipeline.contracts import HandlerContext
from marketmind_orchestrator.proposal_pipeline.science import (
    _allocation_input,
    m_handler,
    n_handler,
)


def request():
    q = {
        "question_id": "Q01",
        "target_hash": "target",
        "data_hash": "data",
        "target": {
            "variable_id": "fixture",
            "information_cutoff": "2020-03-10T00:00:00Z",
        },
        "law": {
            "type": "discrete",
            "nodes": [
                {"value": "0", "weight": ".57"},
                {"value": "1", "weight": ".22"},
                {"value": "10", "weight": ".21"},
            ],
        },
        "answers": ["0", "1"],
        "decimal_places": 0,
        "minimum_stake": "2",
        "maximum_stake": "4",
        "payoff": {
            "reference_stake": "1000",
            "bullseye_tolerance": "0",
            "partial_tolerance": "1",
            "bullseye_payout_at_reference_stake": "3000",
            "partial_payout_at_reference_stake": "1500",
            "miss_payout_at_reference_stake": "0",
            "scaling_confirmed": True,
            "scaling_rule": "proportional",
            "scaling_confirmation_source": "fixture:rule",
            "payout_semantics": "gross",
            "semantics_confirmation_source": "fixture:ledger",
        },
        "confidence": {
            "prompt": "How confident are you that your forecast lands within ±1?",
            "event": "PARTIAL_OR_BETTER",
            "denominator": "UNCONDITIONAL",
            "void_probability": "0",
            "prompt_evidence_ref": "fixture:prompt",
            "event_evidence_ref": "fixture:checked",
        },
    }
    other = copy.deepcopy(q)
    other["question_id"] = "Q02"
    return {
        "question_ids": ["Q02", "Q01"],
        "questions": [q, other],
        "cutoff": "2020-03-10T00:00:00Z",
        "mechanics": {
            "bankroll": "4",
            "stake_quantum": "1",
            "status": "conditional",
            "evidence": "SYNTHETIC",
            "scaling": "proportional",
            "payout_semantics": "gross",
            "cash_retained": True,
            "full_deployment": False,
        },
        "policy": {"include_frontier": False, "include_sensitivities": False},
    }


def context(req, step, tmp_path, parents=None):
    return HandlerContext(
        req,
        "ROUND",
        step,
        {k: {"output": v} for k, v in (parents or {}).items()},
        tmp_path,
        "2020-03-10T00:00:00Z",
    )


def rows(req):
    by = {q["question_id"]: calculate_proposal_question(q) for q in req["questions"]}
    return [by[q] for q in req["question_ids"]]


def test_compiler_maps_ids_instead_of_zipping_different_orders(tmp_path):
    req = request()
    r = rows(req)
    r[0]["probabilities"] = {
        "bullseye": ".1",
        "partial_only": ".2",
        "miss": ".7",
        "void": "0",
    }
    data = _allocation_input(context(req, "N02", tmp_path), r)
    mapped = {q["question_id"]: q for q in data["questions"]}
    assert mapped["Q02"]["probabilities"]["bullseye"] == ".1"
    assert mapped["Q01"]["probabilities"]["bullseye"] != ".1"


def test_restricted_set_cannot_omit_required_or_committed_question(tmp_path):
    req = request()
    r = rows(req)
    r[0] = {"question_id": "Q02", "status": "INCOMPLETE", "answer": None}
    req["questions"][1]["optional"] = False
    with pytest.raises(ValueError, match="required"):
        _allocation_input(context(req, "N02", tmp_path), r)
    req["questions"][1]["optional"] = True
    req["questions"][1]["fixed_stake"] = "2"
    with pytest.raises(ValueError, match="committed"):
        _allocation_input(context(req, "N02", tmp_path), r)
    req["questions"][1]["fixed_stake"] = None
    data = _allocation_input(context(req, "N02", tmp_path), r)
    assert (
        data["missing_questions"] == ["Q02"]
        and data["opportunity_scope"] == "RESTRICTED_USABLE_QUESTIONS"
    )


def test_unknown_coin_ev_remains_missing_opportunity(tmp_path):
    req = request()
    r = rows(req)
    r[0]["expected_gross"] = None
    r[0]["expected_net"] = None
    data = _allocation_input(context(req, "N02", tmp_path), r)
    assert data["missing_questions"] == ["Q02"]


def test_m04_n03_n06_share_exact_stake_free_vector_and_reject_tampering(tmp_path):
    req = request()
    r = rows(req)
    parent = {
        "ROUND:M03": {"marginal_law_hashes": [x["law_hash"] for x in r]},
        **{f"{x['question_id']}:L06": x for x in r},
    }
    m4 = m_handler(context(req, "M04", tmp_path, parent)).output
    parent = {
        "ROUND:N02": {},
        "ROUND:M06": {"joint_package": {"central": m4}},
        **{f"{x['question_id']}:P04": x for x in r},
    }
    n3 = n_handler(context(req, "N03", tmp_path, parent)).output
    assert n3["question_vector"]["vector_hash"]
    assert all(x["stake"] is None for x in r)
    n4 = n_handler(context(req, "N04", tmp_path, {"ROUND:N03": n3})).output
    n5 = n_handler(context(req, "N05", tmp_path, {"ROUND:N04": n4})).output
    n6 = n_handler(context(req, "N06", tmp_path, {"ROUND:N05": n5})).output
    assert n6["question_vector_hash"] == n3["question_vector"]["vector_hash"]
    bad = copy.deepcopy(n5)
    bad["allocation"]["stakes"] = {"Q01": "0", "Q02": "0"}
    with pytest.raises(ValueError, match="mean"):
        n_handler(context(req, "N06", tmp_path, {"ROUND:N05": bad}))
    bad = copy.deepcopy(n5)
    bad["allocation_input"]["questions"][0]["law_hash"] = "old"
    with pytest.raises(ValueError, match="Mixed-version"):
        n_handler(context(req, "N06", tmp_path, {"ROUND:N05": bad}))


def test_m04_does_not_silently_substitute_independence(tmp_path):
    req = request()
    req["policy"]["dependence_mode"] = "fitted_copula"
    r = rows(req)
    parent = {
        "ROUND:M03": {"marginal_law_hashes": [x["law_hash"] for x in r]},
        **{f"{x['question_id']}:L06": x for x in r},
    }
    with pytest.raises(ValueError, match="unavailable"):
        m_handler(context(req, "M04", tmp_path, parent))


def test_m02_actual_fit_receipt_when_eligible_corpus_supplied(tmp_path):
    req = request()
    start = datetime(2020, 1, 1, tzinfo=timezone.utc)
    req["dependence"] = {
        "series": {
            q: [
                {
                    "row_id": f"{q}-{i}",
                    "origin": (start + timedelta(days=i)).isoformat(),
                    "available_at": (start + timedelta(days=i, hours=12)).isoformat(),
                    "value": str((i * i + shift * i) % 17),
                    "window_id": "DAILY",
                    "block_id": str(i // 10),
                    "source_hash": "frozen",
                    "vintage_status": "CURRENT_VINTAGE_PROXY",
                    "target_hash": q,
                }
                for i in range(30)
            ]
            for q, shift in [("Q01", 1), ("Q02", 2)]
        }
    }
    result = m_handler(context(req, "M02", tmp_path))
    assert (
        result.output["fit"]["row_ids"] and result.output["fit"]["shrinkage"] == "1.0"
    )
    assert result.output["use"] == "RETAINED_FITTED_DIAGNOSTIC_CHALLENGER"
    assert result.evidence_class == "CURRENT_VINTAGE_PROXY"


def sampled_round_inputs(tmp_path):
    req = request()
    req["policy"]["dependence_mode"] = "physical_copula"
    req["dependence"] = {
        "mode": "FACTOR_STRESS",
        "loadings": {"Q01": ".5", "Q02": ".5"},
        "evidence_basis": "Synthetic declared direction and loading sensitivity",
        "max_validation_draws": 65536,
    }
    r = rows(req)
    qmap = {q["question_id"]: q for q in req["questions"]}
    m2 = m_handler(context(req, "M02", tmp_path)).output
    frozen = {
        f"{row['question_id']}:K06": {
            "law": qmap[row["question_id"]]["law"],
            "law_hash": row["law_hash"],
        }
        for row in r
    }
    m3 = m_handler(context(req, "M03", tmp_path, {"ROUND:M02": m2, **frozen})).output
    m4 = m_handler(
        context(
            req,
            "M04",
            tmp_path,
            {"ROUND:M03": m3, **{f"{row['question_id']}:L06": row for row in r}},
        )
    ).output
    return req, r, m3, m4


def test_sampled_physical_joint_crosses_m04_n03_real_child_n06_with_unresolved_precision(
    tmp_path,
):
    req, r, m3, m4 = sampled_round_inputs(tmp_path)
    assert (
        m4["mode"] == "physical_copula"
        and m4["sampling_receipt"]["mean_authority"] == "CANONICAL_FROZEN_MARGINALS"
    )
    n3 = n_handler(
        context(
            req,
            "N03",
            tmp_path,
            {
                "ROUND:M06": {"joint_package": {"central": m4}},
                **{f"{row['question_id']}:P04": row for row in r},
            },
        )
    ).output
    assert (
        n3["allocation_input"]["sampled_joint_recipe"]["marginals"][0][
            "probability_denominator"
        ]
        == "GIVEN_VALID_RESOLUTION"
    )
    n4 = n_handler(context(req, "N04", tmp_path, {"ROUND:N03": n3}))
    assert n4.calculation_status == "NUMERICAL_PRECISION_UNRESOLVED"
    assert n4.output["allocation"]["independent_numerical_validation"][
        "selection_validation_streams_independent"
    ]
    n5 = n_handler(context(req, "N05", tmp_path, {"ROUND:N04": n4.output}))
    n6 = n_handler(context(req, "N06", tmp_path, {"ROUND:N05": n5.output}))
    assert n6.calculation_status == "NUMERICAL_PRECISION_UNRESOLVED"
    assert n6.output["question_vector_hash"] == n3["question_vector"]["vector_hash"]
    condition = n6.output["allocation"]["expectation_condition"]
    assert condition["kind"] == "GIVEN_VALID_RESOLUTION_FOR_DECLARED_SUBSET" and set(
        condition["question_ids"]
    ) == {"Q01", "Q02"}


def test_payoff_edit_changes_scoring_without_changing_physical_copula_seed(tmp_path):
    req, r, m3, m4 = sampled_round_inputs(tmp_path)
    for q in req["questions"]:
        q["payoff"]["bullseye_tolerance"] = "1"
    changed = rows(req)
    fresh = m_handler(
        context(
            req,
            "M04",
            tmp_path,
            {"ROUND:M03": m3, **{f"{row['question_id']}:L06": row for row in changed}},
        )
    ).output
    assert fresh["joint_recipe"]["seed"] == m4["joint_recipe"]["seed"]
    assert fresh["joint_recipe"]["input_hash"] == m4["joint_recipe"]["input_hash"]
    assert (
        fresh["joint_recipe"]["marginals"][0]["analysis_hash"]
        != m4["joint_recipe"]["marginals"][0]["analysis_hash"]
    )


def test_f06_actual_n05_rescores_unfunded_alternative_in_same_feasible_set(tmp_path):
    from marketmind_orchestrator.proposal_pipeline.fixtures import fixture
    from marketmind_orchestrator.proposal_pipeline.contracts import semantic_target_hash

    req = fixture(ten=False)["request"]
    q1 = req["questions"][0]
    q1.pop("model")
    q1["law"] = {"type": "discrete", "nodes": [{"value": "0", "weight": "1"}]}
    q1.update(answers=["0"], minimum_stake="2", maximum_stake="4")
    q2 = copy.deepcopy(q1)
    q2["question_id"] = "Q02"
    q2["target"]["question_id"] = "Q02"
    q2["void_parameter_basis"]["scope_model_hash"] = semantic_target_hash(q2["target"])
    q2["law"] = {"type": "discrete", "nodes": [{"value": "10", "weight": "1"}]}
    q2["payoff"]["bullseye_payout_at_reference_stake"] = "10000"
    q2["alternatives"] = [
        {
            "scenario_id": "unfunded-positive-edge",
            "evidence_basis": "Synthetic retained structural law, no frequency assigned",
            "law": {"type": "discrete", "nodes": [{"value": "0", "weight": "1"}]},
        }
    ]
    req["questions"].append(q2)
    req["question_ids"].append("Q02")
    req["mechanics"]["bankroll"] = "4"
    req["policy"] = {"include_frontier": False, "include_sensitivities": False}
    r = [
        calculate_proposal_question(
            q
            | {
                "target_hash": semantic_target_hash(q["target"]),
                "data_hash": "fixture-data",
            }
        )
        for q in req["questions"]
    ]
    parent = {
        "ROUND:M03": {"marginal_law_hashes": [x["law_hash"] for x in r]},
        **{f"{x['question_id']}:L06": x for x in r},
    }
    m4 = m_handler(context(req, "M04", tmp_path, parent)).output
    parent = {
        "ROUND:N02": {},
        "ROUND:M06": {"joint_package": {"central": m4}},
        **{f"{x['question_id']}:P04": x for x in r},
    }
    n3 = n_handler(context(req, "N03", tmp_path, parent)).output
    n4 = n_handler(context(req, "N04", tmp_path, {"ROUND:N03": n3})).output
    n5 = n_handler(context(req, "N05", tmp_path, {"ROUND:N04": n4})).output
    from decimal import Decimal

    assert Decimal(n5["allocation"]["stakes"]["Q02"]) == 0
    alt = n5["allocation"]["model_alternatives"]["alternatives"][0]
    assert Decimal(alt["comparator"]["stakes"]["Q02"]) == 4
    assert (
        Decimal(alt["regret_lower"]) == Decimal(alt["regret_upper"]) == Decimal("21.2")
    )
    assert alt["scope"] == "ONE_QUESTION_AT_A_TIME"
