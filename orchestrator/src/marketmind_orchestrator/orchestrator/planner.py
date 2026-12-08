"""Pure state-to-action derivation using canonical agent metadata and readiness."""

import json
from marketmind_orchestrator.agents import AGENT_SPECS
from marketmind_orchestrator.agents.common import AgentRole
from marketmind_orchestrator.workflow.schemas import WorkflowSnapshot, BlockerCode as B
from marketmind_orchestrator.workflow.states import (
    QuestionWorkflowState as Q,
    RoundWorkflowState as R,
)
from marketmind_orchestrator.workflow.transitions import ALLOCATION_STATES
from .actions import (
    ActionKind as K,
    ActionOwner as O,
    OrchestrationAction,
    OrchestrationPlan,
)

_SPECS = {spec.role: spec for spec in AGENT_SPECS}
_AGENT_ACTIONS = {
    K.RUN_ROUND_TRIAGE: AgentRole.ROUND_DIRECTOR,
    K.WAIT_FOR_TRIAGE_RESULT: AgentRole.ROUND_DIRECTOR,
    K.BEGIN_OR_RESUME_QUESTION_RESEARCH: AgentRole.QUESTION_RESEARCH,
    K.RUN_IMPLEMENTATION_HANDOFF: AgentRole.IMPLEMENTATION_HANDOFF,
    K.WAIT_FOR_HANDOFF_RESULT: AgentRole.IMPLEMENTATION_HANDOFF,
    K.RUN_ALLOCATION_ANALYSIS: AgentRole.ALLOCATION,
    K.WAIT_FOR_ALLOCATION_RESULT: AgentRole.ALLOCATION,
}
_QUESTION_ACTIONS = {
    Q.NOT_STARTED: K.BEGIN_OR_RESUME_QUESTION_RESEARCH,
    Q.RESEARCHING: K.BEGIN_OR_RESUME_QUESTION_RESEARCH,
    Q.AWAITING_RESEARCH_APPROVAL: K.AWAIT_RESEARCH_APPROVAL,
    Q.RESEARCH_APPROVED: K.RUN_IMPLEMENTATION_HANDOFF,
    Q.HANDOFF_IN_PROGRESS: K.WAIT_FOR_HANDOFF_RESULT,
    Q.READY_FOR_IMPLEMENTATION: K.RUN_IMPLEMENTATION,
    Q.IMPLEMENTATION_IN_PROGRESS: K.WAIT_FOR_IMPLEMENTATION_RESULT,
    Q.AWAITING_IMPLEMENTATION_REVIEW: K.AWAIT_IMPLEMENTATION_REVIEW,
    Q.REVISION_REQUIRED: K.AWAIT_REVISION_DIRECTION,
    Q.READY_FOR_ALLOCATION: K.NO_ACTION,
}
_ROUND_ACTIONS = {
    R.CREATED: K.RUN_ROUND_TRIAGE,
    R.TRIAGE_IN_PROGRESS: K.WAIT_FOR_TRIAGE_RESULT,
    R.ALLOCATION_READY: K.RUN_ALLOCATION_ANALYSIS,
    R.ALLOCATION_IN_PROGRESS: K.WAIT_FOR_ALLOCATION_RESULT,
    R.AWAITING_ALLOCATION_APPROVAL: K.AWAIT_ALLOCATION_APPROVAL,
    R.ALLOCATION_APPROVED: K.NO_ACTION,
}
_HUMAN_ACTIONS = frozenset(
    {
        K.AWAIT_RESEARCH_APPROVAL,
        K.AWAIT_IMPLEMENTATION_REVIEW,
        K.AWAIT_REVISION_DIRECTION,
        K.AWAIT_ALLOCATION_APPROVAL,
        K.RESOLVE_QUESTION_REVIEW_REQUIRED,
        K.RESOLVE_COMPETITION_MECHANIC,
        K.WAIT_FOR_CATALYST,
    }
)
_RESEARCH_BLOCKERS = frozenset(
    {B.MISSING_RESEARCH_VERSION, B.MISSING_RESEARCH_APPROVAL, B.STALE_RESEARCH_APPROVAL}
)


