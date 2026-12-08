"""Private v1 proposal index and hash-addressed payloads; never the legacy DB."""

from __future__ import annotations
from contextlib import contextmanager
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import tempfile
from .contracts import canonical, validate_json

SCHEMA_VERSION = 1


def scoped_path(root: Path, path: Path, *, must_exist=False) -> Path:
    root = Path(root).resolve()
    path = Path(path).absolute()
    if ".." in path.parts:
        raise ValueError("Path outside authorized root: parent traversal rejected")
    if not path.is_relative_to(root):
        raise ValueError("Path outside authorized root")
    for p in (path, *path.parents):
        if p == root.parent:
            break
        if p.is_symlink():
            raise ValueError("Artifact symlink rejected")
    if must_exist and not path.is_file():
        raise ValueError("Missing regular artifact")
    return path


class ProposalStore:
    def __init__(self, root: Path, workspace: Path):
        self.workspace = Path(workspace).resolve()
        self.root = scoped_path(self.workspace, Path(root))
        # Proposal mode must never open an application or forecasting Git store.
        for p in (self.root, *self.root.parents):
            if (p / ".git").exists():
                raise ValueError("Proposal state must be outside Git checkouts")
        self.path = self.root / "proposal-v1.sqlite3"
        self._decoded = {}

    def initialize(self):
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.root.chmod(0o700)
        (self.root / "objects").mkdir(exist_ok=True, mode=0o700)
        with self.connection(initialize=True) as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS schema_version(version INTEGER NOT NULL);
            INSERT INTO schema_version SELECT 1 WHERE NOT EXISTS(SELECT 1 FROM schema_version);
            CREATE TABLE IF NOT EXISTS work_orders(id TEXT PRIMARY KEY,request_ref TEXT NOT NULL,metadata TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS tasks(id TEXT PRIMARY KEY,work_order TEXT NOT NULL,reservation_key TEXT UNIQUE NOT NULL,
                scope TEXT NOT NULL,step_id TEXT NOT NULL,envelope_ref TEXT NOT NULL,metadata TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS receipts(id TEXT PRIMARY KEY,work_order TEXT NOT NULL,scope TEXT NOT NULL,
                step_id TEXT NOT NULL,artifact_ref TEXT NOT NULL,created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS current_receipts(work_order TEXT NOT NULL,scope TEXT NOT NULL,step_id TEXT NOT NULL,
                receipt_id TEXT NOT NULL,PRIMARY KEY(work_order,scope,step_id),FOREIGN KEY(receipt_id) REFERENCES receipts(id));
            CREATE TABLE IF NOT EXISTS events(event_id TEXT PRIMARY KEY,payload_hash TEXT NOT NULL,result_ref TEXT NOT NULL,
                work_order TEXT NOT NULL,created_at TEXT NOT NULL);
            CREATE TRIGGER IF NOT EXISTS receipts_immutable_update BEFORE UPDATE ON receipts BEGIN SELECT RAISE(ABORT,'immutable receipt'); END;
            CREATE TRIGGER IF NOT EXISTS receipts_immutable_delete BEFORE DELETE ON receipts BEGIN SELECT RAISE(ABORT,'immutable receipt'); END;
            CREATE TRIGGER IF NOT EXISTS events_immutable_update BEFORE UPDATE ON events BEGIN SELECT RAISE(ABORT,'append-only event'); END;
            CREATE TRIGGER IF NOT EXISTS events_immutable_delete BEFORE DELETE ON events BEGIN SELECT RAISE(ABORT,'append-only event'); END;
            """)
            if c.execute("SELECT version FROM schema_version").fetchall()[0][0] != 1:
                raise ValueError("Unsupported proposal schema")
        self.path.chmod(0o600)

    @contextmanager
    def connection(self, *, write=True, initialize=False):
        scoped_path(self.workspace, self.path)
        if not initialize and not self.path.exists():
            raise ValueError("Proposal store is not initialized")
        c = sqlite3.connect(
            self.path if write else f"file:{self.path}?mode=ro",
            uri=not write,
            timeout=10,
        )
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA foreign_keys=ON")
        c.execute("PRAGMA synchronous=FULL")
        try:
            c.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield c
            c.commit()
        except BaseException:
            c.rollback()
            raise
        finally:
            c.close()

    def put(self, value, *, limit=8 * 1024 * 1024):
        validate_json(value)
        raw = canonical(value)
        if len(raw) > limit:
            raise ValueError("Artifact size limit exceeded")
        ref = hashlib.sha256(raw).hexdigest()
        path = scoped_path(self.workspace, self.root / "objects" / f"{ref}.json")
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        fd, temporary = tempfile.mkstemp(prefix=".object-", dir=path.parent)
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(raw)
                f.flush()
                os.fsync(f.fileno())
            try:
                os.link(temporary, path)
            except FileExistsError:
                if path.is_symlink() or path.read_bytes() != raw:
                    raise ValueError("Content-address collision/corruption")
        finally:
            os.unlink(temporary)
        dfd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(dfd)
        finally:
            os.close(dfd)
        return ref

    def get(self, ref, *, limit=8 * 1024 * 1024, _trusted=False):
        if (
            not isinstance(ref, str)
            or len(ref) != 64
            or any(c not in "0123456789abcdef" for c in ref)
        ):
            raise ValueError("Invalid content reference")
        path = scoped_path(
            self.workspace, self.root / "objects" / f"{ref}.json", must_exist=True
        )
        if path.stat().st_size > limit:
            raise ValueError("Artifact exceeds read limit")
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != ref:
            raise ValueError("Artifact hash mismatch")
        if ref not in self._decoded:
            value = json.loads(raw)
            validate_json(value)
            if len(self._decoded) >= 2048:
                self._decoded.clear()
            self._decoded[ref] = value
        # Bytes are independently rehashed on every read, including cache hits.
        # Only internal immutable receipt readers may borrow the decoded object.
        return self._decoded[ref] if _trusted else deepcopy(self._decoded[ref])

    def duplicate(self, c, event_id, payload_hash):
        row = c.execute("SELECT * FROM events WHERE event_id=?", (event_id,)).fetchone()
        if row:
            if row["payload_hash"] != payload_hash:
                raise ValueError("Conflicting event ID reuse")
            return self.get(row["result_ref"])
        return None

    def event(self, c, event_id, payload_hash, result, work_order, at):
        if not isinstance(event_id, str) or not event_id or len(event_id) > 200:
            raise ValueError("Invalid event ID")
        ref = self.put(result)
        c.execute(
            "INSERT INTO events VALUES(?,?,?,?,?)",
            (event_id, payload_hash, ref, work_order, at),
        )
        return result

    def recovery_report(self):
        """Inspect facts only; orphan files cannot imply acceptance or relaunch work."""
        with self.connection(write=False) as c:
            receipt_refs = {
                r[0] for r in c.execute("SELECT artifact_ref FROM receipts")
            }
            for ref in receipt_refs:
                self.get(ref)
            broken = c.execute(
                "SELECT count(*) FROM current_receipts x LEFT JOIN receipts r ON x.receipt_id=r.id WHERE r.id IS NULL"
            ).fetchone()[0]
            if broken:
                raise ValueError("Broken accepted pointer")
            tasks = [json.loads(r[0]) for r in c.execute("SELECT metadata FROM tasks")]
            return {
                "schema_version": SCHEMA_VERSION,
                "verified_receipts": len(receipt_refs),
                "uncertain_tasks": sum(
                    t["status"] in {"CLAIMED", "RUNNING"} for t in tasks
                ),
                "automatic_relaunch": False,
                "orphan_policy": "UNREFERENCED_NOT_ACCEPTED",
            }
