"""Control-plane routing and contracts, using only temporary persisted workflow."""

from dataclasses import replace
from itertools import count
import socket
import pytest
from pydantic import ValidationError
from marketmind_orchestrator.config import Settings
from marketmind_orchestrator.agents import AGENT_SPECS
from marketmind_orchestrator.agents.common import AgentRole, ToolCapability
from marketmind_orchestrator.agents.outputs import (
    RoundTriageOutput,
    QuestionBrief,
    ImplementationHandoffOutput,
    AllocationOutput,
    HandoffReadiness as H,
    OfficialForecastWriteMode as F,
    AllocationWriteMode as W,
    AllocationReadiness as L,
    QuestionAllocationDossier,
    QuestionAllocationReadiness as D,
    StakeRecommendation,
    CandidatePortfolio,
)
from marketmind_orchestrator.workflow import WorkflowService
from marketmind_orchestrator.workflow.states import (
    QuestionWorkflowState as Q,
    RoundWorkflowState as R,
    ApprovalStatus as S,
)
from marketmind_orchestrator.workflow.errors import WorkflowConflictError
from marketmind_orchestrator.orchestrator.actions import (
    ActionKind as K,
    ActionOwner as O,
    AgentExecutionRequest,
    ImplementationExecutionRequest,
    ImplementationResult,
    ImplementationResultStatus as I,
    WriteAuthorizationCeiling,
)
from marketmind_orchestrator.orchestrator.errors import (
    ResultContractError,
    StaleActionError,
    AuthorizationCeilingError,
)
from marketmind_orchestrator.orchestrator.runner import CoreOrchestrator


@pytest.fixture(autouse=True)
def forbid_external_execution(monkeypatch):
    from agents import Runner

    def forbidden(*args, **kwargs):
        raise AssertionError("No network, model or SDK execution permitted")

    for name in ("run", "run_sync", "run_streamed"):
        monkeypatch.setattr(Runner, name, forbidden)
    monkeypatch.setattr(socket, "create_connection", forbidden)
    monkeypatch.setattr(socket.socket, "connect", forbidden)


@pytest.fixture
def wf(tmp_path):
    return WorkflowService(
        Settings(
            state_db=tmp_path / "workflow.sqlite3",
            forecasting_repo=tmp_path / "unavailable-forecasting-repo",
        )
    )


@pytest.fixture
def core(wf):
    return CoreOrchestrator(wf)


@pytest.fixture
def eid():
    sequence = count()
    return lambda: f"orchestration-event-{next(sequence)}"


def action(core, kind, qid=None):
    return next(
        a
        for a in core.get_plan(1).actions
        if a.action_kind == kind and a.question_id == qid
    )


def triage_output(ids=("Q01",), round_number=1):
    return RoundTriageOutput(
        round_number=round_number,
        question_briefs=[
            QuestionBrief(
                question_id=qid,
                title="Exact target",
                exact_target_summary="Official definition",
                provisional_methodology_class="HYBRID",
                urgency="MEDIUM",
                historical_data_feasibility="UNKNOWN",
            )
            for qid in ids
        ],
    )


def active_round(wf, eid, ids=("Q01",)):
    wf.create_round(1, ids, event_id=eid())
    wf.start_triage(1, event_id=eid())
    wf.complete_triage(1, "T1", event_id=eid())


def advance(wf, eid, qid, target):
    """Follow actual domain gates, never assign states in SQL."""
    if target == Q.NOT_STARTED:
        return
    wf.start_research(1, qid, event_id=eid())
    if target == Q.RESEARCHING:
        return
    wf.mark_research_ready(1, qid, "R1", event_id=eid())
    if target == Q.AWAITING_RESEARCH_APPROVAL:
        return
    wf.approve_research(1, qid, "R1", event_id=eid())
    if target == Q.RESEARCH_APPROVED:
        return
    wf.start_handoff(1, qid, event_id=eid())
    if target == Q.HANDOFF_IN_PROGRESS:
        return
    wf.mark_handoff_ready(1, qid, event_id=eid())
    if target == Q.READY_FOR_IMPLEMENTATION:
        return
    wf.start_implementation(1, qid, event_id=eid())
    if target == Q.IMPLEMENTATION_IN_PROGRESS:
        return
    wf.complete_implementation(1, qid, "I1", event_id=eid())
    if target == Q.AWAITING_IMPLEMENTATION_REVIEW:
        return
    if target == Q.REVISION_REQUIRED:
        wf.request_implementation_revision(
            1, qid, "Implementation-only fix", event_id=eid()
        )
        return
    assert target == Q.READY_FOR_ALLOCATION
    wf.approve_implementation(1, qid, "I1", event_id=eid())


def handoff_request(wf, core, eid, qid="Q01", ids=None):
    active_round(wf, eid, ids or (qid,))
    advance(wf, eid, qid, Q.RESEARCH_APPROVED)
    return core.start_handoff(
        action(core, K.RUN_IMPLEMENTATION_HANDOFF, qid), event_id=eid()
    )