def make_action(
    kind: K,
    snapshot: WorkflowSnapshot,
    question_id: str | None = None,
    *,
    reason: str | None = None,
) -> OrchestrationAction:
    """Canonical JSON array is an unambiguous, stable action key; no clock/UUID."""
    round_ = snapshot.round_workflow
    q = next((q for q in snapshot.questions if q.question_id == question_id), None)
    state = q.state if q else round_.state if question_id is None else None
    revision = q.revision if q else round_.revision
    research = q.current_research_version if q else None
    implementation = q.current_implementation_version if q else None
    triage = round_.triage_version if question_id is None else None
    allocation = round_.allocation_version if question_id is None else None
    role = _AGENT_ACTIONS.get(kind)
    spec = _SPECS.get(role)
    owner = (
        O.ANALYTICAL_AGENT
        if spec
        else (
            O.IMPLEMENTATION_EXECUTOR
            if kind in {K.RUN_IMPLEMENTATION, K.WAIT_FOR_IMPLEMENTATION_RESULT}
            else O.HUMAN_PARTICIPANT
            if kind in _HUMAN_ACTIONS
            else O.NONE
        )
    )
    key = json.dumps(
        [
            kind.value,
            round_.round_number,
            question_id,
            state.value if state is not None else None,
            revision,
            research,
            implementation,
            triage,
            allocation,
        ],
        ensure_ascii=True,
        separators=(",", ":"),
    )
    return OrchestrationAction(
        action_id="marketmind:" + key,
        action_kind=kind,
        round_number=round_.round_number,
        question_id=question_id,
        workflow_state=state,
        workflow_revision=revision,
        owner=owner,
        agent_role=role,
        required_skills=spec.required_skills if spec else (),
        allowed_capabilities=tuple(sorted(spec.allowed_tool_capabilities))
        if spec
        else (),
        expected_output_contract=spec.output_type.__name__
        if spec and spec.output_type
        else (
            "CONVERSATIONAL_INTERACTION"
            if role == AgentRole.QUESTION_RESEARCH
            else "ImplementationResult"
            if owner == O.IMPLEMENTATION_EXECUTOR
            else None
        ),
        requires_human_action=kind in _HUMAN_ACTIONS
        or kind == K.BEGIN_OR_RESUME_QUESTION_RESEARCH,
        reason=reason or kind.value.replace("_", " ").capitalize(),
        research_version=research,
        implementation_version=implementation,
        triage_version=triage,
        allocation_version=allocation,
    )


def derive_plan(snapshot: WorkflowSnapshot) -> OrchestrationPlan:
    """Never mutate/reconcile workflow and never interpret forecasting evidence."""
    round_ = snapshot.round_workflow
    readiness = snapshot.readiness
    actions = []
    if round_.state == R.QUESTIONS_ACTIVE or (
        round_.state in ALLOCATION_STATES and not readiness.ready
    ):
        questions = {q.question_id: q for q in snapshot.questions}
        reports = {r.question_id: r for r in readiness.per_question}
        for qid in sorted(round_.required_question_ids):
            q = questions.get(qid)
            report = reports[qid]
            if q is None:
                kind = K.RESOLVE_QUESTION_REVIEW_REQUIRED
            elif q.state == Q.READY_FOR_ALLOCATION:
                kind = (
                    K.NO_ACTION if report.ready else K.RESOLVE_QUESTION_REVIEW_REQUIRED
                )
            elif q.state in {
                Q.RESEARCH_APPROVED,
                Q.HANDOFF_IN_PROGRESS,
                Q.READY_FOR_IMPLEMENTATION,
                Q.IMPLEMENTATION_IN_PROGRESS,
                Q.AWAITING_IMPLEMENTATION_REVIEW,
                Q.REVISION_REQUIRED,
            } and any(b.code in _RESEARCH_BLOCKERS for b in report.blockers):
                kind = K.RESOLVE_QUESTION_REVIEW_REQUIRED
            else:
                kind = _QUESTION_ACTIONS[q.state]
            if kind != K.NO_ACTION:
                actions.append(make_action(kind, snapshot, qid))
        if not actions:
            actions.append(
                make_action(
                    K.NO_ACTION,
                    snapshot,
                    reason="Required questions ready; explicit workflow reconciliation is required",
                )
            )
    else:
        kind = _ROUND_ACTIONS[round_.state]
        actions.append(
            make_action(
                kind,
                snapshot,
                reason=(
                    "Internal allocation approved; manual website submission is external"
                    if round_.state == R.ALLOCATION_APPROVED
                    else None
                ),
            )
        )
    return OrchestrationPlan(
        round_number=round_.round_number,
        round_state=round_.state,
        round_revision=round_.revision,
        required_question_count=len(round_.required_question_ids),
        ready_question_count=sum(r.ready for r in readiness.per_question),
        allocation_unlocked=readiness.ready and round_.state in ALLOCATION_STATES,
        actions=tuple(actions),
        readiness=readiness,
    )
