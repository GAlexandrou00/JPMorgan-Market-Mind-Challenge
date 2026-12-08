"""Deterministic process authority, recovery and failure checks; temp SQLite only."""

from datetime import datetime, timezone, timedelta
from itertools import count
import sqlite3
import pytest
from pydantic import ValidationError
from marketmind_orchestrator.config import Settings
from marketmind_orchestrator.orchestrator.storage import open_storage
from marketmind_orchestrator.workflow import WorkflowService
from marketmind_orchestrator.workflow import repository as db
from marketmind_orchestrator.workflow.states import (
    QuestionWorkflowState as Q,
    RoundWorkflowState as R,
    ApprovalType as A,
    ApprovalStatus as S,
)
from marketmind_orchestrator.workflow.errors import (
    WorkflowError,
    InvalidTransitionError,
    VersionMismatchError,
    ApprovalError,
    ReadinessError,
    WorkflowConflictError,
    IdempotencyConflictError,
    WorkflowNotFoundError,
)
from marketmind_orchestrator.workflow.schemas import BlockerCode as B
from marketmind_orchestrator.workflow.readiness import (
    question_readiness,
    round_readiness,
)
from marketmind_orchestrator.workflow.transitions import (
    QUESTION_TRANSITIONS,
    ROUND_TRANSITIONS,
    require_question_transition,
    require_round_transition,
    can_transition_question,
    can_transition_round,
)


@pytest.fixture
def service(tmp_path):
    return WorkflowService(
        Settings(state_db=tmp_path / "nested/workflow.sqlite3"),
        clock=lambda: datetime(2026, 10, 5, 12, tzinfo=timezone.utc),
    )


@pytest.fixture
def eid():
    numbers = count()
    return lambda: f"event-{next(numbers)}"


def active_round(s, eid, ids=("Q01",)):
    s.create_round(1, ids, event_id=eid())
    s.start_triage(1, event_id=eid())
    s.complete_triage(1, "T1", event_id=eid())


def research_approved(s, eid, q="Q01", version="R1"):
    s.start_research(1, q, event_id=eid())
    s.mark_research_ready(1, q, version, event_id=eid())
    s.approve_research(1, q, version, event_id=eid())


def implementation_started(s, eid, q="Q01"):
    research_approved(s, eid, q)
    s.start_handoff(1, q, event_id=eid())
    s.mark_handoff_ready(1, q, event_id=eid())
    s.start_implementation(1, q, event_id=eid())


def question_ready(s, eid, q="Q01"):
    implementation_started(s, eid, q)
    s.complete_implementation(1, q, "I1", event_id=eid())
    return s.approve_implementation(1, q, "I1", event_id=eid())


def allocation_approved(s, eid):
    s.start_allocation(1, event_id=eid())
    s.mark_allocation_ready(1, "A1", event_id=eid())
    return s.approve_allocation(1, "A1", event_id=eid())


