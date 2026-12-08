"""Scientific failure fixtures through the actual H–K/P02 handler boundaries."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
import pytest

sys.path.insert(
    0, str(Path(__file__).parents[2] / "research" / "src")
)
from marketmind_orchestrator.proposal_pipeline.contracts import HandlerContext, digest
from marketmind_orchestrator.proposal_pipeline.science import (
    h_handler,
    j_handler,
    k_handler,
    p_handler,
    _calculation,
    reproduce_question,
)
from marketmind.forecasting.model_families import law_from_recipe, ReportedLaw

T = datetime(2020, 1, 1, tzinfo=timezone.utc)


def question(n=30):
    values = [str((i % 5) - 2) for i in range(n)]
    return {
        "question_id": "Q01",
        "source_ids": ["fixture"],
        "target": {
            "competition_id": "SYNTHETIC",
            "round_id": "fixture",
            "question_id": "Q01",
            "definition_version": "v1",
            "variable_id": "synthetic_change",
            "physical_unit": "u",
            "expression_AST": {
                "op": "identity",
                "args": [{"component": "response", "unit": "u"}],
            },
            "resolver_selector": {"publisher": "fixture", "series": "first_changes"},
            "information_cutoff": "2020-03-10T00:00:00Z",
            "physical_support": [None, None],
            "reporting_rule": {
                "kind": "ROUND",
                "quantum": ".1",
                "tie_rule": "HALF_UP",
                "status": "VERIFIED",
            },
        },
        "dataset": {
            "rows": [
                {
                    "row_id": str(i),
                    "value": v,
                    "observed_at": (T + timedelta(days=i)).isoformat(),
                    "available_at": (T + timedelta(days=i, hours=1)).isoformat(),
                    "availability_status": "KNOWN",
                    "vintage_evidence": "PUBLISHER_CLAIM",
                }
                for i, v in enumerate(values)
            ]
        },
        "model": {
            "engine": "E",
            "family": "F2",
            "frequency": "monthly",
            "inputs": {"responses": values, "reporting_quantum": ".1"},
            "metadata": {
                "exact_definition": True,
                "same_perimeter": True,
                "matched_horizon": True,
            },
            "evidence_class": "REALTIME_EVALUATED",
        },
        "answers": ["-1", "0", "1"],
        "decimal_places": 1,
        "maximum_stake": "2500",
        "payoff": {
            "reference_stake": "1000",
            "bullseye_tolerance": ".1",
            "partial_tolerance": ".5",
            "bullseye_payout_at_reference_stake": "3000",
            "partial_payout_at_reference_stake": "1500",
            "miss_payout_at_reference_stake": "0",
            "scaling_confirmed": True,
            "scaling_rule": "proportional",
            "scaling_confirmation_source": "fixture",
            "payout_semantics": "gross",
            "semantics_confirmation_source": "fixture",
        },
        "confidence": {
            "prompt": "How confident are you that the forecast is within ±0.5?",
            "event": "PARTIAL_OR_BETTER",
            "denominator": "UNCONDITIONAL",
            "void_probability": "0",
            "prompt_evidence_ref": "fixture:prompt",
            "event_evidence_ref": "fixture:extraction",
        },
    }


def context(q, step, tmp_path, parents=None, host=None):
    req = {
        "question_ids": ["Q01"],
        "questions": [q],
        "cutoff": q["target"]["information_cutoff"],
    }
    return HandlerContext(
        req,
        "Q01",
        step,
        {k: {"output": v} for k, v in (parents or {}).items()},
        tmp_path,
        "2020-03-10T01:00:00Z",
        host,
    )


def test_actual_science_row_binding_excludes_late_data_before_fit_and_reproduction(
    tmp_path,
):
    q = question()
    q["dataset"]["rows"][-1]["available_at"] = "2020-04-01T00:00:00Z"
    fitted = h_handler(context(q, "H02", tmp_path)).output
    assert fitted["diagnostics"]["usable_n"] == 29
    law = law_from_recipe(fitted["law"])
    assert isinstance(law, ReportedLaw)
    row = _calculation(context(q, "L06", tmp_path))
    reproduced = reproduce_question(
        {
            "question": q,
            "expected_law_hash": digest(fitted["law"]),
            "expected_calculation_hash": row["calculation_hash"],
        }
    )
    assert reproduced["reproduced_from_original_recipe"]
    changed = deepcopy(q)
    changed["model"]["inputs"]["responses"][-1] = "99999"
    changed["dataset"]["rows"][-1]["value"] = "99999"
    later = h_handler(context(changed, "H02", tmp_path)).output
    assert fitted["scientific_computation_key"] == later["scientific_computation_key"]
    assert later["computed_at"] == fitted["computed_at"]
    assert later["reuse"] == "REVALIDATED_NUMERICAL_REUSE"


def test_actual_model_array_cannot_bypass_g02_with_unbound_value(tmp_path):
    q = question()
    q["model"]["inputs"]["responses"][-1] = "99999"
    with pytest.raises(ValueError, match="values do not match"):
        h_handler(context(q, "H02", tmp_path))


def test_f03_publisher_claim_cannot_be_promoted_by_requested_evidence_class(tmp_path):
    q = question()
    fitted = h_handler(context(q, "H02", tmp_path)).output
    assert fitted["evidence_class"] == "CURRENT_VINTAGE_PROXY"
    assert fitted["diagnostics"]["usable_n"] == 30


def test_f04_parameter_and_duplicate_uncertainty_rejected_at_j01(tmp_path):
    q = question()
    q["uncertainty_channels"] = ["macro", "macro"]
    with pytest.raises(ValueError, match="Duplicate uncertainty"):
        j_handler(context(q, "J01", tmp_path))
    q = question()
    q["model"]["metadata"]["parameter_basis"] = {
        "baseline": {
            "parameter_id": "baseline",
            "scope_model_hash": "m",
            "value_or_distribution_ref": "0",
            "units": "u",
            "role": "center",
            "basis": "ESTIMATED",
            "rationale": "claimed fit without rows",
        }
    }
    with pytest.raises(ValueError, match="eligible rows"):
        h_handler(context(q, "H02", tmp_path))


def test_f05_current_one_se_receipt_drives_actual_current_law_and_k_diagnostics(
    tmp_path,
):
    q = question(60)
    q["model"]["primary_loss"] = "LOG_MASS"
    q["evaluation_cases"] = [
        {
            "case_id": str(i),
            "origin": (T + timedelta(days=i)).isoformat(),
            "target_available_at": (T + timedelta(days=i, hours=1)).isoformat(),
            "actual": v,
            "vintage_evidence": "PUBLISHER_CLAIM",
        }
        for i, v in enumerate(q["model"]["inputs"]["responses"])
    ]
    q["evaluation_recipes"] = [
        {
            "model_id": "baseline",
            "engine": "E",
            "settings": {"bandwidth_factor": 0.25},
            "baseline": True,
        },
        {
            "model_id": "narrow",
            "engine": "E",
            "settings": {"bandwidth_factor": 0.1},
            "baseline": False,
        },
    ]
    fit = h_handler(context(q, "H02", tmp_path)).output
    assert fit["selection_receipt"]["selected_recipe"] == "narrow"
    assert fit["parameters"]["bandwidth_factor"] == "0.1"
    assert (
        fit["selection_receipt"]["metric_summaries"]["chosen_setting"][
            "bandwidth_factor"
        ]
        == "0.1"
    )
    k4 = k_handler(context(q, "K04", tmp_path)).output
    k5 = k_handler(context(q, "K05", tmp_path)).output
    assert k4["calibration"]["rows"]
    assert k5["paired_baseline"]["same_row_ids"]
    assert float(k5["paired_baseline"]["mean_selected_minus_baseline"]) < 0


def test_reported_law_changes_band_mass_at_actual_scoring_boundary(tmp_path):
    from scipy.stats import t

    q = question()
    q["model"]["inputs"]["responses"] = ["-1", "0", "1"]
    q["dataset"]["rows"] = q["dataset"]["rows"][:3]
    for row, value in zip(q["dataset"]["rows"], q["model"]["inputs"]["responses"]):
        row["value"] = value
    q["target"]["reporting_rule"]["quantum"] = "1"
    q["model"]["inputs"]["reporting_quantum"] = "1"
    q["answers"] = ["0"]
    q["payoff"]["bullseye_tolerance"] = ".01"
    q["payoff"]["partial_tolerance"] = ".1"
    fit = h_handler(context(q, "H02", tmp_path)).output
    row = _calculation(context(q, "L06", tmp_path))
    law = law_from_recipe(fit["law"])
    assert float(row["probabilities"]["bullseye"]) == pytest.approx(
        law.latent.probability_between("-.5", ".5")
    )
    assert float(row["probabilities"]["bullseye"]) > 0


def test_complete_scenario_tree_integrated_once_through_j02_with_all_parameter_basis(
    tmp_path,
):
    from marketmind.forecasting.model_families import (
        scenario_parameter_values,
        compile_scenario_tree,
    )

    q = question()
    q["scenario_tree"] = {
        "children": [
            {
                "probability": ".3",
                "law": {"kind": "finite_v1", "values": ["0"], "weights": ["1"]},
            },
            {
                "probability": ".7",
                "law": {"kind": "finite_v1", "values": ["2"], "weights": ["1"]},
            },
        ]
    }
    q["scenario_outcome_space"] = "REPORTED"
    q["scenario_parameter_basis"] = [
        {
            "parameter_id": key,
            "scope_model_hash": "fixture-scenario",
            "value_or_distribution_ref": value,
            "units": "model_units",
            "role": "scenario_parameter",
            "basis": "JUDGMENT",
            "rationale": "Explicit synthetic branch assumption",
        }
        for key, value in scenario_parameter_values(q["scenario_tree"]).items()
    ]
    out = j_handler(context(q, "J02", tmp_path)).output
    law = law_from_recipe(out["law"])
    assert str(law.probability_between("0", "0")) == "0.3"
    assert str(law.probability_between("2", "2")) == "0.7"
    assert len(out["leaf_probabilities"]) == 2
    assert out["mixture_status"] == "LOCALLY_NORMALIZED_COMPLETE_BRANCHES_ONCE"
    bad = deepcopy(q)
    bad["scenario_parameter_basis"] = bad["scenario_parameter_basis"][:-1]
    with pytest.raises(ValueError, match="Unregistered"):
        h_handler(context(bad, "H02", tmp_path))


def test_typed_payoff_and_round_flags_gate_actual_b_handlers(tmp_path):
    from marketmind_orchestrator.proposal_pipeline.handlers import mechanics
    from marketmind_orchestrator.proposal_pipeline.fixtures import fixture

    request = fixture(ten=False)["request"]

    def ctx(step):
        return HandlerContext(
            request,
            "ROUND" if step in {"B04", "B05"} else "Q01",
            step,
            {},
            tmp_path,
            "2026-11-01T10:00:00Z",
        )

    assert mechanics(ctx("B01")).outcome == "CONDITIONAL"
    request["questions"][0]["payoff"]["unknown_relative_band"] = "10%"
    assert mechanics(ctx("B01")).outcome == "INCOMPLETE"
    request["questions"][0]["payoff"].pop("unknown_relative_band")
    request["mechanics"]["cash_retained"] = "false"
    assert mechanics(ctx("B05")).outcome == "INCOMPLETE"
    request["mechanics"]["cash_retained"] = True
    request["questions"][0]["minimum_stake"] = True
    assert mechanics(ctx("B04")).outcome == "INCOMPLETE"


def test_typed_resolver_and_dimensional_ast_gate_actual_c06(tmp_path):
    from marketmind_orchestrator.proposal_pipeline.handlers import semantics
    from marketmind_orchestrator.proposal_pipeline.fixtures import fixture

    request = fixture(ten=False)["request"]

    def ctx():
        return HandlerContext(
            request, "Q01", "C06", {}, tmp_path, "2026-11-01T10:00:00Z"
        )

    assert semantics(ctx()).outcome == "ACCEPTED"
    request["questions"][0]["target"]["resolver_selector"] = {
        "publisher": "known-publisher",
        "table": "x",
        "unscoped_command": "exec",
    }
    assert semantics(ctx()).outcome == "INCOMPLETE"
    request = fixture(ten=False)["request"]
    target = request["questions"][0]["target"]
    target["expression_AST"] = {
        "op": "identity",
        "args": [{"component": "value", "unit": "percent"}],
    }
    target["physical_unit"] = "bps"
    target["scale"] = "1"
    assert semantics(ctx()).outcome == "INCOMPLETE"


def test_frozen_source_recipe_contains_the_actual_automatic_sparse_window(tmp_path):
    from marketmind.forecasting.model_families import law_from_recipe

    q = question(200)
    # Keep all source rows demonstrably available before this fixture's origin.
    q["target"]["information_cutoff"] = "2021-01-01T00:00:00Z"
    fit = h_handler(context(q, "H02", tmp_path)).output
    assert fit["diagnostics"]["usable_n"] == 120
    source_law = law_from_recipe(fit["recipe"])
    reported = law_from_recipe(fit["law"])
    assert len(fit["recipe"]["inputs"]["responses"]) == 120
    assert source_law.probability_between(-1, 1) == pytest.approx(
        reported.latent.probability_between(-1, 1)
    )


def test_original_vintage_rows_are_eligible_not_evaluated_until_actual_k_receipts(
    tmp_path,
):
    from marketmind_orchestrator.proposal_pipeline.handlers import vintage
    from marketmind_orchestrator.proposal_pipeline.fixtures import fixture

    q = question()
    for row in q["dataset"]["rows"]:
        row["vintage_evidence"] = "VERIFIED_ORIGINAL"
    fitted = h_handler(context(q, "H02", tmp_path)).output
    assert fitted["evidence_class"] == "SPARSE_PROVISIONAL"
    g6 = vintage(
        context(q, "G06", tmp_path, {"Q01:G05": {"rows": q["dataset"]["rows"]}})
    )
    assert g6.evidence_class == "SPARSE_PROVISIONAL"
    assert g6.output["timing_eligibility"] == "ORIGINAL_VINTAGE_ELIGIBLE_UNEVALUATED"
    q["model"]["primary_loss"] = "LOG_MASS"
    q["evaluation_cases"] = [
        {
            "case_id": str(i),
            "origin": (T + timedelta(days=i)).isoformat(),
            "target_available_at": (T + timedelta(days=i, hours=1)).isoformat(),
            "actual": value,
            "vintage_evidence": "VERIFIED_ORIGINAL",
        }
        for i, value in enumerate(q["model"]["inputs"]["responses"])
    ]
    q["evaluation_recipes"] = [
        {
            "model_id": "baseline",
            "engine": "E",
            "settings": {"bandwidth_factor": 0.25},
            "baseline": True,
        }
    ]
    review = fixture(ten=False)["host_outputs"]["K06"]
    reviewed = k_handler(context(q, "K06", tmp_path, host=review))
    assert reviewed.evidence_class == "REALTIME_EVALUATED"
    assert reviewed.output["selection"]["outer_count"] > 0
    assert reviewed.output["selection"]["comparative_support"] == "PRELIMINARY"


def test_unavailable_future_rows_are_not_parsed_or_fitted(tmp_path):
    q = question()
    q["dataset"]["rows"][-1]["available_at"] = "2021-01-01T00:00:00Z"
    before = h_handler(context(q, "H02", tmp_path)).output
    changed = deepcopy(q)
    changed["dataset"]["rows"][-1]["value"] = "NOT_A_NUMBER"
    changed["model"]["inputs"]["responses"][-1] = "OTHER_FUTURE_VALUE"
    after = h_handler(context(changed, "H02", tmp_path)).output
    assert before["scientific_computation_key"] == after["scientific_computation_key"]
    assert before["law"] == after["law"]


def test_g05_true_component_transform_and_h02_binding_share_the_same_values(tmp_path):
    from marketmind_orchestrator.proposal_pipeline.handlers import vintage

    q = question()
    q["target"]["expression_AST"] = {
        "op": "signed_difference",
        "args": [
            {"component": "later", "unit": "u"},
            {"component": "earlier", "unit": "u"},
        ],
    }
    raw = [
        {
            "row_id": str(i),
            "components": {"later": str(i), "earlier": str(i + 2)},
            "available_at": "2019-12-01T00:00:00Z",
            "vintage_evidence": "PUBLISHER_CLAIM",
        }
        for i in range(30)
    ]
    q["dataset"]["rows"] = raw
    q["model"]["inputs"]["responses"] = ["-2"] * 30
    output = vintage(context(q, "G05", tmp_path, {"Q01:G04": {"rows": raw}}))
    assert output.outcome == "ACCEPTED"
    assert output.output["transform_receipt"]["component_verified_count"] == 30
    fit = h_handler(context(q, "H02", tmp_path)).output
    assert fit["diagnostics"]["usable_n"] == 30
    assert all(float(x) == -2 for x in fit["parameters"]["centers"])
    bad = deepcopy(q)
    bad["dataset"]["rows"][0]["value"] = "2"
    assert (
        vintage(
            context(bad, "G05", tmp_path, {"Q01:G04": {"rows": bad["dataset"]["rows"]}})
        ).outcome
        == "INCOMPLETE"
    )


def test_publication_branch_is_frozen_before_scoring_and_does_not_refit_valid_law(
    tmp_path,
):
    from marketmind_orchestrator.proposal_pipeline.contracts import semantic_target_hash
    from decimal import Decimal

    q = question()
    valid_fit = h_handler(context(q, "H02", tmp_path)).output
    conditional = _calculation(context(q, "L06", tmp_path))
    unknown = j_handler(context(q, "J06", tmp_path)).output
    assert unknown["publication_branch"]["void_probability"] is None
    assert unknown["law_hash"] == conditional["law_hash"]
    q["void_probability"] = ".1"
    q["void_gross_return"] = "1"
    q["void_parameter_basis"] = {
        "parameter_id": "void_probability",
        "scope_model_hash": semantic_target_hash(q["target"]),
        "value_or_distribution_ref": ".1",
        "units": "probability",
        "role": "PUBLICATION_STATUS_PROBABILITY",
        "basis": "JUDGMENT",
        "rationale": "Synthetic publication-status planning case",
        "integration_location": "PUBLICATION_BRANCH",
    }
    current_fit = h_handler(context(q, "H02", tmp_path)).output
    frozen = j_handler(context(q, "J06", tmp_path)).output
    row = _calculation(context(q, "L06", tmp_path))
    assert (
        current_fit["scientific_computation_key"]
        == valid_fit["scientific_computation_key"]
    )
    assert current_fit["reuse"] == "REVALIDATED_NUMERICAL_REUSE"
    assert (
        frozen["law_hash"] == row["law_hash"]
        and frozen["law_hash"] != unknown["law_hash"]
    )
    assert Decimal(row["probabilities"]["void"]) == Decimal(".1")
    assert Decimal(row["probabilities"]["bullseye"]) == Decimal(
        conditional["probabilities"]["bullseye"]
    ) * Decimal(".9")
