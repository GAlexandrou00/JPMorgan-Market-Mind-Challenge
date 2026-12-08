"""Agent transport contracts; analytical labels never record workflow approvals."""

from decimal import Decimal
from enum import StrEnum
from math import fsum
from typing import Annotated, Self

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
QuestionId = Annotated[str, Field(pattern=r"^Q[0-9]{2}$")]
Probability = Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]
Amount = Annotated[Decimal, Field(ge=0, allow_inf_nan=False)]


class OutputModel(BaseModel):
    """Reject undeclared fields; these models do not persist or authorize actions."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class HistoricalDataFeasibility(StrEnum):
    STRONG = "STRONG"
    USABLE_WITH_LIMITATIONS = "USABLE_WITH_LIMITATIONS"
    WEAK = "WEAK"
    UNKNOWN = "UNKNOWN"


class TriageMethodologyClass(StrEnum):
    EXTERNAL_ANCHOR_HEAVY = "EXTERNAL_ANCHOR_HEAVY"
    HYBRID = "HYBRID"
    OWN_MODEL_OR_BASE_RATE_HEAVY = "OWN_MODEL_OR_BASE_RATE_HEAVY"
    RESEARCH_FIRST_UNCERTAIN = "RESEARCH_FIRST_UNCERTAIN"


class ResearchUrgency(StrEnum):
    URGENT = "URGENT"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class QuestionBrief(OutputModel):
    question_id: QuestionId
    title: Text
    exact_target_summary: Text
    resolution_timing: str | None = None
    resolution_source: str | None = None
    target_conventions: list[str] = Field(default_factory=list)
    provisional_methodology_class: TriageMethodologyClass
    methodology_rationale: str | None = None
    urgency: ResearchUrgency
    urgency_rationale: str | None = None
    historical_data_feasibility: HistoricalDataFeasibility
    research_priorities: list[str] = Field(default_factory=list)
    direct_forecast_leads: list[str] = Field(default_factory=list)
    related_forecast_leads: list[str] = Field(default_factory=list)
    market_evidence_leads: list[str] = Field(default_factory=list)
    historical_data_leads: list[str] = Field(default_factory=list)
    candidate_baselines: list[str] = Field(default_factory=list)
    candidate_models: list[str] = Field(default_factory=list)
    uncertainty_path: str | None = None
    catalysts: list[str] = Field(default_factory=list)
    monitoring_leads: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    dependencies: list[QuestionId] = Field(default_factory=list)
    unresolved_questions: list[str] = Field(default_factory=list)
    triage_confidence: str | None = None


class CrossQuestionDependency(OutputModel):
    question_ids: list[QuestionId]
    shared_evidence_or_driver: Text
    research_implication: Text


class RoundTriageOutput(OutputModel):
    round_number: int = Field(ge=1, le=6)
    forecasting_repo_head: str | None = None
    information_cutoff: AwareDatetime | None = None
    lock_status: str | None = None
    question_briefs: list[QuestionBrief] = Field(default_factory=list)
    research_order: list[QuestionId] = Field(default_factory=list)
    cross_question_dependencies: list[CrossQuestionDependency] = Field(
        default_factory=list
    )
    unresolved_round_issues: list[str] = Field(default_factory=list)
    qa_notes: list[str] = Field(default_factory=list)


class HandoffReadiness(StrEnum):
    READY = "READY"
    NOT_READY = "NOT_READY"


class DecisionCategory(StrEnum):
    AGREED_LOCKED = "AGREED_LOCKED"
    CANDIDATE_TO_TEST = "CANDIDATE_TO_TEST"
    REJECTED_OR_SUPERSEDED = "REJECTED_OR_SUPERSEDED"
    UNRESOLVED = "UNRESOLVED"


class OfficialForecastWriteMode(StrEnum):
    NO_OFFICIAL_FORECAST_WRITE = "NO_OFFICIAL_FORECAST_WRITE"
    DRAFT_FORECAST_WRITE_AUTHORIZED = "DRAFT_FORECAST_WRITE_AUTHORIZED"
    APPROVED_REVISION_WRITE_AUTHORIZED = "APPROVED_REVISION_WRITE_AUTHORIZED"


class DecisionLedgerItem(OutputModel):
    category: DecisionCategory
    topic: Text
    decision_or_issue: Text
    rationale: Text
    supporting_reference: str | None = None


class ImplementationHandoffOutput(OutputModel):
    round_number: int = Field(ge=1, le=6)
    question_id: QuestionId
    forecasting_repo_head: str | None = None
    information_cutoff: AwareDatetime | None = None
    readiness: HandoffReadiness
    blockers: list[Text] = Field(default_factory=list)
    exact_target_summary: str | None = None
    decision_ledger: list[DecisionLedgerItem] = Field(default_factory=list)
    official_write_mode: OfficialForecastWriteMode = (
        OfficialForecastWriteMode.NO_OFFICIAL_FORECAST_WRITE
    )
    proposed_paths: tuple[Text, ...] = ()
    implementation_spec: Text | None = None
    qa_notes: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def check_specification(self) -> Self:
        if self.readiness == HandoffReadiness.NOT_READY:
            if self.implementation_spec is not None or not self.blockers:
                raise ValueError(
                    "NOT_READY requires blockers and no implementation_spec"
                )
        elif self.implementation_spec is None or self.blockers:
            raise ValueError("READY requires an implementation_spec and no blockers")
        return self


class QuestionAllocationReadiness(StrEnum):
    READY = "READY"
    READY_WITH_MATERIAL_UNCERTAINTY = "READY_WITH_MATERIAL_UNCERTAINTY"
    STALE_REVIEW_REQUIRED = "STALE_REVIEW_REQUIRED"
    NOT_READY = "NOT_READY"


class CompetitionMechanicStatus(StrEnum):
    VERIFIED = "VERIFIED"
    CONDITIONAL = "CONDITIONAL"
    UNKNOWN = "UNKNOWN"


class AllocationReadiness(StrEnum):
    FINAL_ALLOCATION_READY = "FINAL_ALLOCATION_READY"
    PROVISIONAL_WAITING_FOR_CATALYST = "PROVISIONAL_WAITING_FOR_CATALYST"
    NOT_READY_QUESTION_UPDATE_REQUIRED = "NOT_READY_QUESTION_UPDATE_REQUIRED"
    NOT_READY_COMPETITION_MECHANIC_UNRESOLVED = (
        "NOT_READY_COMPETITION_MECHANIC_UNRESOLVED"
    )


class AllocationWriteMode(StrEnum):
    PROPOSAL_ONLY = "PROPOSAL_ONLY"
    DRAFT_ALLOCATION_WRITE_AUTHORIZED = "DRAFT_ALLOCATION_WRITE_AUTHORIZED"
    APPROVED_FINAL_ALLOCATION_WRITE_AUTHORIZED = (
        "APPROVED_FINAL_ALLOCATION_WRITE_AUTHORIZED"
    )


class MechanicAssessment(OutputModel):
    mechanic: Text
    status: CompetitionMechanicStatus
    interpreted_value: str | None = None
    evidence_reference: str | None = None
    allocation_effect: Text


class QuestionAllocationDossier(OutputModel):
    question_id: QuestionId
    readiness: QuestionAllocationReadiness
    approved_answer_reference: str | None = None
    p_bullseye: Probability | None = None
    p_partial_only: Probability | None = None
    p_miss: Probability | None = None
    probability_reliability_notes: str | None = None
    model_evidence_risk: list[str] = Field(default_factory=list)
    catalysts: list[str] = Field(default_factory=list)
    monitoring_freshness: str | None = None
    shared_failure_modes: list[str] = Field(default_factory=list)
    forecast_review_required: bool = False

    @field_validator("p_bullseye", "p_partial_only", "p_miss", mode="before")
    @classmethod
    def reject_boolean_probabilities(cls, value):
        if isinstance(value, bool):
            raise ValueError("Probabilities must be numeric, not boolean")
        return value

    @model_validator(mode="after")
    def check_probability_total(self) -> Self:
        values = (self.p_bullseye, self.p_partial_only, self.p_miss)
        if all(value is not None for value in values) and abs(fsum(values) - 1) > 1e-9:
            raise ValueError("A full probability triplet must sum to one within 1e-9")
        return self


class StakeRecommendation(OutputModel):
    question_id: QuestionId
    proposed_stake: Amount
    reasoning: Text
    forecast_review_required: bool = False


class CandidatePortfolio(OutputModel):
    name: Text
    allocations: list[StakeRecommendation] = Field(default_factory=list)
    total_stake: Amount | None = None
    expected_value_or_payoff_summary: str | None = None
    assumptions: list[str] = Field(default_factory=list)


class AllocationOutput(OutputModel):
    round_number: int = Field(ge=1, le=6)
    forecasting_repo_head: str | None = None
    information_cutoff: AwareDatetime | None = None
    readiness: AllocationReadiness
    write_mode: AllocationWriteMode = AllocationWriteMode.PROPOSAL_ONLY
    mechanics: list[MechanicAssessment] = Field(default_factory=list)
    question_dossiers: list[QuestionAllocationDossier] = Field(default_factory=list)
    risk_map: list[str] = Field(default_factory=list)
    candidate_portfolios: list[CandidatePortfolio] = Field(default_factory=list)
    recommended_allocation: list[StakeRecommendation] | None = None
    stress_tests: list[str] = Field(default_factory=list)
    required_actions: list[str] = Field(default_factory=list)
    qa_notes: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def check_final_write_claim(self) -> Self:
        if (
            self.write_mode
            == AllocationWriteMode.APPROVED_FINAL_ALLOCATION_WRITE_AUTHORIZED
            and self.readiness != AllocationReadiness.FINAL_ALLOCATION_READY
        ):
            raise ValueError(
                "A non-final analysis cannot claim approved final write mode"
            )
        return self