# Expected edges are specified independently of the implementation map.
EXPECTED_QUESTION_EDGES = {
    (Q.NOT_STARTED, Q.RESEARCHING),
    (Q.RESEARCHING, Q.AWAITING_RESEARCH_APPROVAL),
    (Q.AWAITING_RESEARCH_APPROVAL, Q.RESEARCH_APPROVED),
    (Q.AWAITING_RESEARCH_APPROVAL, Q.RESEARCHING),
    (Q.RESEARCH_APPROVED, Q.HANDOFF_IN_PROGRESS),
    (Q.RESEARCH_APPROVED, Q.RESEARCHING),
    (Q.HANDOFF_IN_PROGRESS, Q.READY_FOR_IMPLEMENTATION),
    (Q.HANDOFF_IN_PROGRESS, Q.RESEARCHING),
    (Q.READY_FOR_IMPLEMENTATION, Q.IMPLEMENTATION_IN_PROGRESS),
    (Q.READY_FOR_IMPLEMENTATION, Q.RESEARCHING),
    (Q.READY_FOR_IMPLEMENTATION, Q.REVISION_REQUIRED),
    (Q.IMPLEMENTATION_IN_PROGRESS, Q.AWAITING_IMPLEMENTATION_REVIEW),
    (Q.IMPLEMENTATION_IN_PROGRESS, Q.READY_FOR_IMPLEMENTATION),
    (Q.IMPLEMENTATION_IN_PROGRESS, Q.RESEARCHING),
    (Q.IMPLEMENTATION_IN_PROGRESS, Q.REVISION_REQUIRED),
    (Q.AWAITING_IMPLEMENTATION_REVIEW, Q.READY_FOR_ALLOCATION),
    (Q.AWAITING_IMPLEMENTATION_REVIEW, Q.REVISION_REQUIRED),
    (Q.AWAITING_IMPLEMENTATION_REVIEW, Q.RESEARCHING),
    (Q.REVISION_REQUIRED, Q.READY_FOR_IMPLEMENTATION),
    (Q.REVISION_REQUIRED, Q.RESEARCHING),
    (Q.READY_FOR_ALLOCATION, Q.RESEARCHING),
    (Q.READY_FOR_ALLOCATION, Q.REVISION_REQUIRED),
}
EXPECTED_ROUND_EDGES = {
    (R.CREATED, R.TRIAGE_IN_PROGRESS),
    (R.TRIAGE_IN_PROGRESS, R.QUESTIONS_ACTIVE),
    (R.QUESTIONS_ACTIVE, R.ALLOCATION_READY),
    (R.ALLOCATION_READY, R.ALLOCATION_IN_PROGRESS),
    (R.ALLOCATION_IN_PROGRESS, R.AWAITING_ALLOCATION_APPROVAL),
    (R.AWAITING_ALLOCATION_APPROVAL, R.ALLOCATION_APPROVED),
    (R.ALLOCATION_IN_PROGRESS, R.ALLOCATION_READY),
    (R.AWAITING_ALLOCATION_APPROVAL, R.ALLOCATION_READY),
    (R.ALLOCATION_APPROVED, R.ALLOCATION_READY),
    (R.ALLOCATION_READY, R.QUESTIONS_ACTIVE),
    (R.ALLOCATION_IN_PROGRESS, R.QUESTIONS_ACTIVE),
    (R.AWAITING_ALLOCATION_APPROVAL, R.QUESTIONS_ACTIVE),
    (R.ALLOCATION_APPROVED, R.QUESTIONS_ACTIVE),
}


@pytest.mark.parametrize("source,target", sorted(EXPECTED_QUESTION_EDGES))
def test_every_question_edge(source, target):
    assert can_transition_question(source, target)
    require_question_transition(source, target)


@pytest.mark.parametrize("source,target", sorted(EXPECTED_ROUND_EDGES))
def test_every_round_edge(source, target):
    assert can_transition_round(source, target)
    require_round_transition(source, target)


@pytest.mark.parametrize(
    "source,target",
    [
        (Q.NOT_STARTED, Q.READY_FOR_ALLOCATION),
        (Q.RESEARCHING, Q.IMPLEMENTATION_IN_PROGRESS),
        (Q.AWAITING_RESEARCH_APPROVAL, Q.READY_FOR_ALLOCATION),
        (Q.READY_FOR_IMPLEMENTATION, Q.READY_FOR_ALLOCATION),
        (Q.READY_FOR_ALLOCATION, Q.NOT_STARTED),
    ],
)
def test_forbidden_question_shortcuts(source, target):
    assert not can_transition_question(source, target)
    with pytest.raises(InvalidTransitionError):
        require_question_transition(source, target)


@pytest.mark.parametrize(
    "source,target",
    [(R.CREATED, R.ALLOCATION_READY), (R.QUESTIONS_ACTIVE, R.ALLOCATION_APPROVED)],
)
def test_forbidden_round_shortcuts(source, target):
    assert not can_transition_round(source, target)
    with pytest.raises(InvalidTransitionError):
        require_round_transition(source, target)


def test_research_approval_exact_version_persisted_and_explicit(service, eid):
    active_round(service, eid)
    with pytest.raises(InvalidTransitionError):
        service.approve_research(1, "Q01", "R1", event_id=eid())
    service.start_research(1, "Q01", event_id=eid())
    service.mark_research_ready(1, "Q01", "R1", event_id=eid())
    assert service.get_approvals(1) == ()
    with pytest.raises(VersionMismatchError):
        service.approve_research(1, "Q01", "R0", event_id=eid())
    event_id = eid()
    q = service.approve_research(1, "Q01", "R1", event_id=event_id)
    assert q.state == Q.RESEARCH_APPROVED
    (approval,) = service.get_approvals(1)
    assert (
        approval.approval_type,
        approval.subject_version,
        approval.source_event_id,
        approval.actor,
    ) == (A.RESEARCH, "R1", event_id, "HUMAN_PARTICIPANT")
    assert service.get_events(1)[-1].event_id == event_id
    assert not service.get_question_readiness(1, "Q01").ready


