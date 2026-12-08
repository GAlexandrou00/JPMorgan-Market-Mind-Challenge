import pytest
from marketmind.forecasting.publication import (
    compile_publication_branch,
    predictive_package_hash,
)
from marketmind.forecasting.proposal import calculate_proposal_question
from test_proposal_v3 import question


def test_unknown_void_is_conditional_not_fabricated_zero_or_confidence():
    q = question()
    q.pop("void_probability")
    q.pop("void_parameter_basis")
    row = calculate_proposal_question(q)
    assert row["probability_denominator"] == "GIVEN_VALID_RESOLUTION"
    assert row["publication_branch"]["void_probability"] is None
    assert row["confidence"]["value"] is None
    q["confidence"]["denominator"] = "VALID_RESOLUTION"
    row = calculate_proposal_question(q)
    assert row["confidence"]["value"] == "79" and row["confidence"]["conditional"]


def test_explicit_mass_requires_real_parameter_basis_and_integrates_once():
    q = question()
    q["void_probability"] = ".1"
    q["void_parameter_basis"]["value_or_distribution_ref"] = ".1"
    q["void_gross_return"] = "1"
    q["confidence"]["void_probability"] = ".1"
    row = calculate_proposal_question(q)
    from decimal import Decimal as D

    assert D(row["probabilities"]["bullseye"]) == D(".513") and D(
        row["probabilities"]["void"]
    ) == D(".1")
    assert row["confidence"]["value"] == "71"
    q["confidence"]["denominator"] = "VALID_RESOLUTION"
    assert calculate_proposal_question(q)["confidence"]["value"] == "79"
    q.pop("void_parameter_basis")
    with pytest.raises(ValueError, match="ParameterBasis"):
        calculate_proposal_question(q)


def test_status_posterior_recipe_and_package_hash_not_payoff_selected():
    recipe = {
        "type": "registered_recipe",
        "engine": "D",
        "version": 1,
        "inputs": {"observations": ["0", "0", "1"], "support": ["0", "1"]},
    }
    branch = compile_publication_branch(
        scope_hash="target", status_recipe=recipe, fit_origin="2026-10-30T10:00:00Z"
    )
    assert float(branch["void_probability"]) == pytest.approx(0.375)
    assert branch["basis"]["basis"] == "ESTIMATED"
    law = {"kind": "finite_v1", "values": ["1"], "weights": ["1"]}
    unknown = compile_publication_branch()
    assert predictive_package_hash(law, branch) != predictive_package_hash(law, unknown)


def test_confidence_changes_bind_analysis_vector_but_never_physical_package():
    q = question()
    first = calculate_proposal_question(q)
    q["confidence"]["quantum"] = ".1"
    second = calculate_proposal_question(q)
    assert first["law_hash"] == second["law_hash"]
    assert first["analysis_hash"] != second["analysis_hash"]