def allocation_request(wf, core, eid, ids=("Q01",)):
    active_round(wf, eid, ids)
    for qid in ids:
        advance(wf, eid, qid, Q.READY_FOR_ALLOCATION)
    return core.start_allocation(
        action(core, K.RUN_ALLOCATION_ANALYSIS), event_id=eid()
    )


def persisted(wf):
    return wf.get_snapshot(1), wf.get_approvals(1), wf.get_events(1)


@pytest.mark.parametrize(
    "state,kind,owner",
    [
        (Q.NOT_STARTED, K.BEGIN_OR_RESUME_QUESTION_RESEARCH, O.ANALYTICAL_AGENT),
        (Q.RESEARCHING, K.BEGIN_OR_RESUME_QUESTION_RESEARCH, O.ANALYTICAL_AGENT),
        (Q.AWAITING_RESEARCH_APPROVAL, K.AWAIT_RESEARCH_APPROVAL, O.HUMAN_PARTICIPANT),
        (Q.RESEARCH_APPROVED, K.RUN_IMPLEMENTATION_HANDOFF, O.ANALYTICAL_AGENT),
        (Q.HANDOFF_IN_PROGRESS, K.WAIT_FOR_HANDOFF_RESULT, O.ANALYTICAL_AGENT),
        (Q.READY_FOR_IMPLEMENTATION, K.RUN_IMPLEMENTATION, O.IMPLEMENTATION_EXECUTOR),
        (
            Q.IMPLEMENTATION_IN_PROGRESS,
            K.WAIT_FOR_IMPLEMENTATION_RESULT,
            O.IMPLEMENTATION_EXECUTOR,
        ),
        (
            Q.AWAITING_IMPLEMENTATION_REVIEW,
            K.AWAIT_IMPLEMENTATION_REVIEW,
            O.HUMAN_PARTICIPANT,
        ),
        (Q.REVISION_REQUIRED, K.AWAIT_REVISION_DIRECTION, O.HUMAN_PARTICIPANT),
        (Q.READY_FOR_ALLOCATION, None, None),
    ],
)
def test_every_question_state_maps_to_work_or_gate(wf, core, eid, state, kind, owner):
    active_round(wf, eid, ("Q01", "Q02"))
    advance(wf, eid, "Q01", state)
    matches = [a for a in core.get_plan(1).actions if a.question_id == "Q01"]
    if kind is None:
        assert matches == []
    else:
        (a,) = matches
        assert a.action_kind == kind and a.owner == owner
        assert a.requires_human_action == (
            owner == O.HUMAN_PARTICIPANT or kind == K.BEGIN_OR_RESUME_QUESTION_RESEARCH
        )


@pytest.mark.parametrize(
    "state,kind",
    [
        (R.CREATED, K.RUN_ROUND_TRIAGE),
        (R.TRIAGE_IN_PROGRESS, K.WAIT_FOR_TRIAGE_RESULT),
        (R.QUESTIONS_ACTIVE, K.BEGIN_OR_RESUME_QUESTION_RESEARCH),
        (R.ALLOCATION_READY, K.RUN_ALLOCATION_ANALYSIS),
        (R.ALLOCATION_IN_PROGRESS, K.WAIT_FOR_ALLOCATION_RESULT),
        (R.AWAITING_ALLOCATION_APPROVAL, K.AWAIT_ALLOCATION_APPROVAL),
        (R.ALLOCATION_APPROVED, K.NO_ACTION),
    ],
)
def test_every_round_state_maps_correctly(wf, core, eid, state, kind):
    wf.create_round(1, ("Q01",), event_id=eid())
    if state != R.CREATED:
        wf.start_triage(1, event_id=eid())
    if state not in {R.CREATED, R.TRIAGE_IN_PROGRESS}:
        wf.complete_triage(1, "T1", event_id=eid())
    if state in {
        R.ALLOCATION_READY,
        R.ALLOCATION_IN_PROGRESS,
        R.AWAITING_ALLOCATION_APPROVAL,
        R.ALLOCATION_APPROVED,
    }:
        advance(wf, eid, "Q01", Q.READY_FOR_ALLOCATION)
    if state in {
        R.ALLOCATION_IN_PROGRESS,
        R.AWAITING_ALLOCATION_APPROVAL,
        R.ALLOCATION_APPROVED,
    }:
        wf.start_allocation(1, event_id=eid())
    if state in {R.AWAITING_ALLOCATION_APPROVAL, R.ALLOCATION_APPROVED}:
        wf.mark_allocation_ready(1, "A1", event_id=eid())
    if state == R.ALLOCATION_APPROVED:
        wf.approve_allocation(1, "A1", event_id=eid())
    plan = core.get_plan(1)
    assert plan.round_state == state
    assert plan.actions[0].action_kind == kind
    if state == R.ALLOCATION_APPROVED:
        assert plan.actions[0].owner == O.NONE and "manual" in plan.actions[0].reason
        assert all("SUBMIT" not in a.action_kind for a in plan.actions)