def test_continuation_requires_new_review_without_approval(service, eid):
    active_round(service, eid)
    service.start_research(1, "Q01", event_id=eid())
    service.mark_research_ready(1, "Q01", "R1", event_id=eid())
    service.continue_research(1, "Q01", "Need another source", event_id=eid())
    service.mark_research_ready(1, "Q01", "R2", event_id=eid())
    with pytest.raises(VersionMismatchError):
        service.approve_research(1, "Q01", "R1", event_id=eid())
    assert service.get_approvals(1) == ()


def test_implementation_review_separate_gate_and_stale_version(service, eid):
    active_round(service, eid)
    with pytest.raises(InvalidTransitionError):
        service.approve_implementation(1, "Q01", "I1", event_id=eid())
    implementation_started(service, eid)
    service.complete_implementation(1, "Q01", "I1", event_id=eid())
    assert not service.get_question_readiness(1, "Q01").ready
    assert service.get_round(1).state == R.QUESTIONS_ACTIVE
    with pytest.raises(VersionMismatchError):
        service.approve_implementation(1, "Q01", "I0", event_id=eid())
    q = service.approve_implementation(1, "Q01", "I1", event_id=eid())
    assert q.state == Q.READY_FOR_ALLOCATION
    assert service.get_question_readiness(1, "Q01").ready
    assert service.get_round(1).state == R.ALLOCATION_READY
    assert {a.approval_type for a in service.get_approvals(1)} == {
        A.RESEARCH,
        A.IMPLEMENTATION,
    }


@pytest.mark.parametrize(
    "command",
    [
        "start_handoff",
        "mark_handoff_ready",
        "start_implementation",
        "complete_implementation",
        "record_implementation_failure",
        "approve_implementation",
        "prepare_implementation_revision",
    ],
)
def test_downstream_commands_require_current_research_approval(service, eid, command):
    active_round(service, eid)
    research_approved(service, eid)
    if command != "start_handoff":
        service.start_handoff(1, "Q01", event_id=eid())
    if command not in {"start_handoff", "mark_handoff_ready"}:
        service.mark_handoff_ready(1, "Q01", event_id=eid())
    if command in {
        "complete_implementation",
        "record_implementation_failure",
        "approve_implementation",
        "prepare_implementation_revision",
    }:
        service.start_implementation(1, "Q01", event_id=eid())
    if command in {"approve_implementation", "prepare_implementation_revision"}:
        service.complete_implementation(1, "Q01", "I1", event_id=eid())
    if command == "prepare_implementation_revision":
        service.request_implementation_revision(1, "Q01", "Fix code", event_id=eid())
    # Simulate stale active approval imported/corrupted outside the domain boundary.
    with open_storage(service.settings) as c:
        c.execute(
            "UPDATE approvals SET subject_version='R0' WHERE approval_type='RESEARCH'"
        )
    extra = (
        ("I1",)
        if command in {"complete_implementation", "approve_implementation"}
        else ("Technical failure",)
        if command == "record_implementation_failure"
        else ()
    )
    before = service.get_question(1, "Q01")
    with pytest.raises(ApprovalError):
        getattr(service, command)(1, "Q01", *extra, event_id=eid())
    assert service.get_question(1, "Q01") == before


@pytest.mark.parametrize("kind", ["research", "implementation", "allocation"])
def test_invalidation_cascade_and_history(service, eid, kind):
    active_round(service, eid)
    question_ready(service, eid)
    allocation_approved(service, eid)
    event_id = eid()
    args = (
        (1, "Material new evidence")
        if kind == "allocation"
        else (1, "Q01", "Material new evidence")
    )
    getattr(service, "invalidate_" + kind)(*args, event_id=event_id)
    approvals = service.get_approvals(1)
    assert len(approvals) == 3
    statuses = {a.approval_type: a.status for a in approvals}
    assert statuses[A.ALLOCATION] == S.INVALIDATED
    assert statuses[A.RESEARCH] == (S.INVALIDATED if kind == "research" else S.ACTIVE)
    assert statuses[A.IMPLEMENTATION] == (
        S.ACTIVE if kind == "allocation" else S.INVALIDATED
    )
    for a in approvals:
        if a.status == S.INVALIDATED:
            assert a.invalidation_reason == "Material new evidence"
            assert a.invalidated_at is not None and a.invalidation_event_id == event_id
    assert service.get_round(1).state == (
        R.ALLOCATION_READY if kind == "allocation" else R.QUESTIONS_ACTIVE
    )
    assert (
        service.get_question(1, "Q01").state
        == {
            "research": Q.RESEARCHING,
            "implementation": Q.REVISION_REQUIRED,
            "allocation": Q.READY_FOR_ALLOCATION,
        }[kind]
    )
    assert service.get_question_readiness(1, "Q01").ready == (kind == "allocation")
    event = service.get_events(1)[-1]
    assert event.round_from_state == R.ALLOCATION_APPROVED
    assert event.round_to_state == service.get_round(1).state


