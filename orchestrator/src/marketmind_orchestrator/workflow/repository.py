"""Private SQL helpers. The service owns transactions and domain authority."""

import json
import sqlite3
from .errors import WorkflowError, WorkflowNotFoundError
from .schemas import RoundWorkflow, QuestionWorkflow, ApprovalRecord, WorkflowEvent
from .states import (
    QuestionWorkflowState as Q,
    RoundWorkflowState as R,
    ApprovalType as A,
    ApprovalStatus as S,
    WorkflowEventType as E,
)

SCHEMA_VERSION = 2


def _values(enum):
    return "(" + ",".join("'" + value.value + "'" for value in enum) + ")"


def initialize(connection: sqlite3.Connection) -> None:
    """Called explicitly inside an immediate transaction, never on import."""
    version = connection.execute("PRAGMA user_version").fetchone()[0]
    if version == SCHEMA_VERSION:
        return
    if version not in (0, 1):
        raise WorkflowError(
            f"Unsupported workflow schema version {version}; expected {SCHEMA_VERSION}"
        )
    # Individual execute calls retain the caller's transaction (executescript commits).
    statements = [
        f"""CREATE TABLE round_workflows (
            round_number INTEGER PRIMARY KEY CHECK(round_number > 0),
            state TEXT NOT NULL CHECK(state IN {_values(R)}),
            required_question_ids TEXT NOT NULL,
            triage_version TEXT, allocation_version TEXT,
            revision INTEGER NOT NULL CHECK(revision >= 0),
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL)""",
        f"""CREATE TABLE question_workflows (
            round_number INTEGER NOT NULL REFERENCES round_workflows(round_number),
            question_id TEXT NOT NULL,
            state TEXT NOT NULL CHECK(state IN {_values(Q)}),
            current_research_version TEXT, current_implementation_version TEXT,
            revision INTEGER NOT NULL CHECK(revision >= 0),
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            PRIMARY KEY(round_number, question_id))""",
        f"""CREATE TABLE workflow_events (
            sequence INTEGER PRIMARY KEY AUTOINCREMENT,
            event_id TEXT NOT NULL UNIQUE,
            event_type TEXT NOT NULL CHECK(event_type IN {_values(E)}),
            round_number INTEGER NOT NULL REFERENCES round_workflows(round_number),
            question_id TEXT, from_state TEXT, to_state TEXT,
            round_from_state TEXT, round_to_state TEXT NOT NULL,
            subject_version TEXT, reason TEXT, occurred_at TEXT NOT NULL,
            command_fingerprint TEXT NOT NULL)""",
        f"""CREATE TABLE approvals (
            approval_id TEXT PRIMARY KEY,
            approval_type TEXT NOT NULL CHECK(approval_type IN {_values(A)}),
            status TEXT NOT NULL CHECK(status IN {_values(S)}),
            round_number INTEGER NOT NULL REFERENCES round_workflows(round_number),
            question_id TEXT, subject_version TEXT NOT NULL,
            actor TEXT NOT NULL CHECK(actor = 'HUMAN_PARTICIPANT' OR (actor = 'AI_SUPERVISOR' AND approval_type = 'IMPLEMENTATION')),
            approved_at TEXT NOT NULL, invalidated_at TEXT, invalidation_reason TEXT,
            source_event_id TEXT NOT NULL REFERENCES workflow_events(event_id) DEFERRABLE INITIALLY DEFERRED,
            invalidation_event_id TEXT REFERENCES workflow_events(event_id) DEFERRABLE INITIALLY DEFERRED,
            FOREIGN KEY(round_number, question_id) REFERENCES question_workflows(round_number, question_id),
            CHECK((approval_type = 'ALLOCATION' AND question_id IS NULL) OR
                  (approval_type != 'ALLOCATION' AND question_id IS NOT NULL)),
            CHECK((status = 'ACTIVE' AND invalidated_at IS NULL AND invalidation_reason IS NULL AND invalidation_event_id IS NULL) OR
                  (status = 'INVALIDATED' AND invalidated_at IS NOT NULL AND invalidation_reason IS NOT NULL AND invalidation_event_id IS NOT NULL)))""",
        "CREATE UNIQUE INDEX active_approval_scope ON approvals(round_number, COALESCE(question_id, ''), approval_type) WHERE status = 'ACTIVE'",
        "CREATE INDEX events_round ON workflow_events(round_number, sequence)",
        "CREATE TRIGGER events_no_update BEFORE UPDATE ON workflow_events BEGIN SELECT RAISE(ABORT, 'workflow events are append-only'); END",
        "CREATE TRIGGER events_no_delete BEFORE DELETE ON workflow_events BEGIN SELECT RAISE(ABORT, 'workflow events are append-only'); END",
        "CREATE TRIGGER approvals_no_delete BEFORE DELETE ON approvals BEGIN SELECT RAISE(ABORT, 'approval history cannot be deleted'); END",
    ]
    try:
        if version == 1:
            # Atomic migration preserves every approval field and event.
            connection.execute("ALTER TABLE approvals RENAME TO approvals_v1")
            connection.execute("DROP INDEX active_approval_scope")
            connection.execute(statements[3])
            connection.execute("INSERT INTO approvals SELECT * FROM approvals_v1")
            connection.execute("DROP TABLE approvals_v1")
            connection.execute(statements[4])
            connection.execute(statements[-1])
            connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            return
        for statement in statements:
            connection.execute(statement)
        connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
    except sqlite3.DatabaseError as exc:
        raise WorkflowError(
            "Cannot initialize workflow schema; existing unversioned tables may conflict"
        ) from exc


