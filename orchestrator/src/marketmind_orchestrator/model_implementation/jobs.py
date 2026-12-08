"""Separate job SQLite store: atomic reservation/claim, no workflow SQL."""

import hashlib
import json
import os
import sqlite3
import subprocess
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from .artifacts import private_directory, write_artifact, reject_secrets
from .errors import JobConflictError
from .schemas import ImplementationJobResult, JobStatus, JobTransition


def now():
    return datetime.now(timezone.utc)


class ImplementationJobStore:
    def __init__(self, root: Path):
        candidate = Path(root).expanduser().absolute()
        for parent in (candidate, *candidate.parents):
            if (parent / ".git").exists():
                env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
                result = subprocess.run(
                    [
                        "git",
                        "--no-optional-locks",
                        "-C",
                        str(parent),
                        "check-ignore",
                        "--quiet",
                        "--no-index",
                        candidate.relative_to(parent).as_posix(),
                    ],
                    env=env,
                    capture_output=True,
                    timeout=10,
                    shell=False,
                    check=False,
                )
                if result.returncode:
                    raise ValueError(
                        "Runtime state inside a Git checkout must be gitignored"
                    )
                break
        self.root = private_directory(candidate)
        self.path = self.root / "jobs.sqlite3"
        if self.path.is_symlink():
            raise ValueError("Job database cannot be a symlink")
        with self.connection() as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS implementation_jobs (action_id TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, record TEXT NOT NULL, owner_pid INTEGER)"
            )
        os.chmod(self.path, 0o600)

    @contextmanager
    def connection(self):
        db = sqlite3.connect(self.path, timeout=5)
        try:
            with db:
                yield db
        finally:
            db.close()

    def reserve(self, request):
        payload = request.model_dump_json()
        reject_secrets(payload)
        fingerprint = hashlib.sha256(payload.encode()).hexdigest()
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT fingerprint,record FROM implementation_jobs WHERE action_id=?",
                (request.action.action_id,),
            ).fetchone()
            if row:
                if row[0] != fingerprint:
                    raise JobConflictError(
                        "Action identity already reserved with different execution input"
                    )
                return ImplementationJobResult.model_validate_json(row[1])
            job_id = uuid.uuid4().hex
            directory = private_directory(self.root / "implementation_jobs" / job_id)
            write_artifact(directory, "request.json", payload)
            record = ImplementationJobResult(
                job_id=job_id,
                action_id=request.action.action_id,
                round_number=request.action.round_number,
                question_id=request.action.question_id,
                starting_workflow_revision=request.action.workflow_revision,
                starting_repository_head=request.expected_forecasting_head,
                research_version=request.research_version,
                specification_version=request.specification_version,
                authorization_id=request.repository_authorization.authorization_id,
                created_at=now(),
                runtime_artifact_directory=str(directory),
                history=(JobTransition(status=JobStatus.CREATED, at=now()),),
            )
            db.execute(
                "INSERT INTO implementation_jobs VALUES (?,?,?,NULL)",
                (record.action_id, fingerprint, record.model_dump_json()),
            )
            return record

    def get(self, action_id):
        with self.connection() as db:
            row = db.execute(
                "SELECT record FROM implementation_jobs WHERE action_id=?", (action_id,)
            ).fetchone()
        if row is None:
            raise JobConflictError("Unknown implementation job")
        return ImplementationJobResult.model_validate_json(row[0])

    def records(self, round_number):
        """Read persisted job history for the local review dashboard."""
        with self.connection() as db:
            rows = db.execute("SELECT record FROM implementation_jobs").fetchall()
        return tuple(
            record
            for row in rows
            if (
                record := ImplementationJobResult.model_validate_json(row[0])
            ).round_number
            == round_number
        )

    def claim(self, action_id):
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT record FROM implementation_jobs WHERE action_id=?", (action_id,)
            ).fetchone()
            if not row:
                raise JobConflictError("Unknown implementation job")
            record = ImplementationJobResult.model_validate_json(row[0])
            if record.status != JobStatus.CREATED or record.finished:
                return None
            record = self.changed(record, JobStatus.PREFLIGHT)
            db.execute(
                "UPDATE implementation_jobs SET record=?,owner_pid=? WHERE action_id=?",
                (record.model_dump_json(), os.getpid(), action_id),
            )
            return record

    @staticmethod
    def changed(record, status, **values):
        values.update(
            status=status,
            history=(*record.history, JobTransition(status=status, at=now())),
        )
        return ImplementationJobResult.model_validate(
            record.model_copy(update=values).model_dump()
        )

    def save(self, record):
        with self.connection() as db:
            changed = db.execute(
                "UPDATE implementation_jobs SET record=? WHERE action_id=? AND owner_pid=?",
                (record.model_dump_json(), record.action_id, os.getpid()),
            )
            if changed.rowcount != 1:
                raise JobConflictError("Job ownership changed; update refused")

    def retry_preflight(self, action_id):
        """Explicit retry only for a failed preflight that never started workflow."""
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT record FROM implementation_jobs WHERE action_id=?", (action_id,)
            ).fetchone()
            if row is None:
                raise JobConflictError("Unknown implementation job")
            record = ImplementationJobResult.model_validate_json(row[0])
            if (
                not record.finished
                or record.execution_workflow_revision is not None
                or record.status != JobStatus.CODEX_FAILED
            ):
                raise JobConflictError(
                    "Only finished preflight failures can reuse their unchanged action identity"
                )
            record = self.changed(
                record,
                JobStatus.CREATED,
                finished=False,
                completed_at=None,
                failure_code=None,
                failure_message=None,
            )
            db.execute(
                "UPDATE implementation_jobs SET record=?,owner_pid=NULL WHERE action_id=?",
                (record.model_dump_json(), action_id),
            )
            return record

    def unfinished(self):
        with self.connection() as db:
            rows = db.execute(
                "SELECT record,owner_pid FROM implementation_jobs"
            ).fetchall()
        return [
            (ImplementationJobResult.model_validate_json(row[0]), row[1])
            for row in rows
            if not ImplementationJobResult.model_validate_json(row[0]).finished
        ]

    def claim_orphan(self, record):
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT record,owner_pid FROM implementation_jobs WHERE action_id=?",
                (record.action_id,),
            ).fetchone()
            if not row or row[0] != record.model_dump_json():
                raise JobConflictError("Job advanced during recovery")
            if row[1] is not None:
                try:
                    os.kill(row[1], 0)
                except ProcessLookupError:
                    pass
                except PermissionError:
                    raise JobConflictError(
                        "Cannot establish that job owner exited"
                    ) from None
                else:
                    raise JobConflictError(
                        "A live owner must explicitly stop/release its job before recovery"
                    )
            db.execute(
                "UPDATE implementation_jobs SET owner_pid=? WHERE action_id=?",
                (os.getpid(), record.action_id),
            )