def test_handoff_gaps_reopen_and_invalidate_research(service, eid):
    active_round(service, eid)
    research_approved(service, eid)
    service.start_handoff(1, "Q01", event_id=eid())
    service.mark_handoff_not_ready(
        1, "Q01", "Undefined evaluation target", event_id=eid()
    )
    assert service.get_question(1, "Q01").state == Q.RESEARCHING
    assert service.get_approvals(1)[0].status == S.INVALIDATED


def test_technical_retry_preserves_research_and_requires_completion_review(
    service, eid
):
    active_round(service, eid)
    implementation_started(service, eid)
    service.record_implementation_failure(
        1, "Q01", "Worker interrupted", event_id=eid()
    )
    assert service.get_question(1, "Q01").state == Q.READY_FOR_IMPLEMENTATION
    assert service.get_approvals(1)[0].status == S.ACTIVE
    service.start_implementation(1, "Q01", event_id=eid())
    service.complete_implementation(1, "Q01", "I2", event_id=eid())
    service.request_implementation_revision(
        1, "Q01", "Fix evaluation output", event_id=eid()
    )
    service.prepare_implementation_revision(1, "Q01", event_id=eid())
    service.start_implementation(1, "Q01", event_id=eid())
    service.complete_implementation(1, "Q01", "I3", event_id=eid())
    with pytest.raises(VersionMismatchError):
        service.approve_implementation(1, "Q01", "I2", event_id=eid())
    service.approve_implementation(1, "Q01", "I3", event_id=eid())
    assert service.get_question_readiness(1, "Q01").ready


def test_material_research_revision_renewed_approvals_preserve_history(service, eid):
    active_round(service, eid)
    question_ready(service, eid)
    service.invalidate_research(1, "Q01", "Changed methodology", event_id=eid())
    service.mark_research_ready(1, "Q01", "R2", event_id=eid())
    with pytest.raises(VersionMismatchError):
        service.approve_research(1, "Q01", "R1", event_id=eid())
    service.approve_research(1, "Q01", "R2", event_id=eid())
    service.start_handoff(1, "Q01", event_id=eid())
    service.mark_handoff_ready(1, "Q01", event_id=eid())
    service.start_implementation(1, "Q01", event_id=eid())
    service.complete_implementation(1, "Q01", "I2", event_id=eid())
    service.approve_implementation(1, "Q01", "I2", event_id=eid())
    approvals = service.get_approvals(1)
    assert len(approvals) == 4
    assert sum(a.status == S.ACTIVE for a in approvals) == 2
    assert service.get_question_readiness(1, "Q01").ready


@pytest.mark.parametrize("size", [1, 3, 10])
def test_configured_fanin_and_fallback(service, eid, size):
    ids = tuple(f"Q{i:02}" for i in range(1, size + 1))
    active_round(service, eid, ids)
    for qid in ids:
        question_ready(service, eid, qid)
    assert service.get_round(1).state == R.ALLOCATION_READY
    assert service.get_round_readiness(1).ready
    service.invalidate_implementation(1, ids[-1], "Code defect", event_id=eid())
    assert service.get_round(1).state == R.QUESTIONS_ACTIVE
    report = service.get_round_readiness(1)
    assert not report.ready and report.blockers[0].question_id == ids[-1]


def test_independent_question_progression(service, eid):
    active_round(service, eid, ("Q01", "Q02", "Q03"))
    question_ready(service, eid, "Q01")
    service.start_research(1, "Q02", event_id=eid())
    implementation_started(service, eid, "Q03")
    assert [service.get_question(1, q).state for q in ("Q01", "Q02", "Q03")] == [
        Q.READY_FOR_ALLOCATION,
        Q.RESEARCHING,
        Q.IMPLEMENTATION_IN_PROGRESS,
    ]
    assert service.get_round(1).state == R.QUESTIONS_ACTIVE
    with pytest.raises(InvalidTransitionError):
        service.start_allocation(1, event_id=eid())


