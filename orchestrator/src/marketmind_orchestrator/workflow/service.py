"""Explicit deterministic commands. Approval entry points are for trusted human UI.

This is a domain boundary, not authentication: future runtime must keep approval
methods away from agent tools and authenticate participant actions itself.
"""

from collections.abc import Callable, Iterable
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import sqlite3
from uuid import uuid5, NAMESPACE_URL
from pydantic import TypeAdapter
from marketmind_orchestrator.config import Settings
from marketmind_orchestrator.orchestrator.storage import open_storage
from . import repository as db
from .errors import (
    WorkflowError,
    InvalidTransitionError,
    VersionMismatchError,
    ApprovalError,
    ReadinessError,
    WorkflowConflictError,
    IdempotencyConflictError,
)
from .schemas import (
    RoundWorkflow,
    QuestionWorkflow,
    ApprovalRecord,
    WorkflowEvent,
    Token,
    Reason,
    Revision,
    RoundNumber,
    QuestionReadinessReport,
    RoundReadinessReport,
    WorkflowSnapshot,
)
from .states import (
    QuestionWorkflowState as Q,
    RoundWorkflowState as R,
    ApprovalType as A,
    ApprovalStatus as S,
    WorkflowEventType as E,
)
from .transitions import (
    require_question_transition,
    require_round_transition,
    ALLOCATION_STATES,
)
from .readiness import has_approval, question_readiness, round_readiness

# Event-specific guards supplement the pure legal edges.
_QUESTION_COMMANDS = {
    E.QUESTION_RESEARCH_STARTED: ({Q.NOT_STARTED}, Q.RESEARCHING),
    E.RESEARCH_READY_FOR_APPROVAL: ({Q.RESEARCHING}, Q.AWAITING_RESEARCH_APPROVAL),
    E.RESEARCH_APPROVED: ({Q.AWAITING_RESEARCH_APPROVAL}, Q.RESEARCH_APPROVED),
    E.RESEARCH_CONTINUED: ({Q.AWAITING_RESEARCH_APPROVAL}, Q.RESEARCHING),
    E.HANDOFF_STARTED: ({Q.RESEARCH_APPROVED}, Q.HANDOFF_IN_PROGRESS),
    E.HANDOFF_READY: ({Q.HANDOFF_IN_PROGRESS}, Q.READY_FOR_IMPLEMENTATION),
    E.HANDOFF_NOT_READY: ({Q.HANDOFF_IN_PROGRESS}, Q.RESEARCHING),
    E.IMPLEMENTATION_STARTED: (
        {Q.READY_FOR_IMPLEMENTATION},
        Q.IMPLEMENTATION_IN_PROGRESS,
    ),
    E.IMPLEMENTATION_COMPLETED: (
        {Q.IMPLEMENTATION_IN_PROGRESS},
        Q.AWAITING_IMPLEMENTATION_REVIEW,
    ),
    E.IMPLEMENTATION_FAILED: (
        {Q.IMPLEMENTATION_IN_PROGRESS},
        Q.READY_FOR_IMPLEMENTATION,
    ),
    E.IMPLEMENTATION_APPROVED: (
        {Q.AWAITING_IMPLEMENTATION_REVIEW},
        Q.READY_FOR_ALLOCATION,
    ),
    E.IMPLEMENTATION_REVISION_REQUESTED: (
        {Q.AWAITING_IMPLEMENTATION_REVIEW},
        Q.REVISION_REQUIRED,
    ),
    E.IMPLEMENTATION_REVISION_READY: (
        {Q.REVISION_REQUIRED},
        Q.READY_FOR_IMPLEMENTATION,
    ),
    E.RESEARCH_INVALIDATED: (set(Q) - {Q.NOT_STARTED}, Q.RESEARCHING),
    E.IMPLEMENTATION_INVALIDATED: (
        {
            Q.READY_FOR_IMPLEMENTATION,
            Q.IMPLEMENTATION_IN_PROGRESS,
            Q.AWAITING_IMPLEMENTATION_REVIEW,
            Q.REVISION_REQUIRED,
            Q.READY_FOR_ALLOCATION,
        },
        Q.REVISION_REQUIRED,
    ),
}
_ROUND_COMMANDS = {
    E.TRIAGE_STARTED: ({R.CREATED}, R.TRIAGE_IN_PROGRESS),
    E.TRIAGE_COMPLETED: ({R.TRIAGE_IN_PROGRESS}, R.QUESTIONS_ACTIVE),
    E.ALLOCATION_STARTED: ({R.ALLOCATION_READY}, R.ALLOCATION_IN_PROGRESS),
    E.ALLOCATION_READY_FOR_APPROVAL: (
        {R.ALLOCATION_IN_PROGRESS},
        R.AWAITING_ALLOCATION_APPROVAL,
    ),
    E.ALLOCATION_APPROVED: ({R.AWAITING_ALLOCATION_APPROVAL}, R.ALLOCATION_APPROVED),
    E.ALLOCATION_REJECTED: ({R.AWAITING_ALLOCATION_APPROVAL}, R.ALLOCATION_READY),
    E.ALLOCATION_INVALIDATED: (set(ALLOCATION_STATES), R.ALLOCATION_READY),
}
_VERSION_COMMANDS = {
    E.RESEARCH_READY_FOR_APPROVAL,
    E.RESEARCH_APPROVED,
    E.IMPLEMENTATION_COMPLETED,
    E.IMPLEMENTATION_APPROVED,
    E.TRIAGE_COMPLETED,
    E.ALLOCATION_READY_FOR_APPROVAL,
    E.ALLOCATION_APPROVED,
}
_REASON_COMMANDS = {
    E.RESEARCH_CONTINUED,
    E.HANDOFF_NOT_READY,
    E.IMPLEMENTATION_FAILED,
    E.IMPLEMENTATION_REVISION_REQUESTED,
    E.RESEARCH_INVALIDATED,
    E.IMPLEMENTATION_INVALIDATED,
    E.ALLOCATION_REJECTED,
    E.ALLOCATION_INVALIDATED,
}


