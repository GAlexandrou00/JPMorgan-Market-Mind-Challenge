"""Immutable typed workflow records, separate from analytical agent output."""

from typing import Annotated, Literal
from enum import StrEnum
from pydantic import (
    model_validator,
    BaseModel,
    ConfigDict,
    AwareDatetime,
    Field,
    StringConstraints,
    field_validator,
)
from .states import (
    ApprovalStatus,
    ApprovalType,
    QuestionWorkflowState,
    RoundWorkflowState,
    WorkflowEventType,
)

Token = Annotated[
    str, StringConstraints(strict=True, min_length=1, max_length=512, pattern=r"\S")
]
Reason = Annotated[
    str, StringConstraints(strict=True, min_length=1, max_length=2048, pattern=r"\S")
]
RoundNumber = Annotated[int, Field(strict=True, gt=0)]
Revision = Annotated[int, Field(strict=True, ge=0)]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class RoundWorkflow(Record):
    round_number: RoundNumber
    state: RoundWorkflowState
    required_question_ids: Annotated[tuple[Token, ...], Field(min_length=1)]
    triage_version: Token | None = None
    allocation_version: Token | None = None
    revision: Revision
    created_at: AwareDatetime
    updated_at: AwareDatetime

    @field_validator("required_question_ids")
    @classmethod
    def unique_questions(cls, ids: tuple[str, ...]) -> tuple[str, ...]:
        if len(set(ids)) != len(ids):
            raise ValueError("Required question IDs must be unique")
        return ids


class QuestionWorkflow(Record):
    round_number: RoundNumber
    question_id: Token
    state: QuestionWorkflowState
    current_research_version: Token | None = None
    current_implementation_version: Token | None = None
    revision: Revision
    created_at: AwareDatetime
    updated_at: AwareDatetime


class ApprovalRecord(Record):
    approval_id: Token
    approval_type: ApprovalType
    status: ApprovalStatus
    round_number: RoundNumber
    question_id: Token | None
    subject_version: Token
    actor: Literal["HUMAN_PARTICIPANT", "AI_SUPERVISOR"]
    approved_at: AwareDatetime
    invalidated_at: AwareDatetime | None = None
    invalidation_reason: Reason | None = None
    source_event_id: Token
    invalidation_event_id: Token | None = None

    @model_validator(mode="after")
    def check_actor_authority(self):
        if (
            self.actor == "AI_SUPERVISOR"
            and self.approval_type != ApprovalType.IMPLEMENTATION
        ):
            raise ValueError("AI supervisor can approve only delegated implementation")
        return self


class WorkflowEvent(Record):
    sequence: int
    event_id: Token
    event_type: WorkflowEventType
    round_number: RoundNumber
    question_id: Token | None
    from_state: QuestionWorkflowState | None
    to_state: QuestionWorkflowState | None
    round_from_state: RoundWorkflowState | None
    round_to_state: RoundWorkflowState
    subject_version: Token | None
    reason: Reason | None
    occurred_at: AwareDatetime
    command_fingerprint: str


class BlockerCode(StrEnum):
    WRONG_STATE = "WRONG_STATE"
    MISSING_RESEARCH_VERSION = "MISSING_RESEARCH_VERSION"
    MISSING_RESEARCH_APPROVAL = "MISSING_RESEARCH_APPROVAL"
    STALE_RESEARCH_APPROVAL = "STALE_RESEARCH_APPROVAL"
    MISSING_IMPLEMENTATION_VERSION = "MISSING_IMPLEMENTATION_VERSION"
    MISSING_IMPLEMENTATION_APPROVAL = "MISSING_IMPLEMENTATION_APPROVAL"
    STALE_IMPLEMENTATION_APPROVAL = "STALE_IMPLEMENTATION_APPROVAL"
    TRIAGE_INCOMPLETE = "TRIAGE_INCOMPLETE"
    MISSING_REQUIRED_QUESTION = "MISSING_REQUIRED_QUESTION"
    QUESTION_NOT_READY = "QUESTION_NOT_READY"


class ReadinessBlocker(Record):
    code: BlockerCode
    question_id: Token | None = None


class QuestionReadinessReport(Record):
    question_id: Token
    ready: bool
    blockers: tuple[ReadinessBlocker, ...]


class RoundReadinessReport(Record):
    round_number: RoundNumber
    ready: bool
    blockers: tuple[ReadinessBlocker, ...]
    per_question: tuple[QuestionReadinessReport, ...]


class WorkflowSnapshot(Record):
    """One consistent read of process records and canonical derived readiness."""

    round_workflow: RoundWorkflow
    questions: tuple[QuestionWorkflow, ...]
    readiness: RoundReadinessReport