def test_allocation_exact_version_gate_rejection_and_approval(service, eid):
    active_round(service, eid)
    question_ready(service, eid)
    with pytest.raises(InvalidTransitionError):
        service.approve_allocation(1, "A1", event_id=eid())
    service.start_allocation(1, event_id=eid())
    service.mark_allocation_ready(1, "A1", event_id=eid())
    assert service.get_round(1).allocation_version == "A1"
    with pytest.raises(VersionMismatchError):
        service.approve_allocation(1, "A0", event_id=eid())
    service.reject_allocation(1, "Compare another proposal", event_id=eid())
    assert service.get_round(1).state == R.ALLOCATION_READY
    service.start_allocation(1, event_id=eid())
    service.mark_allocation_ready(1, "A2", event_id=eid())
    with pytest.raises(VersionMismatchError):
        service.approve_allocation(1, "A1", event_id=eid())
    r = service.approve_allocation(1, "A2", event_id=eid())
    assert r.state == R.ALLOCATION_APPROVED
    assert "SUBMITTED" not in R.__members__


@pytest.mark.parametrize("stage", ["ready", "in_progress", "awaiting", "approved"])
def test_every_allocation_stage_falls_back(service, eid, stage):
    active_round(service, eid)
    question_ready(service, eid)
    if stage != "ready":
        service.start_allocation(1, event_id=eid())
    if stage in {"awaiting", "approved"}:
        service.mark_allocation_ready(1, "A1", event_id=eid())
    if stage == "approved":
        service.approve_allocation(1, "A1", event_id=eid())
    service.invalidate_research(1, "Q01", "Stale assumptions", event_id=eid())
    assert service.get_round(1).state == R.QUESTIONS_ACTIVE
    assert service.get_round(1).allocation_version is None


@pytest.mark.parametrize(
    "command",
    [
        "approve_research",
        "complete_implementation",
        "approve_implementation",
        "approve_allocation",
    ],
)
def test_duplicate_delivery_is_noop_even_with_old_revision(service, eid, command):
    active_round(service, eid)
    if command == "approve_research":
        service.start_research(1, "Q01", event_id=eid())
        service.mark_research_ready(1, "Q01", "R1", event_id=eid())
        args = (1, "Q01", "R1")
    elif command in {"complete_implementation", "approve_implementation"}:
        implementation_started(service, eid)
        if command == "approve_implementation":
            service.complete_implementation(1, "Q01", "I1", event_id=eid())
        args = (1, "Q01", "I1")
    else:
        question_ready(service, eid)
        service.start_allocation(1, event_id=eid())
        service.mark_allocation_ready(1, "A1", event_id=eid())
        args = (1, "A1")
    record = (
        service.get_round(1)
        if command == "approve_allocation"
        else service.get_question(1, "Q01")
    )
    event_id = eid()
    first = getattr(service, command)(
        *args, event_id=event_id, expected_revision=record.revision
    )
    approvals = service.get_approvals(1)
    events = service.get_events(1)
    round_ = service.get_round(1)
    second = getattr(service, command)(
        *args, event_id=event_id, expected_revision=record.revision
    )
    assert second == first
    assert (service.get_approvals(1), service.get_events(1), service.get_round(1)) == (
        approvals,
        events,
        round_,
    )
    fresh = WorkflowService(service.settings)
    assert (
        getattr(fresh, command)(
            *args, event_id=event_id, expected_revision=record.revision
        )
        == first
    )


def test_conflicting_event_reuse_rejected_globally(service, eid):
    active_round(service, eid, ("Q01", "Q02"))
    event_id = eid()
    service.start_research(1, "Q01", event_id=event_id)
    with pytest.raises(IdempotencyConflictError):
        service.start_research(1, "Q02", event_id=event_id)
    service.mark_research_ready(1, "Q01", "R1", event_id=eid())
    approval_event = eid()
    service.approve_research(1, "Q01", "R1", event_id=approval_event)
    with pytest.raises(IdempotencyConflictError):
        service.approve_research(1, "Q01", "R2", event_id=approval_event)
    with pytest.raises(IdempotencyConflictError):
        service.start_handoff(1, "Q01", event_id=approval_event)


def test_question_and_round_optimistic_revisions(service, eid):
    active_round(service, eid)
    old = service.get_question(1, "Q01")
    newer = service.start_research(
        1, "Q01", event_id=eid(), expected_revision=old.revision
    )
    assert newer.revision == old.revision + 1
    with pytest.raises(WorkflowConflictError):
        service.mark_research_ready(
            1, "Q01", "R1", event_id=eid(), expected_revision=old.revision
        )
    assert service.get_question(1, "Q01") == newer
    service.mark_research_ready(1, "Q01", "R1", event_id=eid())
    service.approve_research(1, "Q01", "R1", event_id=eid())
    service.start_handoff(1, "Q01", event_id=eid())
    service.mark_handoff_ready(1, "Q01", event_id=eid())
    service.start_implementation(1, "Q01", event_id=eid())
    service.complete_implementation(1, "Q01", "I1", event_id=eid())
    old_round = service.get_round(1)
    service.approve_implementation(1, "Q01", "I1", event_id=eid())
    assert service.get_round(1).revision == old_round.revision + 1
    with pytest.raises(WorkflowConflictError):
        service.start_allocation(
            1, event_id=eid(), expected_revision=old_round.revision
        )
    assert service.get_round(1).state == R.ALLOCATION_READY