def test_independent_questions_stable_order_and_summary(wf, core, eid):
    active_round(wf, eid, ("Q05", "Q04", "Q03", "Q02", "Q01"))
    for qid, state in [
        ("Q01", Q.READY_FOR_ALLOCATION),
        ("Q02", Q.RESEARCHING),
        ("Q03", Q.READY_FOR_IMPLEMENTATION),
        ("Q04", Q.AWAITING_RESEARCH_APPROVAL),
        ("Q05", Q.IMPLEMENTATION_IN_PROGRESS),
    ]:
        advance(wf, eid, qid, state)
    plan = core.get_plan(1)
    assert [(a.question_id, a.action_kind) for a in plan.actions] == [
        ("Q02", K.BEGIN_OR_RESUME_QUESTION_RESEARCH),
        ("Q03", K.RUN_IMPLEMENTATION),
        ("Q04", K.AWAIT_RESEARCH_APPROVAL),
        ("Q05", K.WAIT_FOR_IMPLEMENTATION_RESULT),
    ]
    assert plan.required_question_count == 5 and plan.ready_question_count == 1
    assert not plan.allocation_unlocked


def test_planning_is_pure_stable_and_restartable(wf, core, eid):
    active_round(wf, eid, ("Q01", "Q02", "Q03"))
    advance(wf, eid, "Q01", Q.RESEARCH_APPROVED)
    advance(wf, eid, "Q02", Q.AWAITING_RESEARCH_APPROVAL)
    before = persisted(wf)
    first = core.get_plan(1)
    assert core.get_plan(1) == first
    assert persisted(wf) == before
    fresh = CoreOrchestrator(WorkflowService(wf.settings))
    assert fresh.get_plan(1) == first
    assert persisted(wf) == before
    old_id = action(core, K.BEGIN_OR_RESUME_QUESTION_RESEARCH, "Q03").action_id
    wf.start_research(1, "Q03", event_id=eid())
    assert action(core, K.BEGIN_OR_RESUME_QUESTION_RESEARCH, "Q03").action_id != old_id


@pytest.mark.parametrize(
    "kind",
    [
        K.RUN_ROUND_TRIAGE,
        K.BEGIN_OR_RESUME_QUESTION_RESEARCH,
        K.RUN_IMPLEMENTATION_HANDOFF,
        K.RUN_ALLOCATION_ANALYSIS,
    ],
)
def test_metadata_is_canonical_without_skill_loading(wf, core, eid, kind, monkeypatch):
    from pathlib import Path

    if kind == K.RUN_ROUND_TRIAGE:
        wf.create_round(1, ("Q01",), event_id=eid())
    else:
        active_round(wf, eid)
        if kind == K.RUN_IMPLEMENTATION_HANDOFF:
            advance(wf, eid, "Q01", Q.RESEARCH_APPROVED)
        elif kind == K.RUN_ALLOCATION_ANALYSIS:
            advance(wf, eid, "Q01", Q.READY_FOR_ALLOCATION)

    def denied(*args, **kwargs):
        raise AssertionError("Planner must not load skills or repository files")

    monkeypatch.setattr(Path, "read_text", denied)
    monkeypatch.setattr(Path, "open", denied)
    a = action(
        core,
        kind,
        "Q01"
        if kind in {K.BEGIN_OR_RESUME_QUESTION_RESEARCH, K.RUN_IMPLEMENTATION_HANDOFF}
        else None,
    )
    spec = next(s for s in AGENT_SPECS if s.role == a.agent_role)
    assert a.required_skills == spec.required_skills
    assert set(a.allowed_capabilities) == spec.allowed_tool_capabilities
    assert a.expected_output_contract == (
        spec.output_type.__name__ if spec.output_type else "CONVERSATIONAL_INTERACTION"
    )


def test_research_is_interaction_not_one_shot_execution(wf, core, eid):
    active_round(wf, eid)
    a = action(core, K.BEGIN_OR_RESUME_QUESTION_RESEARCH, "Q01")
    assert a.agent_role == AgentRole.QUESTION_RESEARCH and a.requires_human_action
    with pytest.raises(ResultContractError):
        core.build_execution_request(a)
    assert wf.get_question(1, "Q01").state == Q.NOT_STARTED
    assert wf.get_approvals(1) == ()


def test_explicit_triage_start_and_typed_result(wf, core, eid):
    wf.create_round(1, ("Q02", "Q01"), event_id=eid())
    before = persisted(wf)
    assert core.get_plan(1).round_state == R.CREATED
    assert persisted(wf) == before
    request = core.start_round_triage(action(core, K.RUN_ROUND_TRIAGE), event_id=eid())
    assert request.action.workflow_state == R.TRIAGE_IN_PROGRESS
    assert request.action.workflow_revision == wf.get_round(1).revision
    assert request.question_versions == ()
    assert request.required_question_ids == ("Q01", "Q02")
    plan = core.apply_round_triage_result(
        request, triage_output(("Q01", "Q02")), triage_version="T2", event_id=eid()
    )
    assert plan.round_state == R.QUESTIONS_ACTIVE
    assert wf.get_round(1).triage_version == "T2"
    assert wf.get_approvals(1) == ()
    assert len(plan.actions) == 2


