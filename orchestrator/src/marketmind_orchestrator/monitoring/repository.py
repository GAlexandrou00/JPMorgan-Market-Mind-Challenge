"""Monitoring-domain append writer over Phase 6 exact-scope/CAS primitives.

No numerical/history/QMD paths are authorized. A Git-local flock serializes
cooperating writers even when their operational databases are different.
"""

from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
from .models import MonitoringEvidenceEvent, MonitoringRun, utc, clock
from marketmind_orchestrator.forecast_repository.schemas import (
    RepositoryWriteAuthorization,
    RepositoryUpdate,
)
from marketmind_orchestrator.forecast_repository.writes import (
    require_authorization,
    secret_check,
    atomic_replace,
)
from marketmind_orchestrator.runtime.store import canonical

NAMES = ("events.jsonl", "runs.jsonl", "state.json", "digest.md")
STATE_KEYS = {
    "schema_version",
    "last_successful_scan",
    "last_deep_sweep",
    "last_final_reconciliation",
    "seen_information",
    "fingerprints",
    "source_versions",
    "last_values",
}


def paths(number):
    return tuple(f"data/round_{number:02d}/monitoring/{name}" for name in NAMES)


def authorize(repo, number, *, commit=False, push=False):
    snapshot = repo.snapshot()
    return RepositoryWriteAuthorization(
        authorization_id=f"monitoring:{number}:{snapshot.head_sha}",
        expected_head=snapshot.head_sha,
        expected_branch=repo.git.branch,
        allowed_paths=paths(number),
        reason="Monitoring evidence only; no forecast/approval authority",
        allow_create=True,
        allow_modify=True,
        allow_commit=commit,
        allow_push=push,
    )