@pytest.mark.parametrize("operation", ["approve", "invalidate"])
def test_event_failure_rolls_back_approval_state_and_round(service, eid, operation):
    active_round(service, eid)
    implementation_started(service, eid)
    service.complete_implementation(1, "Q01", "I1", event_id=eid())
    if operation == "invalidate":
        service.approve_implementation(1, "Q01", "I1", event_id=eid())
        allocation_approved(service, eid)
    before = (
        service.get_question(1, "Q01"),
        service.get_round(1),
        service.get_approvals(1),
        service.get_events(1),
    )
    with open_storage(service.settings) as c:
        c.execute(
            "CREATE TRIGGER injected_failure BEFORE INSERT ON workflow_events BEGIN SELECT RAISE(ABORT, 'injected event failure'); END"
        )
    event_id = eid()
    with pytest.raises(sqlite3.IntegrityError):
        if operation == "approve":
            service.approve_implementation(1, "Q01", "I1", event_id=event_id)
        else:
            service.invalidate_research(1, "Q01", "Material change", event_id=event_id)
    assert (
        service.get_question(1, "Q01"),
        service.get_round(1),
        service.get_approvals(1),
        service.get_events(1),
    ) == before
    with open_storage(service.settings) as c:
        c.execute("DROP TRIGGER injected_failure")
    if operation == "approve":
        service.approve_implementation(1, "Q01", "I1", event_id=event_id)
    else:
        service.invalidate_research(1, "Q01", "Material change", event_id=event_id)


def test_restart_preserves_states_approvals_and_events(service, eid):
    active_round(service, eid, ("Q01", "Q02"))
    question_ready(service, eid, "Q01")
    service.start_research(1, "Q02", event_id=eid())
    expected = (
        service.get_round(1),
        service.get_question(1, "Q01"),
        service.get_approvals(1),
        service.get_events(1),
    )
    reopened = WorkflowService(service.settings)
    assert (
        reopened.get_round(1),
        reopened.get_question(1, "Q01"),
        reopened.get_approvals(1),
        reopened.get_events(1),
    ) == expected