@pytest.mark.parametrize("ids", [("Q01",), ("Q01", "Q01"), ("Q01", "Q03")])
def test_triage_cannot_redefine_required_set(wf, core, eid, ids):
    wf.create_round(1, ("Q01", "Q02"), event_id=eid())
    request = core.start_round_triage(action(core, K.RUN_ROUND_TRIAGE), event_id=eid())
    before = persisted(wf)
    with pytest.raises(ResultContractError):
        core.apply_round_triage_result(
            request, triage_output(ids), triage_version="T1", event_id=eid()
        )
    assert persisted(wf) == before


@pytest.mark.parametrize("readiness", [H.READY, H.NOT_READY])
def test_handoff_result_maps_without_implementation_approval(wf, core, eid, readiness):
    request = handoff_request(wf, core, eid)
    kwargs = (
        {"implementation_spec": "Externally owned implementation specification"}
        if readiness == H.READY
        else {"blockers": ["Critical target gap"]}
    )
    result = ImplementationHandoffOutput(
        round_number=1, question_id="Q01", readiness=readiness, **kwargs
    )
    plan = core.apply_handoff_result(request, result, event_id=eid())
    assert wf.get_question(1, "Q01").state == (
        Q.READY_FOR_IMPLEMENTATION if readiness == H.READY else Q.RESEARCHING
    )
    assert plan.actions[0].action_kind == (
        K.RUN_IMPLEMENTATION
        if readiness == H.READY
        else K.BEGIN_OR_RESUME_QUESTION_RESEARCH
    )
    approvals = wf.get_approvals(1)
    assert len(approvals) == 1
    assert approvals[0].status == (S.ACTIVE if readiness == H.READY else S.INVALIDATED)
    assert all("specification" not in (e.reason or "") for e in wf.get_events(1))


@pytest.mark.parametrize(
    "mode", [F.DRAFT_FORECAST_WRITE_AUTHORIZED, F.APPROVED_REVISION_WRITE_AUTHORIZED]
)
def test_handoff_self_escalation_rejected(wf, core, eid, mode):
    request = handoff_request(wf, core, eid)
    before = persisted(wf)
    result = ImplementationHandoffOutput(
        round_number=1,
        question_id="Q01",
        readiness=H.READY,
        implementation_spec="A specification",
        official_write_mode=mode,
    )
    with pytest.raises(AuthorizationCeilingError):
        core.apply_handoff_result(request, result, event_id=eid())
    assert persisted(wf) == before


@pytest.mark.parametrize("round_number,qid", [(2, "Q06"), (1, "Q07")])
def test_wrong_handoff_target_never_redirected(wf, core, eid, round_number, qid):
    request = handoff_request(wf, core, eid, qid="Q06", ids=("Q06", "Q07"))
    before = persisted(wf)
    output = ImplementationHandoffOutput(
        round_number=round_number,
        question_id=qid,
        readiness=H.READY,
        implementation_spec="A specification",
    )
    with pytest.raises(ResultContractError):
        core.apply_handoff_result(request, output, event_id=eid())
    assert persisted(wf) == before


@pytest.mark.parametrize("stage", ["triage", "handoff", "allocation", "implementation"])
def test_stale_results_rejected_and_new_state_preserved(wf, core, eid, stage):
    if stage == "triage":
        wf.create_round(1, ("Q01",), event_id=eid())
        request = core.start_round_triage(
            action(core, K.RUN_ROUND_TRIAGE), event_id=eid()
        )
        wf.complete_triage(1, "Newer triage", event_id=eid())
        call = lambda: core.apply_round_triage_result(
            request, triage_output(), triage_version="Old triage", event_id=eid()
        )
    elif stage == "handoff":
        request = handoff_request(wf, core, eid)
        wf.invalidate_research(1, "Q01", "New evidence", event_id=eid())
        output = ImplementationHandoffOutput(
            round_number=1,
            question_id="Q01",
            readiness=H.READY,
            implementation_spec="Old spec",
        )
        call = lambda: core.apply_handoff_result(request, output, event_id=eid())
    elif stage == "allocation":
        request = allocation_request(wf, core, eid)
        wf.invalidate_implementation(
            1, "Q01", "New implementation issue", event_id=eid()
        )
        output = AllocationOutput(round_number=1, readiness=L.FINAL_ALLOCATION_READY)
        call = lambda: core.apply_allocation_result(
            request, output, allocation_version="Old proposal", event_id=eid()
        )
    else:
        active_round(wf, eid)
        advance(wf, eid, "Q01", Q.READY_FOR_IMPLEMENTATION)
        request = core.start_implementation(
            action(core, K.RUN_IMPLEMENTATION, "Q01"), event_id=eid()
        )
        wf.record_implementation_failure(
            1, "Q01", "Earlier worker failed", event_id=eid()
        )
        output = ImplementationResult(
            round_number=1,
            question_id="Q01",
            status=I.COMPLETED,
            implementation_version="Old artifact",
        )
        call = lambda: core.apply_implementation_result(request, output, event_id=eid())
    before = persisted(wf)
    with pytest.raises(StaleActionError):
        call()
    assert persisted(wf) == before