def get_round(connection, round_number) -> RoundWorkflow:
    row = connection.execute(
        "SELECT * FROM round_workflows WHERE round_number=?", (round_number,)
    ).fetchone()
    if row is None:
        raise WorkflowNotFoundError(f"Round {round_number} not found")
    data = dict(row)
    data["required_question_ids"] = tuple(json.loads(data["required_question_ids"]))
    return RoundWorkflow(**data)


def get_question(connection, round_number, question_id) -> QuestionWorkflow:
    row = connection.execute(
        "SELECT * FROM question_workflows WHERE round_number=? AND question_id=?",
        (round_number, question_id),
    ).fetchone()
    if row is None:
        raise WorkflowNotFoundError(f"Question {round_number}/{question_id} not found")
    return QuestionWorkflow(**dict(row))


def get_questions(connection, round_number):
    return {
        row["question_id"]: QuestionWorkflow(**dict(row))
        for row in connection.execute(
            "SELECT * FROM question_workflows WHERE round_number=? ORDER BY question_id",
            (round_number,),
        )
    }


def get_approvals(connection, round_number):
    return tuple(
        ApprovalRecord(**dict(row))
        for row in connection.execute(
            "SELECT * FROM approvals WHERE round_number=? ORDER BY approved_at, approval_id",
            (round_number,),
        )
    )


def get_events(connection, round_number):
    return tuple(
        WorkflowEvent(**dict(row))
        for row in connection.execute(
            "SELECT * FROM workflow_events WHERE round_number=? ORDER BY sequence",
            (round_number,),
        )
    )


def insert_record(connection, table, record):
    data = record.model_dump(mode="json")
    if table == "round_workflows":
        data["required_question_ids"] = json.dumps(data["required_question_ids"])
    if table == "workflow_events":
        data.pop("sequence")
    columns = ",".join(data)
    placeholders = ",".join("?" for _ in data)
    connection.execute(
        f"INSERT INTO {table} ({columns}) VALUES ({placeholders})", tuple(data.values())
    )


def save_round(connection, record):
    connection.execute(
        """UPDATE round_workflows SET state=?,triage_version=?,allocation_version=?,revision=?,updated_at=?
        WHERE round_number=?""",
        (
            record.state.value,
            record.triage_version,
            record.allocation_version,
            record.revision,
            record.updated_at.isoformat(),
            record.round_number,
        ),
    )


def save_question(connection, record):
    connection.execute(
        """UPDATE question_workflows SET state=?,current_research_version=?,current_implementation_version=?,revision=?,updated_at=?
        WHERE round_number=? AND question_id=?""",
        (
            record.state.value,
            record.current_research_version,
            record.current_implementation_version,
            record.revision,
            record.updated_at.isoformat(),
            record.round_number,
            record.question_id,
        ),
    )


def invalidate(connection, round_number, question_id, kinds, reason, now, event_id):
    placeholders = ",".join("?" for _ in kinds)
    connection.execute(
        f"""UPDATE approvals SET status='INVALIDATED', invalidated_at=?, invalidation_reason=?, invalidation_event_id=?
        WHERE round_number=? AND question_id IS ? AND status='ACTIVE' AND approval_type IN ({placeholders})""",
        (
            now.isoformat(),
            reason,
            event_id,
            round_number,
            question_id,
            *(k.value for k in kinds),
        ),
    )
