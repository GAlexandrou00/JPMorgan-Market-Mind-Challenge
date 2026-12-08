"""Pure legal edges. A legal edge alone does not authorize a command."""

from types import MappingProxyType
from .states import QuestionWorkflowState as Q, RoundWorkflowState as R
from .errors import InvalidTransitionError

QUESTION_TRANSITIONS = MappingProxyType(
    {
        Q.NOT_STARTED: frozenset({Q.RESEARCHING}),
        Q.RESEARCHING: frozenset({Q.AWAITING_RESEARCH_APPROVAL}),
        Q.AWAITING_RESEARCH_APPROVAL: frozenset({Q.RESEARCH_APPROVED, Q.RESEARCHING}),
        Q.RESEARCH_APPROVED: frozenset({Q.HANDOFF_IN_PROGRESS, Q.RESEARCHING}),
        Q.HANDOFF_IN_PROGRESS: frozenset({Q.READY_FOR_IMPLEMENTATION, Q.RESEARCHING}),
        Q.READY_FOR_IMPLEMENTATION: frozenset(
            {Q.IMPLEMENTATION_IN_PROGRESS, Q.RESEARCHING, Q.REVISION_REQUIRED}
        ),
        Q.IMPLEMENTATION_IN_PROGRESS: frozenset(
            {
                Q.AWAITING_IMPLEMENTATION_REVIEW,
                Q.READY_FOR_IMPLEMENTATION,
                Q.RESEARCHING,
                Q.REVISION_REQUIRED,
            }
        ),
        Q.AWAITING_IMPLEMENTATION_REVIEW: frozenset(
            {Q.READY_FOR_ALLOCATION, Q.REVISION_REQUIRED, Q.RESEARCHING}
        ),
        Q.REVISION_REQUIRED: frozenset({Q.READY_FOR_IMPLEMENTATION, Q.RESEARCHING}),
        Q.READY_FOR_ALLOCATION: frozenset({Q.RESEARCHING, Q.REVISION_REQUIRED}),
    }
)
ALLOCATION_STATES = frozenset(
    {
        R.ALLOCATION_READY,
        R.ALLOCATION_IN_PROGRESS,
        R.AWAITING_ALLOCATION_APPROVAL,
        R.ALLOCATION_APPROVED,
    }
)
ROUND_TRANSITIONS = MappingProxyType(
    {
        R.CREATED: frozenset({R.TRIAGE_IN_PROGRESS}),
        R.TRIAGE_IN_PROGRESS: frozenset({R.QUESTIONS_ACTIVE}),
        R.QUESTIONS_ACTIVE: frozenset({R.ALLOCATION_READY}),
        R.ALLOCATION_READY: frozenset({R.ALLOCATION_IN_PROGRESS, R.QUESTIONS_ACTIVE}),
        R.ALLOCATION_IN_PROGRESS: frozenset(
            {R.AWAITING_ALLOCATION_APPROVAL, R.ALLOCATION_READY, R.QUESTIONS_ACTIVE}
        ),
        R.AWAITING_ALLOCATION_APPROVAL: frozenset(
            {R.ALLOCATION_APPROVED, R.ALLOCATION_READY, R.QUESTIONS_ACTIVE}
        ),
        R.ALLOCATION_APPROVED: frozenset({R.ALLOCATION_READY, R.QUESTIONS_ACTIVE}),
    }
)


def can_transition_question(source: Q, target: Q) -> bool:
    return target in QUESTION_TRANSITIONS.get(source, ())


def can_transition_round(source: R, target: R) -> bool:
    return target in ROUND_TRANSITIONS.get(source, ())


def require_question_transition(source: Q, target: Q) -> None:
    if not can_transition_question(source, target):
        raise InvalidTransitionError(
            f"Illegal question transition: {source} -> {target}"
        )


def require_round_transition(source: R, target: R) -> None:
    if not can_transition_round(source, target):
        raise InvalidTransitionError(f"Illegal round transition: {source} -> {target}")