class WorkflowService:
    """File-backed SQLite service; connections are short-lived per operation.

    Constructor explicitly initializes schema. Reads use consistent snapshots;
    commands acquire BEGIN IMMEDIATE before duplicate/revision checks. Duplicate
    delivery returns the current scoped record without applying any mutation.
    """

    def __init__(
        self, settings: Settings, *, clock: Callable[[], datetime] | None = None
    ):
        self.settings = settings
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        with self._connection(write=True) as connection:
            db.initialize(connection)

    @contextmanager
    def _connection(self, *, write=False):
        with open_storage(self.settings) as connection:
            connection.row_factory = sqlite3.Row
            connection.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield connection

    def _now(self):
        now = self._clock()
        if now.tzinfo is None or now.utcoffset() is None:
            raise WorkflowError("Workflow clock must return a timezone-aware datetime")
        return now.astimezone(timezone.utc)

    def get_round(self, round_number: int) -> RoundWorkflow:
        with self._connection() as c:
            return db.get_round(c, round_number)

    def get_question(self, round_number: int, question_id: str) -> QuestionWorkflow:
        with self._connection() as c:
            return db.get_question(c, round_number, question_id)

    def get_approvals(self, round_number: int) -> tuple[ApprovalRecord, ...]:
        with self._connection() as c:
            db.get_round(c, round_number)
            return db.get_approvals(c, round_number)

    def get_events(self, round_number: int) -> tuple[WorkflowEvent, ...]:
        with self._connection() as c:
            db.get_round(c, round_number)
            return db.get_events(c, round_number)

    def get_question_readiness(
        self, round_number: int, question_id: str
    ) -> QuestionReadinessReport:
        with self._connection() as c:
            return question_readiness(
                db.get_question(c, round_number, question_id),
                db.get_approvals(c, round_number),
            )

    def get_round_readiness(self, round_number: int) -> RoundReadinessReport:
        with self._connection() as c:
            return self._readiness(c, db.get_round(c, round_number))

    def get_snapshot(self, round_number: int) -> WorkflowSnapshot:
        """Read the round, its questions and readiness in one SQLite snapshot."""
        with self._connection() as c:
            round_ = db.get_round(c, round_number)
            questions = db.get_questions(c, round_number)
            readiness = round_readiness(
                round_, questions, db.get_approvals(c, round_number)
            )
            return WorkflowSnapshot(
                round_workflow=round_,
                questions=tuple(questions[qid] for qid in sorted(questions)),
                readiness=readiness,
            )

    @staticmethod
    def _readiness(c, round_):
        return round_readiness(
            round_,
            db.get_questions(c, round_.round_number),
            db.get_approvals(c, round_.round_number),
        )

    @staticmethod
    def _check_revision(record, expected):
        if expected is not None and record.revision != expected:
            raise WorkflowConflictError(
                f"Stale revision {expected}; current revision is {record.revision}"
            )

    @staticmethod
    def _require_state(record, sources, command):
        if record.state not in sources:
            raise InvalidTransitionError(
                f"{command} is not allowed from {record.state}"
            )

    @staticmethod
    def _require_version(actual, supplied):
        if actual is None or actual != supplied:
            raise VersionMismatchError(
                f"Approval version {supplied!r} does not match current {actual!r}"
            )

    @staticmethod
    def _require_research(c, q):
        if not has_approval(
            db.get_approvals(c, q.round_number),
            A.RESEARCH,
            q.round_number,
            q.question_id,
            q.current_research_version,
        ):
            raise ApprovalError(
                "Current research requires an active exact-version human approval"
            )

    @staticmethod
    def _approve(
        c,
        kind,
        round_number,
        question_id,
        version,
        now,
        event_id,
        actor="HUMAN_PARTICIPANT",
    ):
        if any(
            a.status == S.ACTIVE
            and a.approval_type == kind
            and a.question_id == question_id
            for a in db.get_approvals(c, round_number)
        ):
            raise ApprovalError("An active approval already exists for this scope")
        db.insert_record(
            c,
            "approvals",
            ApprovalRecord(
                approval_id=str(
                    uuid5(NAMESPACE_URL, "marketmind-approval:" + event_id)
                ),
                approval_type=kind,
                status=S.ACTIVE,
                round_number=round_number,
                question_id=question_id,
                subject_version=version,
                actor=actor,
                approved_at=now,
                source_event_id=event_id,
            ),
        )

    def _reconcile(self, c, round_, now, event_id, reason):
        ready = self._readiness(c, round_).ready
        target = round_.state
        if target == R.QUESTIONS_ACTIVE and ready:
            target = R.ALLOCATION_READY
        elif target in ALLOCATION_STATES and not ready:
            target = R.QUESTIONS_ACTIVE
            db.invalidate(
                c, round_.round_number, None, (A.ALLOCATION,), reason, now, event_id
            )
            round_ = round_.model_copy(update={"allocation_version": None})
        if target != round_.state:
            require_round_transition(round_.state, target)
        return round_.model_copy(update={"state": target})

    def _command(
        self,
        command,
        round_number,
        *,
        event_id,
        question_id=None,
        version=None,
        reason=None,
        expected_revision=None,
        required_question_ids=None,
        approval_actor="HUMAN_PARTICIPANT",
        delegation=None,
    ):
        # Only bounded identifiers/reasons are accepted; no arbitrary output/chat payload.
        round_number = TypeAdapter(RoundNumber).validate_python(round_number)
        event_id = TypeAdapter(Token).validate_python(event_id)
        if question_id is not None:
            question_id = TypeAdapter(Token).validate_python(question_id)
        if expected_revision is not None:
            expected_revision = TypeAdapter(Revision).validate_python(expected_revision)
        if command in _VERSION_COMMANDS:
            version = TypeAdapter(Token).validate_python(version)
        if command in _REASON_COMMANDS:
            reason = TypeAdapter(Reason).validate_python(reason)
        if required_question_ids is not None:
            if isinstance(required_question_ids, (str, bytes)):
                raise WorkflowError(
                    "Required question IDs must be a nonempty collection"
                )
            required_question_ids = tuple(
                TypeAdapter(Token).validate_python(q) for q in required_question_ids
            )
            if not required_question_ids or len(set(required_question_ids)) != len(
                required_question_ids
            ):
                raise WorkflowError("Required question IDs must be nonempty and unique")
            required_question_ids = tuple(sorted(required_question_ids))
        if approval_actor != "HUMAN_PARTICIPANT":
            if (
                command != E.IMPLEMENTATION_APPROVED
                or approval_actor != "AI_SUPERVISOR"
                or not delegation
            ):
                raise ApprovalError(
                    "Only explicitly delegated implementation review may use AI provenance"
                )
            delegation = TypeAdapter(Token).validate_python(delegation)
        fingerprint = hashlib.sha256(
            json.dumps(
                {
                    "command": command.value,
                    "round_number": round_number,
                    "question_id": question_id,
                    "version": version,
                    "reason": reason,
                    "expected_revision": expected_revision,
                    "required_question_ids": required_question_ids,
                    **(
                        {"approval_actor": approval_actor, "delegation": delegation}
                        if approval_actor != "HUMAN_PARTICIPANT"
                        else {}
                    ),
                },
                sort_keys=True,
                separators=(",", ":"),
            ).encode()
        ).hexdigest()
        with self._connection(write=True) as c:
            previous = c.execute(
                "SELECT command_fingerprint FROM workflow_events WHERE event_id=?",
                (event_id,),
            ).fetchone()
            if previous is not None:
                if previous["command_fingerprint"] != fingerprint:
                    raise IdempotencyConflictError(
                        "Event ID already used for different command contents"
                    )
                return (
                    db.get_question(c, round_number, question_id)
                    if question_id is not None
                    else db.get_round(c, round_number)
                )
            now = self._now()
            before_q = after_q = None
            if command == E.ROUND_CREATED:
                if c.execute(
                    "SELECT 1 FROM round_workflows WHERE round_number=?",
                    (round_number,),
                ).fetchone():
                    raise WorkflowConflictError(f"Round {round_number} already exists")
                before_r = None
                after_r = RoundWorkflow(
                    round_number=round_number,
                    state=R.CREATED,
                    required_question_ids=required_question_ids,
                    revision=0,
                    created_at=now,
                    updated_at=now,
                )
                db.insert_record(c, "round_workflows", after_r)
            else:
                before_r = db.get_round(c, round_number)
                if question_id is not None:
                    before_q = db.get_question(c, round_number, question_id)
                    if (
                        question_id not in before_r.required_question_ids
                        or before_r.state in {R.CREATED, R.TRIAGE_IN_PROGRESS}
                    ):
                        raise WorkflowError(
                            "Question is outside the active authoritative round scope"
                        )
                    self._check_revision(before_q, expected_revision)
                    after_q = self._question_command(
                        c,
                        command,
                        before_q,
                        version,
                        reason,
                        now,
                        event_id,
                        approval_actor,
                    )
                    db.save_question(c, after_q)
                    after_r = self._reconcile(
                        c,
                        before_r,
                        now,
                        event_id,
                        reason or f"{command.value}: question readiness changed",
                    )
                else:
                    self._check_revision(before_r, expected_revision)
                    after_r = self._round_command(
                        c, command, before_r, version, reason, now, event_id
                    )
                # Round revision covers question dependency changes as well as round transitions.
                after_r = after_r.model_copy(
                    update={"revision": before_r.revision + 1, "updated_at": now}
                )
                db.save_round(c, after_r)
            audit_version = version
            if audit_version is None and before_q is not None:
                if command in {
                    E.RESEARCH_INVALIDATED,
                    E.RESEARCH_CONTINUED,
                    E.HANDOFF_NOT_READY,
                }:
                    audit_version = before_q.current_research_version
                elif command in {
                    E.IMPLEMENTATION_INVALIDATED,
                    E.IMPLEMENTATION_REVISION_REQUESTED,
                }:
                    audit_version = before_q.current_implementation_version
            if (
                audit_version is None
                and before_r is not None
                and command in {E.ALLOCATION_INVALIDATED, E.ALLOCATION_REJECTED}
            ):
                audit_version = before_r.allocation_version
            audit_reason = reason
            if command == E.ROUND_RECONCILED:
                audit_reason = "Required-question readiness reconciled"
            db.insert_record(
                c,
                "workflow_events",
                WorkflowEvent(
                    sequence=0,
                    event_id=event_id,
                    event_type=command,
                    round_number=round_number,
                    question_id=question_id,
                    from_state=before_q.state if before_q else None,
                    to_state=after_q.state if after_q else None,
                    round_from_state=before_r.state if before_r else None,
                    round_to_state=after_r.state,
                    subject_version=audit_version,
                    reason=audit_reason,
                    occurred_at=now,
                    command_fingerprint=fingerprint,
                ),
            )
            return after_q if after_q is not None else after_r

    def _question_command(
        self,
        c,
        command,
        q,
        version,
        reason,
        now,
        event_id,
        approval_actor="HUMAN_PARTICIPANT",
    ):
        sources, target = _QUESTION_COMMANDS[command]
        self._require_state(q, sources, command)
        if q.state != target:
            require_question_transition(q.state, target)
        changes = {}
        if command in {
            E.HANDOFF_STARTED,
            E.HANDOFF_READY,
            E.IMPLEMENTATION_STARTED,
            E.IMPLEMENTATION_COMPLETED,
            E.IMPLEMENTATION_FAILED,
            E.IMPLEMENTATION_APPROVED,
            E.IMPLEMENTATION_REVISION_REQUESTED,
            E.IMPLEMENTATION_REVISION_READY,
            E.IMPLEMENTATION_INVALIDATED,
        }:
            self._require_research(c, q)
        if command == E.RESEARCH_READY_FOR_APPROVAL:
            # Only legal in research; approved work must first be explicitly reopened.
            db.invalidate(
                c,
                q.round_number,
                q.question_id,
                (A.RESEARCH, A.IMPLEMENTATION),
                "Research snapshot replaced for review",
                now,
                event_id,
            )
            changes.update(
                current_research_version=version, current_implementation_version=None
            )
        elif command == E.RESEARCH_APPROVED:
            self._require_version(q.current_research_version, version)
            self._approve(
                c, A.RESEARCH, q.round_number, q.question_id, version, now, event_id
            )
        elif command in {
            E.RESEARCH_INVALIDATED,
            E.HANDOFF_NOT_READY,
            E.RESEARCH_CONTINUED,
        }:
            db.invalidate(
                c,
                q.round_number,
                q.question_id,
                (A.RESEARCH, A.IMPLEMENTATION),
                reason,
                now,
                event_id,
            )
            changes["current_implementation_version"] = None
        elif command in {
            E.IMPLEMENTATION_INVALIDATED,
            E.IMPLEMENTATION_REVISION_REQUESTED,
        }:
            db.invalidate(
                c,
                q.round_number,
                q.question_id,
                (A.IMPLEMENTATION,),
                reason,
                now,
                event_id,
            )
        elif command == E.IMPLEMENTATION_COMPLETED:
            db.invalidate(
                c,
                q.round_number,
                q.question_id,
                (A.IMPLEMENTATION,),
                "Implementation artifact replaced for review",
                now,
                event_id,
            )
            changes["current_implementation_version"] = version
        elif command == E.IMPLEMENTATION_APPROVED:
            self._require_version(q.current_implementation_version, version)
            self._approve(
                c,
                A.IMPLEMENTATION,
                q.round_number,
                q.question_id,
                version,
                now,
                event_id,
                actor=approval_actor,
            )
        elif command in {
            E.IMPLEMENTATION_STARTED,
            E.IMPLEMENTATION_REVISION_READY,
            E.IMPLEMENTATION_FAILED,
        }:
            changes["current_implementation_version"] = None
        return q.model_copy(
            update={
                **changes,
                "state": target,
                "revision": q.revision + 1,
                "updated_at": now,
            }
        )

    def _round_command(self, c, command, r, version, reason, now, event_id):
        if command == E.ROUND_RECONCILED:
            return self._reconcile(
                c, r, now, event_id, "Required-question readiness reconciled"
            )
        sources, target = _ROUND_COMMANDS[command]
        self._require_state(r, sources, command)
        if r.state != target:
            require_round_transition(r.state, target)
        changes = {}
        if command == E.TRIAGE_COMPLETED:
            changes["triage_version"] = version
            for qid in r.required_question_ids:
                db.insert_record(
                    c,
                    "question_workflows",
                    QuestionWorkflow(
                        round_number=r.round_number,
                        question_id=qid,
                        state=Q.NOT_STARTED,
                        revision=0,
                        created_at=now,
                        updated_at=now,
                    ),
                )
        elif command in {
            E.ALLOCATION_STARTED,
            E.ALLOCATION_READY_FOR_APPROVAL,
            E.ALLOCATION_APPROVED,
        }:
            if not self._readiness(c, r).ready:
                raise ReadinessError(
                    "Every required question must be currently approved and ready"
                )
            if command == E.ALLOCATION_READY_FOR_APPROVAL:
                db.invalidate(
                    c,
                    r.round_number,
                    None,
                    (A.ALLOCATION,),
                    "Allocation proposal replaced",
                    now,
                    event_id,
                )
                changes["allocation_version"] = version
            elif command == E.ALLOCATION_APPROVED:
                self._require_version(r.allocation_version, version)
                self._approve(
                    c, A.ALLOCATION, r.round_number, None, version, now, event_id
                )
            else:
                changes["allocation_version"] = None
        elif command in {E.ALLOCATION_INVALIDATED, E.ALLOCATION_REJECTED}:
            db.invalidate(
                c, r.round_number, None, (A.ALLOCATION,), reason, now, event_id
            )
            changes["allocation_version"] = None
            if not self._readiness(c, r).ready:
                target = R.QUESTIONS_ACTIVE
        return r.model_copy(update={**changes, "state": target})

    def create_round(
        self, round_number: int, required_question_ids: Iterable[str], *, event_id: str
    ) -> RoundWorkflow:
        return self._command(
            E.ROUND_CREATED,
            round_number,
            required_question_ids=required_question_ids,
            event_id=event_id,
        )

    def start_research(
        self,
        round_number: int,
        question_id: str,
        *,
        event_id: str,
        expected_revision: int | None = None,
    ) -> QuestionWorkflow:
        """Apply the QUESTION_RESEARCH_STARTED domain command."""
        return self._command(
            E.QUESTION_RESEARCH_STARTED,
            round_number,
            question_id=question_id,
            event_id=event_id,
            expected_revision=expected_revision,
        )

    def mark_research_ready(
        self,
        round_number: int,
        question_id: str,
        version: str,
        *,
        event_id: str,
        expected_revision: int | None = None,
    ) -> QuestionWorkflow:
        """Apply the RESEARCH_READY_FOR_APPROVAL domain command."""
        return self._command(
            E.RESEARCH_READY_FOR_APPROVAL,
            round_number,
            question_id=question_id,
            version=version,
            event_id=event_id,
            expected_revision=expected_revision,
        )

    def approve_research(
        self,
        round_number: int,
        question_id: str,
        version: str,
        *,
        event_id: str,
        expected_revision: int | None = None,
    ) -> QuestionWorkflow:
        """Record an explicit human participant approval of the exact version."""
        return self._command(
            E.RESEARCH_APPROVED,
            round_number,
            question_id=question_id,
            version=version,
            event_id=event_id,
            expected_revision=expected_revision,
        )

    def continue_research(
        self,
        round_number: int,
        question_id: str,
        reason: str,
        *,
        event_id: str,
        expected_revision: int | None = None,
    ) -> QuestionWorkflow:
        """Apply the RESEARCH_CONTINUED domain command."""
        return self._command(
            E.RESEARCH_CONTINUED,
            round_number,
            question_id=question_id,
            reason=reason,
            event_id=event_id,
            expected_revision=expected_revision,
        )

    def start_handoff(
        self,
        round_number: int,
        question_id: str,
        *,
        event_id: str,
        expected_revision: int | None = None,
    ) -> QuestionWorkflow:
        """Apply the HANDOFF_STARTED domain command."""
        return self._command(
            E.HANDOFF_STARTED,
            round_number,
            question_id=question_id,
            event_id=event_id,
            expected_revision=expected_revision,
        )

    def mark_handoff_ready(
        self,
        round_number: int,
        question_id: str,
        *,
        event_id: str,
        expected_revision: int | None = None,
    ) -> QuestionWorkflow:
        """Apply the HANDOFF_READY domain command."""
        return self._command(
            E.HANDOFF_READY,
            round_number,
            question_id=question_id,
            event_id=event_id,
            expected_revision=expected_revision,
        )

    def mark_handoff_not_ready(
        self,
        round_number: int,
        question_id: str,
        reason: str,
        *,
        event_id: str,
        expected_revision: int | None = None,
    ) -> QuestionWorkflow:
        """Apply the HANDOFF_NOT_READY domain command."""
        return self._command(
            E.HANDOFF_NOT_READY,
            round_number,
            question_id=question_id,
            reason=reason,
            event_id=event_id,
            expected_revision=expected_revision,
        )

    def start_implementation(
        self,
        round_number: int,
        question_id: str,
        *,
        event_id: str,
        expected_revision: int | None = None,
    ) -> QuestionWorkflow:
        """Apply the IMPLEMENTATION_STARTED domain command."""
        return self._command(
            E.IMPLEMENTATION_STARTED,
            round_number,
            question_id=question_id,
            event_id=event_id,
            expected_revision=expected_revision,
        )

    def complete_implementation(
        self,
        round_number: int,
        question_id: str,
        version: str,
        *,
        event_id: str,
        expected_revision: int | None = None,
    ) -> QuestionWorkflow:
        """Apply the IMPLEMENTATION_COMPLETED domain command."""
        return self._command(
            E.IMPLEMENTATION_COMPLETED,
            round_number,
            question_id=question_id,
            version=version,
            event_id=event_id,
            expected_revision=expected_revision,
        )

    def record_implementation_failure(
        self,
        round_number: int,
        question_id: str,
        reason: str,
        *,
        event_id: str,
        expected_revision: int | None = None,
    ) -> QuestionWorkflow:
        """Apply the IMPLEMENTATION_FAILED domain command."""
        return self._command(
            E.IMPLEMENTATION_FAILED,
            round_number,
            question_id=question_id,
            reason=reason,
            event_id=event_id,
            expected_revision=expected_revision,
        )

    def approve_implementation(
        self,
        round_number: int,
        question_id: str,
        version: str,
        *,
        event_id: str,
        expected_revision: int | None = None,
    ) -> QuestionWorkflow:
        """Record an explicit human participant approval of the exact version."""
        return self._command(
            E.IMPLEMENTATION_APPROVED,
            round_number,
            question_id=question_id,
            version=version,
            event_id=event_id,
            expected_revision=expected_revision,
        )

    def approve_implementation_by_supervisor(
        self,
        round_number,
        question_id,
        version,
        *,
        delegation,
        event_id,
        expected_revision=None,
    ):
        """Trusted coordinator only; exact artifact QA under a human delegation.

        Not an agent tool or human approval. Research/allocation cannot use it.
        """
        return self._command(
            E.IMPLEMENTATION_APPROVED,
            round_number,
            question_id=question_id,
            version=version,
            event_id=event_id,
            expected_revision=expected_revision,
            approval_actor="AI_SUPERVISOR",
            delegation=delegation,
        )

    def request_implementation_revision(
        self,
        round_number: int,
        question_id: str,
        reason: str,
        *,
        event_id: str,
        expected_revision: int | None = None,
    ) -> QuestionWorkflow:
        """Apply the IMPLEMENTATION_REVISION_REQUESTED domain command."""
        return self._command(
            E.IMPLEMENTATION_REVISION_REQUESTED,
            round_number,
            question_id=question_id,
            reason=reason,
            event_id=event_id,
            expected_revision=expected_revision,
        )

    def prepare_implementation_revision(
        self,
        round_number: int,
        question_id: str,
        *,
        event_id: str,
        expected_revision: int | None = None,
    ) -> QuestionWorkflow:
        """Apply the IMPLEMENTATION_REVISION_READY domain command."""
        return self._command(
            E.IMPLEMENTATION_REVISION_READY,
            round_number,
            question_id=question_id,
            event_id=event_id,
            expected_revision=expected_revision,
        )

    def invalidate_research(
        self,
        round_number: int,
        question_id: str,
        reason: str,
        *,
        event_id: str,
        expected_revision: int | None = None,
    ) -> QuestionWorkflow:
        """Apply the RESEARCH_INVALIDATED domain command."""
        return self._command(
            E.RESEARCH_INVALIDATED,
            round_number,
            question_id=question_id,
            reason=reason,
            event_id=event_id,
            expected_revision=expected_revision,
        )

    def invalidate_implementation(
        self,
        round_number: int,
        question_id: str,
        reason: str,
        *,
        event_id: str,
        expected_revision: int | None = None,
    ) -> QuestionWorkflow:
        """Apply the IMPLEMENTATION_INVALIDATED domain command."""
        return self._command(
            E.IMPLEMENTATION_INVALIDATED,
            round_number,
            question_id=question_id,
            reason=reason,
            event_id=event_id,
            expected_revision=expected_revision,
        )

    def start_triage(
        self, round_number: int, *, event_id: str, expected_revision: int | None = None
    ) -> RoundWorkflow:
        """Apply the TRIAGE_STARTED domain command."""
        return self._command(
            E.TRIAGE_STARTED,
            round_number,
            event_id=event_id,
            expected_revision=expected_revision,
        )

    def complete_triage(
        self,
        round_number: int,
        version: str,
        *,
        event_id: str,
        expected_revision: int | None = None,
    ) -> RoundWorkflow:
        """Apply the TRIAGE_COMPLETED domain command."""
        return self._command(
            E.TRIAGE_COMPLETED,
            round_number,
            version=version,
            event_id=event_id,
            expected_revision=expected_revision,
        )

    def start_allocation(
        self, round_number: int, *, event_id: str, expected_revision: int | None = None
    ) -> RoundWorkflow:
        """Apply the ALLOCATION_STARTED domain command."""
        return self._command(
            E.ALLOCATION_STARTED,
            round_number,
            event_id=event_id,
            expected_revision=expected_revision,
        )

    def mark_allocation_ready(
        self,
        round_number: int,
        version: str,
        *,
        event_id: str,
        expected_revision: int | None = None,
    ) -> RoundWorkflow:
        """Apply the ALLOCATION_READY_FOR_APPROVAL domain command."""
        return self._command(
            E.ALLOCATION_READY_FOR_APPROVAL,
            round_number,
            version=version,
            event_id=event_id,
            expected_revision=expected_revision,
        )

    def approve_allocation(
        self,
        round_number: int,
        version: str,
        *,
        event_id: str,
        expected_revision: int | None = None,
    ) -> RoundWorkflow:
        """Record an explicit human participant approval of the exact version."""
        return self._command(
            E.ALLOCATION_APPROVED,
            round_number,
            version=version,
            event_id=event_id,
            expected_revision=expected_revision,
        )

    def reject_allocation(
        self,
        round_number: int,
        reason: str,
        *,
        event_id: str,
        expected_revision: int | None = None,
    ) -> RoundWorkflow:
        """Apply the ALLOCATION_REJECTED domain command."""
        return self._command(
            E.ALLOCATION_REJECTED,
            round_number,
            reason=reason,
            event_id=event_id,
            expected_revision=expected_revision,
        )

    def invalidate_allocation(
        self,
        round_number: int,
        reason: str,
        *,
        event_id: str,
        expected_revision: int | None = None,
    ) -> RoundWorkflow:
        """Apply the ALLOCATION_INVALIDATED domain command."""
        return self._command(
            E.ALLOCATION_INVALIDATED,
            round_number,
            reason=reason,
            event_id=event_id,
            expected_revision=expected_revision,
        )

    def reconcile_round(
        self, round_number: int, *, event_id: str, expected_revision: int | None = None
    ) -> RoundWorkflow:
        """Apply the ROUND_RECONCILED domain command."""
        return self._command(
            E.ROUND_RECONCILED,
            round_number,
            event_id=event_id,
            expected_revision=expected_revision,
        )
