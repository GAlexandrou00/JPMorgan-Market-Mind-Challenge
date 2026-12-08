"""Private operational SQLite; evidence bodies belong in Git or a pending spool."""

from datetime import timedelta
import json
from uuid import uuid4
from marketmind_orchestrator.runtime.store import LocalStore, canonical, version
from .models import MonitoringSchedule, utc, clock


class MonitoringStore(LocalStore):
    def __init__(self, root):
        from marketmind_orchestrator.model_implementation.artifacts import private_directory

        self.root = private_directory(root)
        self.path = self.root / "monitoring.sqlite3"
        if self.path.is_symlink():
            raise ValueError("Monitoring DB cannot be a symlink")
        with self.connection() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY,value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS monitoring_schedules (id TEXT PRIMARY KEY, round_number INTEGER, data TEXT);
            CREATE TABLE IF NOT EXISTS monitoring_jobs (id TEXT PRIMARY KEY, round_number INTEGER, question_id TEXT,
                status TEXT, owner TEXT, lease_until TEXT, data TEXT, result_ref TEXT, error TEXT);
            CREATE TABLE IF NOT EXISTS pending_monitoring_reviews (id TEXT PRIMARY KEY, round_number INTEGER,
                question_id TEXT, status TEXT, data TEXT);
            CREATE TABLE IF NOT EXISTS applied_assessments (id TEXT PRIMARY KEY, status TEXT);
            """)
        self.path.chmod(0o600)

    def install(self, number, schedules, *, activate=False):
        with self.connection() as c:
            existing = {
                r["id"]: json.loads(r["data"])
                for r in c.execute(
                    "SELECT * FROM monitoring_schedules WHERE round_number=?", (number,)
                )
            }
            supplied = {s.schedule_id for s in schedules}
            for identity, old in existing.items():
                if identity not in supplied:
                    old["enabled"] = False
                    c.execute(
                        "UPDATE monitoring_schedules SET data=? WHERE id=?",
                        (canonical(old), identity),
                    )
            for schedule in schedules:
                data = schedule.model_dump(mode="json")
                old = existing.get(schedule.schedule_id)
                if old and old["config_version"] == schedule.config_version:
                    data["next_due_at"] = old["next_due_at"]
                data["enabled"] = data["enabled"] and activate
                c.execute(
                    "INSERT INTO monitoring_schedules VALUES (?,?,?) ON CONFLICT(id) DO UPDATE SET data=excluded.data",
                    (schedule.schedule_id, number, canonical(data)),
                )
        self.put(f"active:{number}", activate)

    def schedules(self, number=None):
        with self.connection() as c:
            rows = c.execute(
                "SELECT data FROM monitoring_schedules"
                + (" WHERE round_number=?" if number is not None else ""),
                () if number is None else (number,),
            ).fetchall()
        return [MonitoringSchedule.model_validate(json.loads(r[0])) for r in rows]

    def enqueue(self, schedule, scheduled_for, *, manual_id=None):
        identity = version(
            "monitor-job-v1",
            [schedule.schedule_id, utc(scheduled_for).isoformat(), manual_id],
        )
        data = dict(
            schedule=schedule.model_dump(mode="json"),
            scheduled_for=utc(scheduled_for).isoformat(),
        )
        with self.connection() as c:
            c.execute(
                "INSERT OR IGNORE INTO monitoring_jobs VALUES (?,?,?,?,?,?,?,?,?)",
                (
                    identity,
                    schedule.round_number,
                    schedule.question_id,
                    "PENDING",
                    None,
                    None,
                    canonical(data),
                    None,
                    None,
                ),
            )
        return identity

    def due(self, now=None, *, eligible=None):
        now = utc(now or clock())
        jobs = []
        # Claim discovery and advancing the next occurrence share one transaction.
        with self.connection() as c:
            for row in c.execute("SELECT * FROM monitoring_schedules").fetchall():
                s = MonitoringSchedule.model_validate(json.loads(row["data"]))
                if eligible is not None and s.schedule_id not in eligible:
                    continue
                if not s.enabled or not s.next_due_at or s.next_due_at > now:
                    continue
                if s.expires_at and now >= s.expires_at:
                    s.enabled = False
                else:
                    due = s.next_due_at
                    missed = s.interval_seconds and now >= due + timedelta(
                        seconds=s.interval_seconds
                    )
                    if not (missed and s.catch_up == "skip"):
                        identity = version(
                            "monitor-job-v1", [s.schedule_id, due.isoformat(), None]
                        )
                        data = dict(
                            schedule=s.model_dump(mode="json"),
                            scheduled_for=due.isoformat(),
                        )
                        c.execute(
                            "INSERT OR IGNORE INTO monitoring_jobs VALUES (?,?,?,?,?,?,?,?,?)",
                            (
                                identity,
                                s.round_number,
                                s.question_id,
                                "PENDING",
                                None,
                                None,
                                canonical(data),
                                None,
                                None,
                            ),
                        )
                        jobs.append(identity)
                    s.next_due_at = (
                        due
                        + timedelta(
                            seconds=(
                                (int((now - due).total_seconds()) // s.interval_seconds)
                                + 1
                            )
                            * s.interval_seconds
                        )
                        if s.interval_seconds
                        else None
                    )
                c.execute(
                    "UPDATE monitoring_schedules SET data=? WHERE id=?",
                    (canonical(s.model_dump(mode="json")), row["id"]),
                )
        return jobs

    def claim(self, identity, *, owner=None, now=None, retry=False):
        now, owner = utc(now or clock()), owner or str(uuid4())
        with self.connection() as c:
            row = c.execute(
                "SELECT * FROM monitoring_jobs WHERE id=?", (identity,)
            ).fetchone()
            if not row or row["status"] not in (
                {
                    "PENDING",
                    "RUNNING",
                    "PENDING_REPOSITORY_PERSISTENCE",
                    "DEFERRED_AI",
                    "FAILED",
                }
                if retry
                else {"PENDING", "RUNNING"}
            ):
                return None
            if (
                row["status"] == "RUNNING"
                and row["lease_until"]
                and utc(row["lease_until"]) > now
            ):
                return None
            # One in-flight occurrence per question, including across workers.
            if c.execute(
                "SELECT 1 FROM monitoring_jobs WHERE round_number=? AND question_id=? AND id!=? AND status='RUNNING' AND lease_until>?",
                (row["round_number"], row["question_id"], identity, now.isoformat()),
            ).fetchone():
                return None
            c.execute(
                "UPDATE monitoring_jobs SET status='RUNNING',owner=?,lease_until=? WHERE id=?",
                (owner, (now + timedelta(seconds=120)).isoformat(), identity),
            )
            return dict(row) | {"owner": owner, "data": json.loads(row["data"])}

    def heartbeat(self, identity, owner):
        with self.connection() as c:
            c.execute(
                "UPDATE monitoring_jobs SET lease_until=? WHERE id=? AND owner=? AND status='RUNNING'",
                ((clock() + timedelta(seconds=120)).isoformat(), identity, owner),
            )

    def finish_job(self, identity, owner, status, result_ref=None, error=None):
        with self.connection() as c:
            changed = c.execute(
                "UPDATE monitoring_jobs SET status=?,result_ref=?,error=?,lease_until=NULL WHERE id=? AND owner=?",
                (status, result_ref, error, identity, owner),
            ).rowcount
            if changed != 1:
                raise ValueError("Lost monitoring job lease")

    def jobs(self, number=None):
        with self.connection() as c:
            rows = c.execute(
                "SELECT * FROM monitoring_jobs"
                + (" WHERE round_number=?" if number is not None else ""),
                () if number is None else (number,),
            ).fetchall()
        return [dict(r) | {"data": json.loads(r["data"])} for r in rows]

    def pending(self, number=None):
        with self.connection() as c:
            rows = c.execute(
                "SELECT data,status FROM pending_monitoring_reviews WHERE status NOT IN ('CONSUMED','OBSOLETE')"
                + (" AND round_number=?" if number is not None else ""),
                () if number is None else (number,),
            ).fetchall()
        return [json.loads(r["data"]) | {"status": r["status"]} for r in rows]

    def queue(self, data):
        identity = version(
            "monitoring-batch-v1",
            [
                data["round_number"],
                data["question_id"],
                sorted(data["event_ids"]),
                data["originating_run"],
            ],
        )
        with self.connection() as c:
            for row in c.execute(
                "SELECT data FROM pending_monitoring_reviews WHERE round_number=? AND question_id=? AND status NOT IN ('CONSUMED','OBSOLETE')",
                (data["round_number"], data["question_id"]),
            ):
                existing = json.loads(row[0])
                if set(existing["event_ids"]) == set(data["event_ids"]) and all(
                    (existing.get("baseline") or {}).get(key)
                    == (data.get("baseline") or {}).get(key)
                    for key in (
                        "research_version",
                        "implementation_version",
                        "research_artifact_version",
                    )
                ):
                    return existing["batch_id"]
            c.execute(
                "INSERT OR IGNORE INTO pending_monitoring_reviews VALUES (?,?,?,?,?)",
                (
                    identity,
                    data["round_number"],
                    data["question_id"],
                    data["reason"],
                    canonical(data | {"batch_id": identity}),
                ),
            )
        return identity

    def consume(self, identity):
        with self.connection() as c:
            c.execute(
                "UPDATE pending_monitoring_reviews SET status='CONSUMED' WHERE id=?",
                (identity,),
            )

    def applied(self, identity, status=None):
        with self.connection() as c:
            if status:
                c.execute(
                    "INSERT OR IGNORE INTO applied_assessments VALUES (?,?)",
                    (identity, status),
                )
            row = c.execute(
                "SELECT status FROM applied_assessments WHERE id=?", (identity,)
            ).fetchone()
        return row[0] if row else None

    def coalesce(self, primary, candidates, schedule):
        with self.connection() as c:
            row = c.execute(
                "SELECT * FROM monitoring_jobs WHERE id=?", (primary["id"],)
            ).fetchone()
            if row["owner"] != primary["owner"] or row["status"] != "RUNNING":
                raise ValueError("Lost coalescing lease")
            data = json.loads(row["data"])
            data["schedule"] = schedule.model_dump(mode="json")
            ids = list(data.get("coalesced_job_ids", []))
            for candidate in candidates:
                if candidate["id"] == primary["id"]:
                    continue
                changed = c.execute(
                    "UPDATE monitoring_jobs SET status='COALESCED',result_ref=? WHERE id=? AND status='PENDING'",
                    (primary["id"], candidate["id"]),
                ).rowcount
                if changed:
                    ids.append(candidate["id"])
            data["coalesced_job_ids"] = sorted(set(ids))
            data["covered_schedule_kinds"] = sorted(
                {
                    candidate["data"]["schedule"]["schedule_kind"]
                    for candidate in candidates
                }
            )
            c.execute(
                "UPDATE monitoring_jobs SET data=? WHERE id=?",
                (canonical(data), primary["id"]),
            )
            return dict(primary, data=data)