def test_unrelated_question_progress_does_not_stale_handoff(wf, core, eid):
    request = handoff_request(wf, core, eid, ids=("Q01", "Q02"))
    wf.start_research(1, "Q02", event_id=eid())
    output = ImplementationHandoffOutput(
        round_number=1,
        question_id="Q01",
        readiness=H.READY,
        implementation_spec="Current spec",
    )
    core.apply_handoff_result(request, output, event_id=eid())
    assert wf.get_question(1, "Q01").state == Q.READY_FOR_IMPLEMENTATION
    assert wf.get_question(1, "Q02").state == Q.RESEARCHING


@pytest.mark.parametrize("status", [I.COMPLETED, I.FAILED])
def test_implementation_executor_boundary_and_result(wf, core, eid, status):
    active_round(wf, eid)
    advance(wf, eid, "Q01", Q.READY_FOR_IMPLEMENTATION)
    request = core.start_implementation(
        action(core, K.RUN_IMPLEMENTATION, "Q01"), event_id=eid()
    )
    assert type(request) is ImplementationExecutionRequest
    assert (
        request.action.owner == O.IMPLEMENTATION_EXECUTOR
        and request.action.agent_role is None
    )
    assert (
        request.approved_research_version == "R1"
        and request.implementation_spec_reference is None
    )
    kwargs = (
        {"implementation_version": "I2"}
        if status == I.COMPLETED
        else {"failure_reason": "Technical interruption"}
    )
    result = ImplementationResult(
        round_number=1, question_id="Q01", status=status, **kwargs
    )
    plan = core.apply_implementation_result(request, result, event_id=eid())
    assert plan.actions[0].action_kind == (
        K.AWAIT_IMPLEMENTATION_REVIEW if status == I.COMPLETED else K.RUN_IMPLEMENTATION
    )
    assert len(wf.get_approvals(1)) == 1
    assert wf.get_approvals(1)[0].status == S.ACTIVE


@pytest.mark.parametrize("size", [1, 3, 10])
def test_allocation_fanin_request_uses_approved_references(wf, core, eid, size):
    ids = tuple(f"Q{i:02}" for i in range(1, size + 1))
    request = allocation_request(wf, core, eid, ids)
    assert len(request.question_versions) == size
    assert request.required_question_ids == ids
    assert all(
        q.research_version == "R1" and q.implementation_version == "I1"
        for q in request.question_versions
    )
    assert request.authorization.allocation == W.PROPOSAL_ONLY
    assert core.get_plan(1).allocation_unlocked


def test_final_allocation_requires_external_version_then_human_gate(wf, core, eid):
    request = allocation_request(wf, core, eid)
    output = AllocationOutput(round_number=1, readiness=L.FINAL_ALLOCATION_READY)
    before = persisted(wf)
    with pytest.raises(ResultContractError):
        core.apply_allocation_result(request, output, event_id=eid())
    assert persisted(wf) == before
    plan = core.apply_allocation_result(
        request, output, allocation_version="A2", event_id=eid()
    )
    assert plan.round_state == R.AWAITING_ALLOCATION_APPROVAL
    assert plan.actions[0].action_kind == K.AWAIT_ALLOCATION_APPROVAL
    assert len(wf.get_approvals(1)) == 2
    wf.approve_allocation(
        1, "A2", event_id=eid(), expected_revision=plan.round_revision
    )
    approved = core.get_plan(1)
    assert (
        approved.round_state == R.ALLOCATION_APPROVED
        and approved.actions[0].action_kind == K.NO_ACTION
    )


@pytest.mark.parametrize(
    "readiness,kind",
    [
        (L.PROVISIONAL_WAITING_FOR_CATALYST, K.WAIT_FOR_CATALYST),
        (L.NOT_READY_COMPETITION_MECHANIC_UNRESOLVED, K.RESOLVE_COMPETITION_MECHANIC),
        (L.NOT_READY_QUESTION_UPDATE_REQUIRED, K.RESOLVE_QUESTION_REVIEW_REQUIRED),
    ],
)
def test_nonfinal_allocation_returns_transient_advice_without_approval_mutation(
    wf, core, eid, readiness, kind
):
    request = allocation_request(wf, core, eid)
    before = persisted(wf)
    plan = core.apply_allocation_result(
        request, AllocationOutput(round_number=1, readiness=readiness)
    )
    assert plan.round_state == R.ALLOCATION_IN_PROGRESS
    assert plan.advisory_actions[0].action_kind == kind
    assert plan.advisory_actions[0].requires_human_action
    assert persisted(wf) == before
    assert core.get_plan(1).advisory_actions == ()
    assert CoreOrchestrator(WorkflowService(wf.settings)).get_plan(1) == core.get_plan(
        1
    )
    with pytest.raises(ResultContractError):
        core.apply_allocation_result(
            request,
            AllocationOutput(round_number=1, readiness=readiness),
            allocation_version="A2",
            event_id=eid(),
        )
    assert persisted(wf) == before


