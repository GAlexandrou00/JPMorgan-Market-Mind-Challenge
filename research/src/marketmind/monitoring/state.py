"""Validates monitoring state and event/run records, atomically saves snapshots and appends audit logs.

Versioned local state and append-only audit records; no inferred scan success.

Concurrent writes are refused by an exclusive local guard. Readers fail closed on
malformed/truncated logs. Atomic snapshots do not imply a cross-file transaction."""

from contextlib import contextmanager
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import tempfile

from ..models import timestamp

EVENT_STATUSES = {
    "new",
    "incorporated",
    "reviewed_not_material",
    "superseded",
    "invalid",
}
RUN_TYPES = {"regular_48h", "deep_7d", "final_reconciliation", "catalyst", "manual"}
RUN_STATUSES = {"success", "partial", "failed"}


def default_state():
    return {
        "schema_version": 1,
        "last_successful_scan": None,
        "last_deep_sweep": None,
        "last_final_reconciliation": None,
        "seen_information": [],
        "fingerprints": [],
        "source_versions": {},
        "last_values": {},
    }


def _schema(record):
    if (
        not isinstance(record, dict)
        or type(record.get("schema_version")) is not int
        or record["schema_version"] != 1
    ):
        raise ValueError("Unsupported or missing schema_version")


def _time(value, *, nullable=False):
    if value is None and nullable:
        return None
    parsed = timestamp(value)
    if parsed > datetime.now(timezone.utc):
        raise ValueError("Recorded timestamps cannot be in the future")
    return parsed


def validate_state(state):
    _schema(state)
    if set(state) != set(default_state()):
        raise ValueError("State keys must match schema version 1")
    for name in (
        "last_successful_scan",
        "last_deep_sweep",
        "last_final_reconciliation",
    ):
        _time(state[name], nullable=True)
    for name in ("seen_information", "fingerprints"):
        _strings(state[name], name)
    for name in ("source_versions", "last_values"):
        if not isinstance(state[name], dict):
            raise ValueError(f"{name} must be an object")
    _encode(state)
    return state


def _strings(values, label, *, nonempty=False):
    if (
        not isinstance(values, list)
        or (nonempty and not values)
        or any(not isinstance(s, str) or not s.strip() for s in values)
        or len(values) != len(set(values))
    ):
        raise ValueError(f"{label} must be a list of unique nonempty strings")


def _text(record, key, *, nullable=False):
    if key not in record or (record[key] is None and not nullable):
        raise ValueError(f"Missing {key}")
    if record[key] is not None and (
        not isinstance(record[key], str) or not record[key].strip()
    ):
        raise ValueError(f"{key} must be nonempty text")


def validate_event(record):
    _schema(record)
    for key in (
        "event_id",
        "source_type",
        "source_name",
        "headline",
        "summary",
        "status_reason",
    ):
        _text(record, key)
    for key in ("source_ref", "model_run_ref"):
        _text(record, key, nullable=True)
    discovered = _time(record.get("discovered_at"))
    published = _time(record.get("published_at"), nullable=True)
    if published is not None and published > discovered:
        raise ValueError("Publication cannot follow discovery")
    _strings(record.get("question_ids"), "question_ids", nonempty=True)
    if any(not re.fullmatch(r"Q\d{2}", q) for q in record["question_ids"]):
        raise ValueError("Question IDs must have QXX form")
    if record.get("status") not in EVENT_STATUSES or record.get("materiality") not in {
        "low",
        "medium",
        "high",
        "unclassified",
    }:
        raise ValueError("Invalid event status/materiality")
    if not isinstance(record.get("information_fingerprint"), str) or not re.fullmatch(
        r"[0-9a-f]{64}", record["information_fingerprint"]
    ):
        raise ValueError("SHA256 information fingerprint required")
    for key in ("old_value", "new_value", "notes"):
        if key not in record:
            raise ValueError(f"Missing {key}")
    _encode(record)
    return record