def test_schema_version_initialization_and_unsupported_version(service):
    with open_storage(service.settings) as c:
        assert c.execute("PRAGMA user_version").fetchone() == (db.SCHEMA_VERSION,)
        assert {
            "round_workflows",
            "question_workflows",
            "approvals",
            "workflow_events",
        } <= {
            r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
    WorkflowService(service.settings)
    with open_storage(service.settings) as c:
        c.execute("PRAGMA user_version=999")
    with pytest.raises(WorkflowError, match="Unsupported"):
        WorkflowService(service.settings)


def test_audit_and_approval_history_protected(service, eid):
    active_round(service, eid)
    research_approved(service, eid)
    for sql in [
        "DELETE FROM workflow_events",
        "UPDATE workflow_events SET reason='changed'",
        "DELETE FROM approvals",
    ]:
        with pytest.raises(sqlite3.IntegrityError):
            with open_storage(service.settings) as c:
                c.execute(sql)


def test_readiness_blockers_and_stale_approval(service, eid):
    active_round(service, eid)
    report = service.get_question_readiness(1, "Q01")
    assert {b.code for b in report.blockers} == {
        B.WRONG_STATE,
        B.MISSING_RESEARCH_VERSION,
        B.MISSING_RESEARCH_APPROVAL,
        B.MISSING_IMPLEMENTATION_VERSION,
        B.MISSING_IMPLEMENTATION_APPROVAL,
    }
    question_ready(service, eid)
    q = service.get_question(1, "Q01")
    approvals = service.get_approvals(1)
    stale = q.model_copy(
        update={
            "current_research_version": "R2",
            "current_implementation_version": "I2",
        }
    )
    codes = {b.code for b in question_readiness(stale, approvals).blockers}
    assert codes == {B.STALE_RESEARCH_APPROVAL, B.STALE_IMPLEMENTATION_APPROVAL}
    assert not question_readiness(q, ()).ready
    assert not question_readiness(
        q.model_copy(update={"state": Q.RESEARCHING}), approvals
    ).ready
    r = service.get_round(1)
    missing = round_readiness(r, {}, approvals)
    assert missing.blockers[0].code == B.MISSING_REQUIRED_QUESTION
    assert missing.per_question[0].question_id == "Q01"


def test_missing_question_persistence_and_explicit_reconciliation(service, eid):
    active_round(service, eid, ("Q01", "Q02"))
    question_ready(service, eid, "Q01")
    with open_storage(service.settings) as c:
        c.execute("DELETE FROM question_workflows WHERE question_id='Q02'")
    report = service.get_round_readiness(1)
    assert not report.ready
    assert report.blockers[0].code == B.MISSING_REQUIRED_QUESTION
    assert service.reconcile_round(1, event_id=eid()).state == R.QUESTIONS_ACTIVE
    with pytest.raises(WorkflowNotFoundError):
        service.get_question(1, "Q02")


def test_ready_looking_state_is_insufficient_for_allocation(service, eid):
    active_round(service, eid)
    question_ready(service, eid)
    with open_storage(service.settings) as c:
        c.execute(
            "UPDATE approvals SET subject_version='old' WHERE approval_type='IMPLEMENTATION'"
        )
    assert not service.get_round_readiness(1).ready
    with pytest.raises(ReadinessError):
        service.start_allocation(1, event_id=eid())
    assert service.reconcile_round(1, event_id=eid()).state == R.QUESTIONS_ACTIVE


@pytest.mark.parametrize("ids", [(), ("Q01", "Q01"), "Q01", (" ",)])
def test_invalid_required_question_sets_rejected(service, eid, ids):
    with pytest.raises((WorkflowError, ValidationError)):
        service.create_round(1, ids, event_id=eid())
    with pytest.raises(WorkflowNotFoundError):
        service.get_round(1)


@pytest.mark.parametrize("value", ["", " ", None])
def test_versions_and_reasons_cannot_be_empty(service, eid, value):
    active_round(service, eid)
    service.start_research(1, "Q01", event_id=eid())
    with pytest.raises(ValidationError):
        service.mark_research_ready(1, "Q01", value, event_id=eid())
    with pytest.raises(ValidationError):
        service.invalidate_research(1, "Q01", value, event_id=eid())


def test_utc_clock_and_naive_clock_rejected(service, eid):
    local = datetime(2026, 10, 5, 14, tzinfo=timezone(timedelta(hours=2)))
    s = WorkflowService(service.settings, clock=lambda: local)
    r = s.create_round(1, ("Q01",), event_id=eid())
    assert r.created_at == datetime(2026, 10, 5, 12, tzinfo=timezone.utc)
    assert service.get_events(1)[0].occurred_at.utcoffset() == timedelta(0)
    bad = WorkflowService(service.settings, clock=lambda: datetime(2026, 10, 5))
    with pytest.raises(WorkflowError, match="timezone-aware"):
        bad.create_round(2, ("Q01",), event_id=eid())
    with pytest.raises(WorkflowNotFoundError):
        service.get_round(2)


def test_workflow_does_not_own_forecasts_chat_or_jobs(service):
    prohibited = {
        "forecast_value",
        "p_bullseye",
        "p_partial",
        "stake",
        "confidence_slider",
        "messages",
        "research_notes",
        "job_id",
    }
    with open_storage(service.settings) as c:
        for table in (
            "round_workflows",
            "question_workflows",
            "approvals",
            "workflow_events",
        ):
            assert not prohibited & {
                row[1] for row in c.execute(f"PRAGMA table_info({table})")
            }
    assert not hasattr(service, "set_state") and not hasattr(service, "create_approval")


def test_concurrent_services_cannot_overwrite_same_revision(service, eid):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    active_round(service, eid)
    barrier = Barrier(2)
    event_ids = (eid(), eid())

    def start(event_id):
        peer = WorkflowService(service.settings)
        barrier.wait(timeout=5)
        try:
            return peer.start_research(1, "Q01", event_id=event_id, expected_revision=0)
        except WorkflowConflictError as exc:
            return exc

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(start, event_ids))
    assert sum(isinstance(r, WorkflowConflictError) for r in results) == 1
    assert service.get_question(1, "Q01").revision == 1
    assert len(service.get_events(1)) == 4


def test_schema_initialization_failure_rolls_back_ddl(service, tmp_path):
    settings = Settings(state_db=tmp_path / "conflict.sqlite3")
    with open_storage(settings) as c:
        c.execute("CREATE TABLE approvals (placeholder TEXT)")
    with pytest.raises(WorkflowError, match="initialize"):
        WorkflowService(settings)
    with open_storage(settings) as c:
        assert c.execute("PRAGMA user_version").fetchone() == (0,)
        assert {
            r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")
        } == {"approvals"}