def test_question_review_advice_identifies_typed_targets_without_invalidating(
    wf, core, eid
):
    request = allocation_request(wf, core, eid, ("Q01", "Q02", "Q03"))
    output = AllocationOutput(
        round_number=1,
        readiness=L.NOT_READY_QUESTION_UPDATE_REQUIRED,
        question_dossiers=[
            QuestionAllocationDossier(
                question_id="Q02", readiness=D.STALE_REVIEW_REQUIRED
            )
        ],
        recommended_allocation=[
            StakeRecommendation(
                question_id="Q01",
                proposed_stake=0,
                reasoning="Needs review",
                forecast_review_required=True,
            )
        ],
        candidate_portfolios=[
            CandidatePortfolio(
                name="Diagnostic",
                allocations=[
                    StakeRecommendation(
                        question_id="Q03",
                        proposed_stake=0,
                        reasoning="Needs review",
                        forecast_review_required=True,
                    )
                ],
            )
        ],
    )
    before = persisted(wf)
    plan = core.apply_allocation_result(request, output)
    assert [a.question_id for a in plan.advisory_actions] == ["Q01", "Q02", "Q03"]
    assert persisted(wf) == before and all(
        a.status == S.ACTIVE for a in wf.get_approvals(1)
    )


@pytest.mark.parametrize(
    "mode",
    [W.DRAFT_ALLOCATION_WRITE_AUTHORIZED, W.APPROVED_FINAL_ALLOCATION_WRITE_AUTHORIZED],
)
def test_allocation_self_escalation_rejected(wf, core, eid, mode):
    request = allocation_request(wf, core, eid)
    before = persisted(wf)
    output = AllocationOutput(
        round_number=1, readiness=L.FINAL_ALLOCATION_READY, write_mode=mode
    )
    with pytest.raises(AuthorizationCeilingError):
        core.apply_allocation_result(
            request, output, allocation_version="A2", event_id=eid()
        )
    assert persisted(wf) == before


@pytest.mark.parametrize("stage", ["triage", "allocation", "implementation"])
def test_other_result_round_target_checks(wf, core, eid, stage):
    if stage == "triage":
        wf.create_round(1, ("Q01",), event_id=eid())
        request = core.start_round_triage(
            action(core, K.RUN_ROUND_TRIAGE), event_id=eid()
        )
        call = lambda: core.apply_round_triage_result(
            request, triage_output(round_number=2), triage_version="T1", event_id=eid()
        )
    elif stage == "allocation":
        request = allocation_request(wf, core, eid)
        call = lambda: core.apply_allocation_result(
            request,
            AllocationOutput(round_number=2, readiness=L.FINAL_ALLOCATION_READY),
            allocation_version="A1",
            event_id=eid(),
        )
    else:
        active_round(wf, eid)
        advance(wf, eid, "Q01", Q.READY_FOR_IMPLEMENTATION)
        request = core.start_implementation(
            action(core, K.RUN_IMPLEMENTATION, "Q01"), event_id=eid()
        )
        call = lambda: core.apply_implementation_result(
            request,
            ImplementationResult(
                round_number=2,
                question_id="Q01",
                status=I.COMPLETED,
                implementation_version="I2",
            ),
            event_id=eid(),
        )
    before = persisted(wf)
    with pytest.raises(ResultContractError):
        call()
    assert persisted(wf) == before


@pytest.mark.parametrize(
    "tamper", ["skills", "capabilities", "versions", "authorization"]
)
def test_forged_requests_cannot_expand_authority(wf, core, eid, tamper):
    request = handoff_request(wf, core, eid)
    if tamper == "skills":
        request = replace(
            request, action=replace(request.action, required_skills=("invented",))
        )
    elif tamper == "capabilities":
        request = replace(
            request,
            action=replace(
                request.action, allowed_capabilities=(ToolCapability.WEB_RESEARCH,)
            ),
        )
    elif tamper == "versions":
        request = replace(request, question_versions=())
    else:
        request = replace(
            request,
            authorization=WriteAuthorizationCeiling(
                handoff=F.DRAFT_FORECAST_WRITE_AUTHORIZED
            ),
        )
    before = persisted(wf)
    with pytest.raises(ResultContractError):
        core.apply_handoff_result(
            request,
            ImplementationHandoffOutput(
                round_number=1,
                question_id="Q01",
                readiness=H.READY,
                implementation_spec="Spec",
            ),
            event_id=eid(),
        )
    assert persisted(wf) == before


def test_invalid_typed_models_are_revalidated_before_mutation(wf, core, eid):
    request = handoff_request(wf, core, eid)
    before = persisted(wf)
    invalid = ImplementationHandoffOutput(
        round_number=1, question_id="Q01", readiness=H.READY, implementation_spec="Spec"
    ).model_copy(update={"blockers": ["Contradiction"]})
    for value in (
        invalid,
        {"readiness": "READY"},
        AllocationOutput(round_number=1, readiness=L.FINAL_ALLOCATION_READY),
    ):
        with pytest.raises(ResultContractError):
            core.apply_handoff_result(request, value, event_id=eid())
    assert persisted(wf) == before