@contextmanager
def guard(repo):
    directory = Path(repo.git.run(["rev-parse", "--absolute-git-dir"]).decode().strip())
    lock = directory / "marketmind-monitoring.lock"
    if lock.is_symlink():
        raise ValueError("Unsafe monitoring writer lease")
    with lock.open("a+") as stream:
        fcntl.flock(stream.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(stream.fileno(), fcntl.LOCK_UN)


def history(repo, number):
    result = {}
    for name, model in [
        ("events.jsonl", MonitoringEvidenceEvent),
        ("runs.jsonl", MonitoringRun),
    ]:
        path = f"data/round_{number:02d}/monitoring/{name}"
        ref = repo.read_artifact(path)
        rows = repo.read_document(path).data if ref.exists else []
        result[name] = [
            model.model_validate(row).model_dump(mode="json") for row in rows
        ]
        key = "event_id" if name == "events.jsonl" else "run_id"
        if len({r[key] for r in rows}) != len(rows):
            raise ValueError("Duplicate monitoring history identities")
    return result


def validate_state(state):
    if set(state) != STATE_KEYS or state["schema_version"] != 1:
        raise ValueError("Monitoring state must preserve schema version 1")
    for key in ("last_successful_scan", "last_deep_sweep", "last_final_reconciliation"):
        if state[key]:
            utc(state[key])
    for key in ("seen_information", "fingerprints"):
        if not isinstance(state[key], list) or len(set(state[key])) != len(state[key]):
            raise ValueError("Invalid monitoring state identity list")
    if not isinstance(state["source_versions"], dict) or not isinstance(
        state["last_values"], dict
    ):
        raise ValueError("Invalid monitoring source state")
    return state


def read_state(repo, number):
    return validate_state(
        repo.read_document(f"data/round_{number:02d}/monitoring/state.json").data
    )


def assessment_records(repo, number):
    path = f"data/round_{number:02d}/monitoring/runs.jsonl"
    rows = repo.read_document(path).data if repo.read_artifact(path).exists else []
    return [
        run["notes"]["assessment"]
        for run in rows
        if isinstance(run.get("notes"), dict) and run["notes"].get("assessment")
    ]


def append_records(repo, auth, path, records, model, key):
    # Only this domain function may append protected histories; generic Phase 6
    # replace remains forbidden. Existing bytes are never rewritten.
    if path not in auth.allowed_paths or not path.endswith(
        ("/monitoring/events.jsonl", "/monitoring/runs.jsonl")
    ):
        raise ValueError("Outside monitoring append scope")
    require_authorization(repo, auth)
    ref = repo.read_artifact(path)
    old = repo.read_document(path).data if ref.exists else []
    existing = {row[key]: row for row in old}
    if len(existing) != len(old):
        raise ValueError("Duplicate history identity")
    for row in old:
        model.model_validate(row)
    pending = []
    for supplied in records:
        row = model.model_validate(supplied).model_dump(mode="json")
        if row[key] in existing:
            if canonical(existing[row[key]]) != canonical(row):
                raise ValueError("Conflicting monitoring record identity")
            continue
        if (
            utc(row["discovered_at"] if key == "event_id" else row["completed_at"])
            > clock()
        ):
            raise ValueError("No future evidence/heartbeat")
        existing[row[key]] = row
        pending.append(row)
    if not pending:
        return
    raw = ("".join(canonical(r) + "\n" for r in pending)).encode()
    secret_check(raw)
    repo.validate_artifact_versions((ref,), expected_head=auth.expected_head)
    _, target = repo.resolve_path(path, write=True)
    if target.parent.is_symlink():
        raise ValueError("Unsafe monitoring directory")
    target.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(target, os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW, 0o644)
    try:
        with os.fdopen(fd, "ab") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        # Never erase an uncertain append. Strict readers reject truncation;
        # retained spool supports manual inspection/recovery.
        raise


def persist(repo, number, bundle, *, policy="APPLY_AND_COMMIT"):
    if policy not in {"LOCAL_ONLY", "APPLY_AND_COMMIT", "APPLY_COMMIT_AND_PUSH"}:
        raise ValueError("Unknown monitoring publication policy")
    with guard(repo):
        auth = authorize(
            repo,
            number,
            commit=policy != "LOCAL_ONLY",
            push=policy == "APPLY_COMMIT_AND_PUSH",
        )
        _, _, snapshot = require_authorization(repo, auth)
        gitdir = Path(
            repo.git.run(["rev-parse", "--absolute-git-dir"]).decode().strip()
        )
        receipt_path = gitdir / "marketmind-monitoring-receipt.json"
        if receipt_path.is_symlink():
            raise ValueError("Unsafe monitoring receipt")
        receipt = json.loads(receipt_path.read_text()) if receipt_path.exists() else {}
        receipt_hashes = (
            receipt.get("hashes", {})
            if receipt.get("head") == auth.expected_head
            else {}
        )
        # A partial writer retry may own dirty monitoring paths. Unrecognized
        # monitoring dirt is refused too rather than committing user changes.
        for changed in snapshot.changed_paths:
            base = (
                repo.git.run(["show", f"HEAD:{changed}"])
                if repo.git.run(["ls-files", "--", changed])
                else b""
            )
            actual = (repo.root / changed).read_bytes()
            if hashlib.sha256(actual).hexdigest() == receipt_hashes.get(changed):
                continue
            if changed.endswith(("events.jsonl", "runs.jsonl")):
                if not actual.startswith(base):
                    raise ValueError("Unowned rewritten monitoring history")
                tail = actual[len(base) :].decode()
                owned = (
                    {r["event_id"] for r in bundle["events"]}
                    if changed.endswith("events.jsonl")
                    else {bundle["run"]["run_id"]}
                )
                key = "event_id" if changed.endswith("events.jsonl") else "run_id"
                if any(
                    json.loads(line)[key] not in owned for line in tail.splitlines()
                ):
                    raise ValueError("Unowned dirty monitoring history")
            elif hashlib.sha256(actual).hexdigest() != bundle.get(
                "applied_snapshot_hashes", {}
            ).get(changed):
                raise ValueError("Unowned dirty monitoring snapshot")
        base = f"data/round_{number:02d}/monitoring/"
        append_records(
            repo,
            auth,
            base + "events.jsonl",
            bundle["events"],
            MonitoringEvidenceEvent,
            "event_id",
        )
        append_records(
            repo, auth, base + "runs.jsonl", [bundle["run"]], MonitoringRun, "run_id"
        )
        records = history(repo, number)
        state = read_state(repo, number)
        for source_id, supplied in bundle.get("sources", {}).items():
            current = state["source_versions"].get(source_id, {})
            if not current.get("checked_at") or utc(supplied["checked_at"]) >= utc(
                current["checked_at"]
            ):
                state["source_versions"][source_id] = supplied
                if supplied.get("fingerprint"):
                    state["last_values"][source_id] = supplied.get("value")
        state["seen_information"] = sorted(
            {e["event_id"] for e in records["events.jsonl"]}
        )
        state["fingerprints"] = sorted(
            {e["information_fingerprint"] for e in records["events.jsonl"]}
        )
        runs = records["runs.jsonl"]
        for kind, key in [
            ("regular_48h", "last_successful_scan"),
            ("deep_7d", "last_deep_sweep"),
            ("final_reconciliation", "last_final_reconciliation"),
        ]:
            # Only full-round coverage advances round-level success timestamps.
            required = set(
                repo.get_round_context(number, allow_dirty=True).question_ids
            )
            groups = {}
            for run in runs:
                if not isinstance(run["notes"], dict):
                    continue
                if (
                    run["run_type"] == kind
                    or {
                        "regular_48h": "RECENT_WEB_SCAN",
                        "deep_7d": "DEEP_WEB_SWEEP",
                        "final_reconciliation": "PRELOCK_RECONCILIATION",
                    }[kind]
                    in run["notes"].get("covered_schedule_kinds", [])
                ) and run["status"] == "success":
                    group = run["notes"].get("reconciliation_id", run["run_id"])
                    groups.setdefault(group, []).append(run)
            complete = [
                group
                for group in groups.values()
                if required <= {q for r in group for q in r["completed_questions"]}
            ]
            if complete:
                state[key] = max(r["completed_at"] for g in complete for r in g)
        for run in runs:
            if (
                not isinstance(run["notes"], dict)
                or "monitoring_status" not in run["notes"]
            ):
                continue
            qid = run["targeted_questions"][0]
            state["source_versions"]["question:" + qid] = dict(
                status=run["notes"]["monitoring_status"],
                last_checked=run["completed_at"],
                assessment_id=(run["notes"].get("assessment") or {}).get("id"),
                run_id=run["run_id"],
                gaps=run["notes"].get("gaps", []),
            )
        validate_state(state)
        lines = [
            "# Monitoring digest",
            "",
            "Evidence monitoring never changes official forecasts.",
            "",
            "| Question | Status | Last checked | Gaps |",
            "| --- | --- | --- | --- |",
        ]
        for qid in repo.get_round_context(number, allow_dirty=True).question_ids:
            latest = state["source_versions"].get("question:" + qid, {})
            # Digest is plain Markdown, UI uses escaped structured metadata.
            lines.append(
                f"| {qid} | {latest.get('status', 'NOT_YET_MONITORED')} | {latest.get('last_checked', 'Never')} | {len(latest.get('gaps', []))} |"
            )
        updates = []
        for name, raw in [
            ("state.json", (canonical(state) + "\n").encode()),
            ("digest.md", ("\n".join(lines) + "\n").encode()),
        ]:
            ref = repo.read_artifact(base + name)
            updates.append(
                RepositoryUpdate(
                    path=base + name,
                    new_bytes=raw,
                    expected_content_version=ref.content_version,
                )
            )
        # Spool records ownership of these snapshot paths before replacement so
        # interrupted publication can be retried without accepting other dirt.
        bundle["applied_snapshot_paths"] = [u.path for u in updates]
        bundle["applied_snapshot_hashes"] = {
            u.path: hashlib.sha256(u.new_bytes).hexdigest() for u in updates
        }
        if bundle.get("_save"):
            bundle["_save"](bundle)
        repo.apply_authorized_writes(auth, updates)
        snapshot = repo.snapshot()
        atomic_replace(
            receipt_path,
            (
                canonical(
                    dict(
                        head=snapshot.head_sha,
                        hashes={
                            p: repo.read_artifact(p).content_sha256
                            for p in paths(number)
                        },
                    )
                )
                + "\n"
            ).encode(),
            0o600,
        )
        if policy != "LOCAL_ONLY" and not repo.snapshot().is_clean:
            repo.commit_authorized_changes(
                auth, "monitoring: record evidence and review for round " + str(number)
            )
        if policy == "APPLY_COMMIT_AND_PUSH":
            repo.push_authorized_head(authorize(repo, number, push=True))
    return bundle["run"]["run_id"]