@pytest.mark.parametrize(
    "change",
    [
        {"current_research_version": None},
        {"current_implementation_version": None},
        {"state": Q.AWAITING_IMPLEMENTATION_REVIEW},
    ],
)
def test_each_readiness_requirement_is_necessary(service, eid, change):
    active_round(service, eid)
    question_ready(service, eid)
    q = service.get_question(1, "Q01").model_copy(update=change)
    assert not question_readiness(q, service.get_approvals(1)).ready


def test_agent_construction_has_no_workflow_approval_authority(service, eid):
    from marketmind_orchestrator.agents import AGENT_SPECS
    from marketmind_orchestrator.agents import (
        build_round_director_agent,
        build_question_research_agent,
        build_handoff_agent,
        build_allocation_agent,
    )

    active_round(service, eid)
    before = service.get_events(1)
    for build in (
        build_round_director_agent,
        build_question_research_agent,
        build_handoff_agent,
        build_allocation_agent,
    ):
        agent = build()
        assert agent.tools == [] and agent.handoffs == []
    assert len(AGENT_SPECS) == 4
    assert service.get_events(1) == before
    assert service.get_approvals(1) == ()


def test_workflow_import_and_commands_need_no_agent_runtime(tmp_path):
    import os, subprocess, sys

    # Isolated import forbids SDK/model usage, networking and storage side effects.
    code = """
import builtins, sqlite3, socket
from pathlib import Path
original_import=builtins.__import__
def guarded_import(name,*args,**kwargs):
    if name == 'agents' or name == 'openai' or name.startswith(('agents.','openai.')):
        raise AssertionError('Workflow imported an analytical runtime')
    return original_import(name,*args,**kwargs)
def denied(*args,**kwargs):
    raise AssertionError('Import side effect')
builtins.__import__=guarded_import
sqlite3.connect=denied
socket.create_connection=denied
Path.mkdir=denied
import marketmind_orchestrator.workflow
"""
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    env.pop("OPENAI_API_KEY", None)
    result = subprocess.run(
        [sys.executable, "-c", code],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr


def test_reconciliation_invalidates_stale_allocation_with_explanatory_audit(
    service, eid
):
    active_round(service, eid)
    question_ready(service, eid)
    allocation_approved(service, eid)
    with open_storage(service.settings) as c:
        c.execute(
            "UPDATE approvals SET subject_version='R0' WHERE approval_type='RESEARCH'"
        )
    service.reconcile_round(1, event_id=eid())
    assert service.get_round(1).state == R.QUESTIONS_ACTIVE
    allocation = next(
        a for a in service.get_approvals(1) if a.approval_type == A.ALLOCATION
    )
    assert allocation.status == S.INVALIDATED
    assert service.get_events(1)[-1].reason == "Required-question readiness reconciled"


def test_transition_tables_allow_only_declared_edges():
    assert {
        (a, b) for a, targets in QUESTION_TRANSITIONS.items() for b in targets
    } == EXPECTED_QUESTION_EDGES
    assert {
        (a, b) for a, targets in ROUND_TRANSITIONS.items() for b in targets
    } == EXPECTED_ROUND_EDGES
    for source in Q:
        for target in Q:
            assert can_transition_question(source, target) == (
                (source, target) in EXPECTED_QUESTION_EDGES
            )
    for source in R:
        for target in R:
            assert can_transition_round(source, target) == (
                (source, target) in EXPECTED_ROUND_EDGES
            )


def test_ready_implementation_revision_requires_new_approval_only(service, eid):
    active_round(service, eid)
    question_ready(service, eid)
    research = next(
        a for a in service.get_approvals(1) if a.approval_type == A.RESEARCH
    )
    service.invalidate_implementation(1, "Q01", "Incorrect artifact", event_id=eid())
    service.prepare_implementation_revision(1, "Q01", event_id=eid())
    service.start_implementation(1, "Q01", event_id=eid())
    service.complete_implementation(1, "Q01", "I2", event_id=eid())
    assert not service.get_question_readiness(1, "Q01").ready
    with pytest.raises(VersionMismatchError):
        service.approve_implementation(1, "Q01", "I1", event_id=eid())
    service.approve_implementation(1, "Q01", "I2", event_id=eid())
    assert service.get_round(1).state == R.ALLOCATION_READY
    assert service.get_question_readiness(1, "Q01").ready
    assert research in service.get_approvals(1)
    assert len(service.get_approvals(1)) == 3