@pytest.mark.parametrize("stage", ["triage", "handoff", "allocation"])
def test_analytical_execution_failure_does_not_complete_or_reject_stage(
    wf, core, eid, stage
):
    if stage == "triage":
        wf.create_round(1, ("Q01",), event_id=eid())
        request = core.start_round_triage(
            action(core, K.RUN_ROUND_TRIAGE), event_id=eid()
        )
    elif stage == "handoff":
        request = handoff_request(wf, core, eid)
    else:
        request = allocation_request(wf, core, eid)
    before = persisted(wf)
    plan = core.report_agent_failure(request, reason="Executor unavailable")
    assert persisted(wf) == before
    assert plan.advisory_actions[0].action_id == request.action.action_id
    assert "failed" in plan.advisory_actions[0].reason
    assert core.build_execution_request(request.action) == request


def test_snapshot_is_consistent_and_has_no_side_effects(wf, eid):
    active_round(wf, eid, ("Q02", "Q01"))
    advance(wf, eid, "Q01", Q.READY_FOR_ALLOCATION)
    before = wf.get_events(1)
    snapshot = wf.get_snapshot(1)
    assert [q.question_id for q in snapshot.questions] == ["Q01", "Q02"]
    assert snapshot.readiness == wf.get_round_readiness(1)
    assert snapshot.round_workflow == wf.get_round(1)
    assert wf.get_events(1) == before


def test_result_is_rejected_if_revision_changes_during_application(
    wf, core, eid, monkeypatch
):
    request = handoff_request(wf, core, eid)
    original = wf.mark_handoff_ready

    def race(*args, **kwargs):
        wf.invalidate_research(
            1, "Q01", "Concurrent participant review", event_id=eid()
        )
        return original(*args, **kwargs)

    monkeypatch.setattr(wf, "mark_handoff_ready", race)
    output = ImplementationHandoffOutput(
        round_number=1, question_id="Q01", readiness=H.READY, implementation_spec="Spec"
    )
    with pytest.raises(WorkflowConflictError):
        core.apply_handoff_result(request, output, event_id=eid())
    assert wf.get_question(1, "Q01").state == Q.RESEARCHING
    assert wf.get_approvals(1)[0].status == S.INVALIDATED


def test_no_approval_facade_or_raw_transition_api(core):
    # Participant operations use WorkflowService directly; no analytical handler
    # has a general-purpose transition/approval surface.
    assert not hasattr(core, "set_state")
    assert not hasattr(core, "create_approval")
    assert not hasattr(core, "approve_research")
    assert not hasattr(core, "approve_implementation")
    assert not hasattr(core, "approve_allocation")


def test_restart_reconstructs_started_request_without_fake_job(wf, core, eid):
    request = handoff_request(wf, core, eid)
    reopened = CoreOrchestrator(WorkflowService(wf.settings))
    rebuilt = reopened.build_execution_request(
        action(reopened, K.WAIT_FOR_HANDOFF_RESULT, "Q01")
    )
    assert rebuilt == request
    before = persisted(wf)
    assert reopened.get_plan(1) == core.get_plan(1)
    assert persisted(wf) == before


@pytest.mark.parametrize(
    "status,kwargs",
    [
        (I.COMPLETED, {}),
        (I.COMPLETED, {"implementation_version": "I1", "failure_reason": "fail"}),
        (I.FAILED, {}),
        (I.FAILED, {"implementation_version": "I1", "failure_reason": "fail"}),
    ],
)
def test_implementation_signals_cannot_fabricate_completion(status, kwargs):
    with pytest.raises(ValidationError):
        ImplementationResult(round_number=1, question_id="Q01", status=status, **kwargs)


def test_full_one_question_control_flow_keeps_three_human_approvals(wf, core, eid):
    wf.create_round(1, ("Q01",), event_id=eid())
    triage = core.start_round_triage(action(core, K.RUN_ROUND_TRIAGE), event_id=eid())
    core.apply_round_triage_result(
        triage, triage_output(), triage_version="T1", event_id=eid()
    )
    wf.start_research(1, "Q01", event_id=eid(), expected_revision=0)
    wf.mark_research_ready(1, "Q01", "R1", event_id=eid(), expected_revision=1)
    assert action(core, K.AWAIT_RESEARCH_APPROVAL, "Q01").requires_human_action
    assert wf.get_approvals(1) == ()
    wf.approve_research(1, "Q01", "R1", event_id=eid(), expected_revision=2)
    handoff = core.start_handoff(
        action(core, K.RUN_IMPLEMENTATION_HANDOFF, "Q01"), event_id=eid()
    )
    core.apply_handoff_result(
        handoff,
        ImplementationHandoffOutput(
            round_number=1,
            question_id="Q01",
            readiness=H.READY,
            implementation_spec="Durable specification owned externally",
        ),
        event_id=eid(),
    )
    implementation = core.start_implementation(
        action(core, K.RUN_IMPLEMENTATION, "Q01"), event_id=eid()
    )
    core.apply_implementation_result(
        implementation,
        ImplementationResult(
            round_number=1,
            question_id="Q01",
            status=I.COMPLETED,
            implementation_version="I1",
        ),
        event_id=eid(),
    )
    gate = action(core, K.AWAIT_IMPLEMENTATION_REVIEW, "Q01")
    assert len(wf.get_approvals(1)) == 1
    wf.approve_implementation(
        1, "Q01", "I1", event_id=eid(), expected_revision=gate.workflow_revision
    )
    allocation = core.start_allocation(
        action(core, K.RUN_ALLOCATION_ANALYSIS), event_id=eid()
    )
    core.apply_allocation_result(
        allocation,
        AllocationOutput(round_number=1, readiness=L.FINAL_ALLOCATION_READY),
        allocation_version="A1",
        event_id=eid(),
    )
    assert len(wf.get_approvals(1)) == 2
    gate = action(core, K.AWAIT_ALLOCATION_APPROVAL)
    wf.approve_allocation(
        1, "A1", event_id=eid(), expected_revision=gate.workflow_revision
    )
    assert (
        len(wf.get_approvals(1)) == 3
        and core.get_plan(1).actions[0].action_kind == K.NO_ACTION
    )