def validate_run(record):
    _schema(record)
    _text(record, "run_id")
    if (
        record.get("run_type") not in RUN_TYPES
        or record.get("status") not in RUN_STATUSES
    ):
        raise ValueError("Invalid run type/status")
    started, completed = (
        _time(record.get("started_at")),
        _time(record.get("completed_at")),
    )
    if record.get("scheduled_for") is not None:
        timestamp(record["scheduled_for"])
    if "scheduled_for" not in record or "notes" not in record:
        raise ValueError("scheduled_for and notes fields required")
    window = record.get("time_window")
    if not isinstance(window, dict) or set(window) != {"start", "end"}:
        raise ValueError("Time window requires start/end")
    begin, end = _time(window["start"]), _time(window["end"])
    if completed < started or begin > end or end > completed:
        raise ValueError("Invalid run/window chronology")
    for key in (
        "targeted_questions",
        "completed_questions",
        "attempted_sources",
        "succeeded_sources",
        "failed_sources",
    ):
        _strings(record.get(key), key)
    if any(
        not re.fullmatch(r"Q\d{2}", q)
        for q in record["targeted_questions"] + record["completed_questions"]
    ):
        raise ValueError("Question IDs must have QXX form")
    target, done = set(record["targeted_questions"]), set(record["completed_questions"])
    attempted, succeeded, failed = (
        set(record[k])
        for k in ("attempted_sources", "succeeded_sources", "failed_sources")
    )
    if not done <= target or succeeded & failed or succeeded | failed != attempted:
        raise ValueError("Run coverage/source sets inconsistent")
    if record["status"] == "success" and (
        not target or not attempted or done != target or failed
    ):
        raise ValueError("Success requires complete question/source checks")
    if record["status"] == "failed" and (done or succeeded):
        raise ValueError("Successful partial checks require partial status")
    _encode(record)
    return record


def _encode(record):
    return json.dumps(record, ensure_ascii=False, allow_nan=False, sort_keys=True)


def _decode(text):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError(f"Duplicate JSON key: {key}")
            result[key] = value
        return result

    def constant(value):
        raise ValueError(f"Nonfinite JSON number: {value}")

    return json.loads(text, object_pairs_hook=pairs, parse_constant=constant)


@contextmanager
def _guard(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    lock = path.with_name(path.name + ".lock")
    descriptor = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    try:
        yield
    finally:
        os.close(descriptor)
        lock.unlink()


def load_state(path):
    path = Path(path)
    return validate_state(
        _decode(path.read_text()) if path.exists() else default_state()
    )


def save_state(path, state):
    validate_state(state)
    path = Path(path)
    with _guard(path):
        descriptor, temporary = tempfile.mkstemp(
            prefix=path.name + ".", suffix=".tmp", dir=path.parent
        )
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
                stream.write(_encode(state) + "\n")
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)


def read_records(path, validator):
    path = Path(path)
    if not path.exists():
        return []
    raw = path.read_text(encoding="utf-8")
    if raw and not raw.endswith("\n"):
        raise ValueError("Truncated log; inspect before writing")
    return [validator(_decode(line)) for line in raw.splitlines()]


def _append(path, record, validator, id_key):
    validator(record)
    path = Path(path)
    with _guard(path):
        history = read_records(path, validator)
        if any(row[id_key] == record[id_key] for row in history):
            raise ValueError("Duplicate record ID; preserve existing history")
        with path.open("a", encoding="utf-8") as stream:
            stream.write(_encode(record) + "\n")
            stream.flush()
            os.fsync(stream.fileno())


def append_event(path, record):
    """Each entry has a unique ID. To record review, append a new entry referencing
    the earlier event in notes and retaining its information fingerprint.
    """
    _append(path, record, validate_event, "event_id")


def append_run(path, record):
    _append(path, record, validate_run, "run_id")
