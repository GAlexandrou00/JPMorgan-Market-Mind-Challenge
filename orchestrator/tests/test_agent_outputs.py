"""Check analytical transport invariants without executing forecasts or allocations."""

import json
from decimal import Decimal

import pytest
from agents import AgentOutputSchema
from agents.exceptions import ModelBehaviorError
from pydantic import ValidationError

from marketmind_orchestrator.agents.outputs import (
    AllocationOutput,
    AllocationReadiness,
    AllocationWriteMode,
    CandidatePortfolio,
    ImplementationHandoffOutput,
    OfficialForecastWriteMode,
    QuestionAllocationDossier,
    RoundTriageOutput,
    StakeRecommendation,
)


def test_round_triage_contract_has_no_final_decision_fields_or_fixed_count():
    payload = {
        "round_number": 2,
        "information_cutoff": "2026-10-05T12:00:00+01:00",
        "question_briefs": [
            {
                "question_id": "Q01",
                "title": "Synthetic research target",
                "exact_target_summary": "Synthetic operational quantity",
                "provisional_methodology_class": "RESEARCH_FIRST_UNCERTAIN",
                "urgency": "MEDIUM",
                "historical_data_feasibility": "UNKNOWN",
            }
        ],
        "research_order": ["Q01"],
    }
    result = RoundTriageOutput.model_validate(payload)
    assert (
        len(result.question_briefs) == 1
    )  # Official set validation belongs to runtime.
    assert result.question_briefs[0].candidate_models == []
    assert result.forecasting_repo_head is None  # Unknown provenance is representable.
    assert (
        AgentOutputSchema(RoundTriageOutput).validate_json(result.model_dump_json())
        == result
    )
    with pytest.raises(ValidationError):
        RoundTriageOutput.model_validate({**payload, "final_forecast": 99})


@pytest.mark.parametrize(
    "readiness,spec,blockers",
    [
        ("READY", None, []),
        ("READY", "   ", []),
        ("READY", "synthetic specification", ["unresolved data choice"]),
        ("NOT_READY", "synthetic specification", ["missing approval"]),
        ("NOT_READY", None, []),
        ("NOT_READY", None, ["   "]),
    ],
)
def test_handoff_rejects_inconsistent_readiness(readiness, spec, blockers):
    with pytest.raises(ValidationError):
        ImplementationHandoffOutput(
            round_number=2,
            question_id="Q01",
            readiness=readiness,
            implementation_spec=spec,
            blockers=blockers,
        )


def test_handoff_defaults_and_sdk_validation():
    ready = ImplementationHandoffOutput(
        round_number=2,
        question_id="Q01",
        readiness="READY",
        implementation_spec="Synthetic implementation-only specification",
    )
    assert (
        ready.official_write_mode
        == OfficialForecastWriteMode.NO_OFFICIAL_FORECAST_WRITE
    )
    blocked = ImplementationHandoffOutput(
        round_number=2,
        question_id="Q01",
        readiness="NOT_READY",
        blockers=["No explicit research approval supplied"],
    )
    assert blocked.implementation_spec is None
    schema = AgentOutputSchema(ImplementationHandoffOutput)
    assert schema.validate_json(blocked.model_dump_json()) == blocked
    invalid = ready.model_dump(mode="json")
    invalid["implementation_spec"] = None
    # SDK wraps Pydantic errors in its specific model-output exception.
    with pytest.raises(ModelBehaviorError):
        schema.validate_json(json.dumps(invalid))


@pytest.mark.parametrize("field", ["p_bullseye", "p_partial_only", "p_miss"])
@pytest.mark.parametrize("value", [-0.01, 1.01, float("nan"), float("inf"), True])
def test_invalid_probabilities_are_rejected(field, value):
    with pytest.raises(ValidationError):
        QuestionAllocationDossier(
            question_id="Q01", readiness="NOT_READY", **{field: value}
        )


def test_probability_triplet_sum_and_missing_values():
    unknown = QuestionAllocationDossier(question_id="Q01", readiness="NOT_READY")
    assert (
        unknown.p_bullseye is None
        and unknown.p_partial_only is None
        and unknown.p_miss is None
    )
    partial = QuestionAllocationDossier(
        question_id="Q01", readiness="NOT_READY", p_bullseye=0.4
    )
    assert (
        partial.p_miss is None
    )  # Missing values are not invented by the transport contract.
    with pytest.raises(ValidationError, match="sum to one"):
        QuestionAllocationDossier(
            question_id="Q01",
            readiness="READY",
            p_bullseye=0.5,
            p_partial_only=0.4,
            p_miss=0.2,
        )
    valid = QuestionAllocationDossier(
        question_id="Q01",
        readiness="READY",
        p_bullseye=0.4,
        p_partial_only=0.3,
        p_miss=0.3000000001,
    )
    assert valid.p_bullseye == 0.4


@pytest.mark.parametrize(
    "readiness",
    [
        "PROVISIONAL_WAITING_FOR_CATALYST",
        "NOT_READY_QUESTION_UPDATE_REQUIRED",
        "NOT_READY_COMPETITION_MECHANIC_UNRESOLVED",
    ],
)
def test_nonfinal_allocation_cannot_claim_approved_final_write(readiness):
    proposal = AllocationOutput(round_number=2, readiness=readiness)
    assert proposal.write_mode == AllocationWriteMode.PROPOSAL_ONLY
    assert proposal.recommended_allocation is None
    with pytest.raises(ValidationError, match="non-final"):
        AllocationOutput(
            round_number=2,
            readiness=readiness,
            write_mode="APPROVED_FINAL_ALLOCATION_WRITE_AUTHORIZED",
        )


def test_final_readiness_is_still_proposal_and_decimal_stakes_are_exact():
    recommendation = StakeRecommendation(
        question_id="Q01",
        proposed_stake="25.10",
        reasoning="Synthetic test input only",
    )
    proposal = AllocationOutput(
        round_number=2,
        readiness=AllocationReadiness.FINAL_ALLOCATION_READY,
        recommended_allocation=[recommendation],
        candidate_portfolios=[CandidatePortfolio(name="Synthetic diagnostic")],
    )
    assert proposal.write_mode == AllocationWriteMode.PROPOSAL_ONLY
    assert recommendation.proposed_stake == Decimal("25.10")
    assert proposal.candidate_portfolios[0].expected_value_or_payoff_summary is None
    assert (
        AgentOutputSchema(AllocationOutput).validate_json(proposal.model_dump_json())
        == proposal
    )
    with pytest.raises(ValidationError):
        StakeRecommendation(question_id="Q01", proposed_stake=-1, reasoning="Invalid")


def test_cutoff_requires_timezone_when_supplied():
    with pytest.raises(ValidationError):
        RoundTriageOutput(round_number=2, information_cutoff="2026-10-05T12:00:00")


def test_top_level_output_mutation_cannot_bypass_validation():
    proposal = AllocationOutput(
        round_number=2, readiness="NOT_READY_QUESTION_UPDATE_REQUIRED"
    )
    with pytest.raises(ValidationError):
        proposal.write_mode = (
            AllocationWriteMode.APPROVED_FINAL_ALLOCATION_WRITE_AUTHORIZED
        )
    assert proposal.write_mode == AllocationWriteMode.PROPOSAL_ONLY
