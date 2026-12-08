"""Small immutable routing/reference contracts; no prompts or analytical payloads."""

from dataclasses import dataclass
from enum import StrEnum
from pydantic import model_validator
from typing import Self
from marketmind_orchestrator.agents.common import AgentRole, ToolCapability
from marketmind_orchestrator.agents.outputs import (
    OfficialForecastWriteMode,
    AllocationWriteMode,
)
from marketmind_orchestrator.workflow.schemas import (
    Record,
    Token,
    Reason,
    Revision,
    RoundNumber,
    RoundReadinessReport,
)
from marketmind_orchestrator.workflow.states import (
    QuestionWorkflowState,
    RoundWorkflowState,
)


class ActionKind(StrEnum):
    RUN_ROUND_TRIAGE = "RUN_ROUND_TRIAGE"
    WAIT_FOR_TRIAGE_RESULT = "WAIT_FOR_TRIAGE_RESULT"
    BEGIN_OR_RESUME_QUESTION_RESEARCH = "BEGIN_OR_RESUME_QUESTION_RESEARCH"
    AWAIT_RESEARCH_APPROVAL = "AWAIT_RESEARCH_APPROVAL"
    RUN_IMPLEMENTATION_HANDOFF = "RUN_IMPLEMENTATION_HANDOFF"
    WAIT_FOR_HANDOFF_RESULT = "WAIT_FOR_HANDOFF_RESULT"
    RUN_IMPLEMENTATION = "RUN_IMPLEMENTATION"
    WAIT_FOR_IMPLEMENTATION_RESULT = "WAIT_FOR_IMPLEMENTATION_RESULT"
    AWAIT_IMPLEMENTATION_REVIEW = "AWAIT_IMPLEMENTATION_REVIEW"
    AWAIT_REVISION_DIRECTION = "AWAIT_REVISION_DIRECTION"
    RUN_ALLOCATION_ANALYSIS = "RUN_ALLOCATION_ANALYSIS"
    WAIT_FOR_ALLOCATION_RESULT = "WAIT_FOR_ALLOCATION_RESULT"
    AWAIT_ALLOCATION_APPROVAL = "AWAIT_ALLOCATION_APPROVAL"
    RESOLVE_QUESTION_REVIEW_REQUIRED = "RESOLVE_QUESTION_REVIEW_REQUIRED"
    RESOLVE_COMPETITION_MECHANIC = "RESOLVE_COMPETITION_MECHANIC"
    WAIT_FOR_CATALYST = "WAIT_FOR_CATALYST"
    NO_ACTION = "NO_ACTION"


class ActionOwner(StrEnum):
    ANALYTICAL_AGENT = "ANALYTICAL_AGENT"
    IMPLEMENTATION_EXECUTOR = "IMPLEMENTATION_EXECUTOR"
    HUMAN_PARTICIPANT = "HUMAN_PARTICIPANT"
    NONE = "NONE"


@dataclass(frozen=True)
class OrchestrationAction:
    action_id: str
    action_kind: ActionKind
    round_number: int
    question_id: str | None
    workflow_state: QuestionWorkflowState | RoundWorkflowState | None
    workflow_revision: int
    owner: ActionOwner
    agent_role: AgentRole | None
    required_skills: tuple[str, ...]
    allowed_capabilities: tuple[ToolCapability, ...]
    expected_output_contract: str | None
    requires_human_action: bool
    reason: str
    research_version: str | None = None
    implementation_version: str | None = None
    triage_version: str | None = None
    allocation_version: str | None = None


@dataclass(frozen=True)
class OrchestrationPlan:
    round_number: int
    round_state: RoundWorkflowState
    round_revision: int
    required_question_count: int
    ready_question_count: int
    allocation_unlocked: bool
    actions: tuple[OrchestrationAction, ...]
    readiness: RoundReadinessReport
    # Result-derived advice is transient. get_plan never caches or persists it.
    advisory_actions: tuple[OrchestrationAction, ...] = ()


@dataclass(frozen=True)
class QuestionVersionReference:
    question_id: str
    research_version: str | None
    implementation_version: str | None


@dataclass(frozen=True)
class WriteAuthorizationCeiling:
    """Trusted request constraints; outputs cannot increase these ceilings."""

    handoff: OfficialForecastWriteMode = (
        OfficialForecastWriteMode.NO_OFFICIAL_FORECAST_WRITE
    )
    allocation: AllocationWriteMode = AllocationWriteMode.PROPOSAL_ONLY


@dataclass(frozen=True)
class AgentExecutionRequest:
    action: OrchestrationAction
    required_question_ids: tuple[str, ...]
    question_versions: tuple[QuestionVersionReference, ...]
    authorization: WriteAuthorizationCeiling = WriteAuthorizationCeiling()


@dataclass(frozen=True)
class ImplementationExecutionRequest:
    action: OrchestrationAction
    approved_research_version: str
    # Phase 6 must supply the durable handoff/spec reference, not its text here.
    implementation_spec_reference: str | None = None


class ImplementationResultStatus(StrEnum):
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class ImplementationResult(Record):
    round_number: RoundNumber
    question_id: Token
    status: ImplementationResultStatus
    implementation_version: Token | None = None
    failure_reason: Reason | None = None

    @model_validator(mode="after")
    def check_status(self) -> Self:
        if self.status == ImplementationResultStatus.COMPLETED:
            if self.implementation_version is None or self.failure_reason is not None:
                raise ValueError("Completion requires a version and no failure reason")
        elif self.failure_reason is None or self.implementation_version is not None:
            raise ValueError("Failure requires a reason and no successful version")
        return self
