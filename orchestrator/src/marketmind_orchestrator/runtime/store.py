"""Private local metadata/session store, separate from workflow authority.

Run payloads and immutable snapshots live in private files. SQLite indexes
references and conversation items; never tokens, QMD trees or reasoning.
"""

from contextlib import contextmanager, nullcontext
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
from uuid import uuid4
from marketmind_orchestrator.model_implementation.artifacts import (
    private_directory,
    write_json,
    reject_secrets,
)


def now():
    return datetime.now(timezone.utc).isoformat()


def canonical(value):
    return json.dumps(
        value,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
        default=str,
    )


def version(prefix, value):
    return prefix + ":" + hashlib.sha256(canonical(value).encode()).hexdigest()


def session_id(number, target):
    return f"round:{number:02d}:{target.lower()}"


class LocalStore:
    def __init__(self, root, *, session_db=None):
        self.root = private_directory(Path(root))
        self.path = Path(session_db) if session_db else self.root / "sessions.sqlite3"
        private_directory(self.path.parent)
        if self.path.is_symlink():
            raise ValueError("Session database cannot be a symlink")
        with self.connection() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS sessions (id TEXT PRIMARY KEY, round_number INTEGER NOT NULL,
                target TEXT NOT NULL, role TEXT NOT NULL, created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS items (sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL, item_id TEXT UNIQUE NOT NULL, data TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS runs (id TEXT PRIMARY KEY, action_id TEXT UNIQUE,
                session_id TEXT, role TEXT NOT NULL, round_number INTEGER NOT NULL, target TEXT,
                fingerprint TEXT NOT NULL, status TEXT NOT NULL, created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL, failure_kind TEXT, request_id TEXT, output_version TEXT);
            CREATE TABLE IF NOT EXISTS snapshots (version TEXT PRIMARY KEY, kind TEXT NOT NULL,
                round_number INTEGER NOT NULL, target TEXT, path TEXT NOT NULL, created_at TEXT NOT NULL);
            CREATE TRIGGER IF NOT EXISTS snapshots_no_update BEFORE UPDATE ON snapshots
                BEGIN SELECT RAISE(ABORT, 'Snapshot index is immutable'); END;
            CREATE TRIGGER IF NOT EXISTS snapshots_no_delete BEFORE DELETE ON snapshots
                BEGIN SELECT RAISE(ABORT, 'Snapshot index is immutable'); END;
            CREATE TABLE IF NOT EXISTS run_audit (sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                run_id TEXT NOT NULL, created_at TEXT NOT NULL, event TEXT NOT NULL, data TEXT NOT NULL);
            CREATE TRIGGER IF NOT EXISTS audit_no_update BEFORE UPDATE ON run_audit
                BEGIN SELECT RAISE(ABORT, 'Audit history is append-only'); END;
            CREATE TRIGGER IF NOT EXISTS audit_no_delete BEFORE DELETE ON run_audit
                BEGIN SELECT RAISE(ABORT, 'Audit history is append-only'); END;
            """)
        self.path.chmod(0o600)

    @contextmanager
    def connection(self):
        c = sqlite3.connect(self.path, timeout=10)
        c.row_factory = sqlite3.Row
        try:
            c.execute("BEGIN IMMEDIATE")
            yield c
            c.commit()
        except BaseException:
            c.rollback()
            raise
        finally:
            c.close()

    def get(self, key):
        with self.connection() as c:
            row = c.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return json.loads(row[0]) if row else None

    def put(self, key, value):
        encoded = canonical(value)
        reject_secrets(encoded)
        with self.connection() as c:
            c.execute(
                "INSERT INTO settings VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (key, encoded),
            )

    def put_if_absent(self, key, value):
        encoded = canonical(value)
        reject_secrets(encoded)
        with self.connection() as c:
            c.execute("INSERT OR IGNORE INTO settings VALUES (?,?)", (key, encoded))
            row = c.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return json.loads(row[0])

    def register(self, number, target, role):
        sid = session_id(number, target)
        with self.connection() as c:
            c.execute(
                "INSERT OR IGNORE INTO sessions VALUES (?,?,?,?,?)",
                (sid, number, target, str(role), now()),
            )
        return sid

    def history(self, sid):
        with self.connection() as c:
            return [
                json.loads(row[0])
                for row in c.execute(
                    "SELECT data FROM items WHERE session_id=? ORDER BY sequence",
                    (sid,),
                )
            ]

    def append(self, sid, item_id, item):
        encoded = canonical(item)
        reject_secrets(encoded)
        if item.get("type") == "reasoning":
            raise ValueError("Reasoning is not session history")
        with self.connection() as c:
            existing = c.execute(
                "SELECT session_id,data FROM items WHERE item_id=?", (item_id,)
            ).fetchone()
            if existing and tuple(existing) != (sid, encoded):
                raise ValueError("Conflicting message ID reuse")
            c.execute(
                "INSERT OR IGNORE INTO items(session_id,item_id,data) VALUES (?,?,?)",
                (sid, item_id, encoded),
            )

    def reserve(
        self,
        *,
        action_id=None,
        sid=None,
        role,
        number,
        target=None,
        payload,
        _connection=None,
    ):
        from .routing import routing

        payload = dict(payload)
        if "_routing" not in payload:
            payload["_routing"] = routing(
                self, role, getattr(self, "default_model", None)
            )
        digest = version("request-v1", payload)
        with (
            nullcontext(_connection) if _connection is not None else self.connection()
        ) as c:
            if action_id:
                existing = c.execute(
                    "SELECT * FROM runs WHERE action_id=?", (action_id,)
                ).fetchone()
                if existing:
                    if existing["fingerprint"] != digest:
                        raise ValueError("Conflicting inference action reuse")
                    return self.run_metadata(dict(existing))
            if (
                sid
                and c.execute(
                    "SELECT 1 FROM runs WHERE session_id=? AND status IN ('PENDING','RUNNING','PAUSED_USAGE_LIMIT','PAUSED_TEMPORARY','INTERRUPTED','FAILED')",
                    (sid,),
                ).fetchone()
            ):
                raise ValueError(
                    "This session has an unanswered turn. Retry or dismiss it first."
                )
            run_id, timestamp = str(uuid4()), now()
            directory = private_directory(self.root / "agent_runs" / run_id)
            reject_secrets(canonical(payload))
            write_json(directory, "request.json", payload)
            c.execute(
                "INSERT INTO runs VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    run_id,
                    action_id,
                    sid,
                    str(role),
                    number,
                    target,
                    digest,
                    "PENDING",
                    timestamp,
                    timestamp,
                    None,
                    None,
                    None,
                ),
            )
            c.execute(
                "INSERT INTO run_audit(run_id,created_at,event,data) VALUES (?,?,?,?)",
                (
                    run_id,
                    timestamp,
                    "RESERVED",
                    canonical(
                        dict(
                            input_hash=digest,
                            routing=payload["_routing"],
                            action_id=action_id,
                        )
                    ),
                ),
            )
            return self.run_metadata(
                dict(c.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone())
            )

    def reserve_many(self, requests):
        """A supervisor follow-up batch is all reserved or none reserved."""
        with self.connection() as c:
            return [self.reserve(**request, _connection=c) for request in requests]

    def publish_supervisor(self, run_id, output_version, messages):
        """Atomically publish all question reviews and terminal run status."""
        with self.connection() as c:
            for sid, item_id, item in messages:
                encoded = canonical(item)
                reject_secrets(encoded)
                old = c.execute(
                    "SELECT session_id,data FROM items WHERE item_id=?", (item_id,)
                ).fetchone()
                if old and tuple(old) != (sid, encoded):
                    raise ValueError("Conflicting supervisor instruction identity")
                c.execute(
                    "INSERT OR IGNORE INTO items(session_id,item_id,data) VALUES (?,?,?)",
                    (sid, item_id, encoded),
                )
            old = c.execute(
                "SELECT status,output_version FROM runs WHERE id=?", (run_id,)
            ).fetchone()
            if tuple(old) != ("COMPLETED", output_version):
                c.execute(
                    "UPDATE runs SET status='COMPLETED',updated_at=?,output_version=?,failure_kind=NULL WHERE id=?",
                    (now(), output_version, run_id),
                )
                c.execute(
                    "INSERT INTO run_audit(run_id,created_at,event,data) VALUES (?,?,?,?)",
                    (
                        run_id,
                        now(),
                        "COMPLETED",
                        canonical(dict(output_version=output_version)),
                    ),
                )

    def run(self, run_id):
        with self.connection() as c:
            row = c.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
        if not row:
            raise ValueError("Unknown run")
        return self.run_metadata(dict(row))

    def run_metadata(self, row):
        route = self.request(row["id"]).get("_routing", {})
        return row | {"model": route.get("model"), "effort": route.get("effort")}

    def audit(self, run_id):
        with self.connection() as c:
            return [
                dict(r) | {"data": json.loads(r["data"])}
                for r in c.execute(
                    "SELECT * FROM run_audit WHERE run_id=? ORDER BY sequence",
                    (run_id,),
                )
            ]

    def runs(self, number=None):
        with self.connection() as c:
            rows = c.execute(
                "SELECT * FROM runs"
                + (" WHERE round_number=?" if number else "")
                + " ORDER BY created_at",
                (number,) if number else (),
            )
            values = [dict(row) for row in rows]
        return [self.run_metadata(row) for row in values]

    def claim(self, run_id, *, retry=False):
        states = (
            (
                "PENDING",
                "PAUSED_USAGE_LIMIT",
                "PAUSED_TEMPORARY",
                "INTERRUPTED",
                "FAILED",
            )
            if retry
            else ("PENDING",)
        )
        with self.connection() as c:
            changed = c.execute(
                "UPDATE runs SET status=?, updated_at=?, failure_kind=NULL WHERE id=? AND status IN ("
                + ",".join("?" for _ in states)
                + ")",
                ("RUNNING", now(), run_id, *states),
            ).rowcount
            if changed:
                c.execute(
                    "INSERT INTO run_audit(run_id,created_at,event,data) VALUES (?,?,?,?)",
                    (run_id, now(), "RUNNING", canonical({"retry": retry})),
                )
        return bool(changed)

    def finish(
        self, run_id, status, *, failure=None, request_id=None, output_version=None
    ):
        with self.connection() as c:
            c.execute(
                "UPDATE runs SET status=?, updated_at=?, failure_kind=?, request_id=?, output_version=? WHERE id=?",
                (
                    status,
                    now(),
                    str(failure) if failure else None,
                    request_id,
                    output_version,
                    run_id,
                ),
            )
            c.execute(
                "INSERT INTO run_audit(run_id,created_at,event,data) VALUES (?,?,?,?)",
                (
                    run_id,
                    now(),
                    status,
                    canonical(
                        dict(
                            failure=failure,
                            output_version=output_version,
                            request_id=request_id,
                        )
                    ),
                ),
            )

    def complete_chat(self, run_id, items, output_version):
        run = self.run(run_id)
        request = self.request(run_id)
        from .supervisor import provenance

        route = request.get("_routing", {})
        timestamp = now()
        actor = {
            "QuestionResearchAgent": "QUESTION_RESEARCH_AGENT",
            "ImplementationHandoffAgent": "CODEX_HANDOFF_AGENT",
            "AllocationAgent": "ALLOCATION_AGENT",
            "RoundDirectorAgent": "ROUND_DIRECTOR_AGENT",
        }.get(run["role"], "APPLICATION")
        metadata = dict(
            run_id=run_id,
            model=route.get("model"),
            effort=route.get("effort"),
            input_hash=run["fingerprint"],
            output_hash=version("output", items),
            completed_at=timestamp,
        )
        if request.get("kind") == "supervisor-follow-up":
            metadata.update(
                provenance(
                    run,
                    request,
                    instruction_id=request["instruction_id"],
                    supervisor_run_id=request["supervisor_run_id"],
                    output_hash=version("output", items),
                    completed_at=timestamp,
                )
            )
        with self.connection() as c:
            for index, item in enumerate(items):
                if item.get("type") == "reasoning":
                    continue
                item = item | dict(actor=actor, provenance=metadata)
                encoded = canonical(item)
                reject_secrets(encoded)
                c.execute(
                    "INSERT OR IGNORE INTO items(session_id,item_id,data) VALUES (?,?,?)",
                    (run["session_id"], f"{run_id}:output:{index}", encoded),
                )
            c.execute(
                "UPDATE runs SET status='COMPLETED',updated_at=?,output_version=? WHERE id=? AND status='RUNNING'",
                (now(), output_version, run_id),
            )
            c.execute(
                "INSERT INTO run_audit(run_id,created_at,event,data) VALUES (?,?,?,?)",
                (
                    run_id,
                    timestamp,
                    "COMPLETED",
                    canonical(metadata | {"output_version": output_version}),
                ),
            )

    def recover(self):
        with self.connection() as c:
            for row in c.execute(
                "SELECT id FROM runs WHERE status='RUNNING'"
            ).fetchall():
                c.execute(
                    "INSERT INTO run_audit(run_id,created_at,event,data) VALUES (?,?,?,?)",
                    (
                        row["id"],
                        now(),
                        "INTERRUPTED",
                        canonical({"reason": "RESTART_RECOVERY"}),
                    ),
                )
            c.execute(
                "UPDATE runs SET status='INTERRUPTED',failure_kind='INTERRUPTED',updated_at=? WHERE status='RUNNING'",
                (now(),),
            )

    def request(self, run_id):
        return json.loads(
            (self.root / "agent_runs" / run_id / "request.json").read_text()
        )

    def artifact(self, run_id, name, value):
        reject_secrets(canonical(value))
        write_json(self.root / "agent_runs" / run_id, name, value)

    def snapshot(self, kind, number, target, value):
        token = version(kind + "-snapshot-v1", value)
        directory = private_directory(self.root / "snapshots")
        filename = token.replace(":", "-") + ".json"
        path = directory / filename
        reject_secrets(canonical(value))
        if path.exists() and json.loads(path.read_text()) != json.loads(
            canonical(value)
        ):
            raise ValueError("Immutable snapshot conflict")
        if not path.exists():
            write_json(directory, filename, value)
        with self.connection() as c:
            c.execute(
                "INSERT OR IGNORE INTO snapshots VALUES (?,?,?,?,?,?)",
                (token, kind, number, target, str(path), now()),
            )
        return token

    def snapshot_versions(self, number):
        with self.connection() as c:
            rows = c.execute(
                "SELECT version,kind,target FROM snapshots WHERE round_number=? ORDER BY created_at",
                (number,),
            ).fetchall()
        return [dict(row) for row in rows]

    def load_snapshot(self, token):
        with self.connection() as c:
            row = c.execute(
                "SELECT kind,path FROM snapshots WHERE version=?", (token,)
            ).fetchone()
        if not row:
            raise ValueError("Unknown snapshot")
        value = json.loads(Path(row["path"]).read_text())
        if version(row["kind"] + "-snapshot-v1", value) != token:
            raise ValueError("Snapshot integrity check failed")
        return value