def test_snapshot_does_not_mix_concurrent_round_and_question_changes(
    wf, eid, monkeypatch
):
    from marketmind_orchestrator.orchestrator.storage import open_storage
    from marketmind_orchestrator.workflow import repository

    active_round(wf, eid)
    with open_storage(wf.settings) as c:
        c.execute("PRAGMA journal_mode=WAL")
    peer = WorkflowService(wf.settings)
    old_round = wf.get_round(1)
    original = repository.get_questions
    changed = False

    def change_between_reads(connection, round_number):
        nonlocal changed
        if not changed:
            changed = True
            peer.start_research(1, "Q01", event_id=eid())
        return original(connection, round_number)

    monkeypatch.setattr(repository, "get_questions", change_between_reads)
    snapshot = wf.get_snapshot(1)
    assert snapshot.round_workflow == old_round
    assert snapshot.questions[0].state == Q.NOT_STARTED
    assert wf.get_question(1, "Q01").state == Q.RESEARCHING
    assert wf.get_round(1).revision == old_round.revision + 1


@pytest.mark.parametrize(
    "operation",
    ["start_round_triage", "start_handoff", "start_implementation", "start_allocation"],
)
def test_human_gates_cannot_be_started_as_executor_actions(wf, core, eid, operation):
    active_round(wf, eid)
    advance(wf, eid, "Q01", Q.AWAITING_RESEARCH_APPROVAL)
    gate = action(core, K.AWAIT_RESEARCH_APPROVAL, "Q01")
    before = persisted(wf)
    with pytest.raises(ResultContractError):
        getattr(core, operation)(gate, event_id=eid())
    assert persisted(wf) == before


def test_final_allocation_with_review_flags_is_contradictory(wf, core, eid):
    request = allocation_request(wf, core, eid)
    before = persisted(wf)
    output = AllocationOutput(
        round_number=1,
        readiness=L.FINAL_ALLOCATION_READY,
        question_dossiers=[
            QuestionAllocationDossier(
                question_id="Q01", readiness=D.READY, forecast_review_required=True
            )
        ],
    )
    with pytest.raises(ResultContractError):
        core.apply_allocation_result(
            request, output, allocation_version="A2", event_id=eid()
        )
    assert persisted(wf) == before


@pytest.mark.parametrize("ids", [("Q01", "Q01"), ("Q02",)])
def test_allocation_cannot_leak_unknown_or_duplicate_targets(wf, core, eid, ids):
    request = allocation_request(wf, core, eid)
    before = persisted(wf)
    output = AllocationOutput(
        round_number=1,
        readiness=L.NOT_READY_QUESTION_UPDATE_REQUIRED,
        question_dossiers=[
            QuestionAllocationDossier(question_id=q, readiness=D.STALE_REVIEW_REQUIRED)
            for q in ids
        ],
    )
    with pytest.raises(ResultContractError):
        core.apply_allocation_result(request, output)
    assert persisted(wf) == before


def test_duplicate_result_is_safe_stale_rejection_after_transition(wf, core, eid):
    request = handoff_request(wf, core, eid)
    output = ImplementationHandoffOutput(
        round_number=1, question_id="Q01", readiness=H.READY, implementation_spec="Spec"
    )
    event_id = eid()
    core.apply_handoff_result(request, output, event_id=event_id)
    before = persisted(wf)
    with pytest.raises(StaleActionError):
        core.apply_handoff_result(request, output, event_id=event_id)
    assert persisted(wf) == before


def test_ready_looking_state_without_matching_approval_does_not_unlock_executor(
    wf, core, eid
):
    from marketmind_orchestrator.orchestrator.storage import open_storage

    active_round(wf, eid)
    advance(wf, eid, "Q01", Q.READY_FOR_ALLOCATION)
    with open_storage(wf.settings) as c:
        c.execute(
            "UPDATE approvals SET subject_version='old' WHERE approval_type='IMPLEMENTATION'"
        )
    before = persisted(wf)
    plan = core.get_plan(1)
    assert not plan.allocation_unlocked
    assert plan.actions[0].action_kind == K.RESOLVE_QUESTION_REVIEW_REQUIRED
    assert persisted(wf) == before


def test_core_construction_does_not_touch_storage_or_configuration(wf, monkeypatch):
    def denied(*args, **kwargs):
        raise AssertionError("Constructor read process state")

    monkeypatch.setattr(wf, "get_snapshot", denied)
    assert CoreOrchestrator(wf).workflow is wf
