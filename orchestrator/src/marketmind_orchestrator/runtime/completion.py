"""Read-only external submission evidence; never workflow approval authority.

A desktop audit may record an observed manual submission separately from the
app workflow. Exact submission/lock times remain unknown unless independently
verified. This record cannot write forecasts, approve, or submit anything.
"""

from decimal import Decimal
from datetime import datetime, timezone
from .store import version

KEY = "observed-round-completion:"


def record(store, number, evidence):
    if evidence.get("schema_version") != 1 or evidence.get("round_number") != number:
        raise ValueError("Invalid completion evidence schema or round")
    if evidence.get("status") != "CLOSED_MANUAL_SUBMISSION_OBSERVED":
        raise ValueError(
            "Only independently observed closed manual submissions qualify"
        )
    if (
        evidence.get("submission_actor") != "HUMAN_PARTICIPANT"
        or evidence.get("verification_actor") != "DESKTOP_UI_AUDITOR"
    ):
        raise ValueError(
            "Completion evidence requires distinct submission and verification actors"
        )
    observed = datetime.fromisoformat(evidence["observed_at"])
    if observed.tzinfo is None or observed > datetime.now(timezone.utc):
        raise ValueError("Invalid observation timestamp")
    rows = evidence.get("entries", [])
    if {row.get("question_id") for row in rows} != {
        f"Q{i:02d}" for i in range(1, 11)
    } or len(rows) != 10:
        raise ValueError("All ten entries must be present exactly once")
    for row in rows:
        if (
            not Decimal(str(row["stake"])).is_finite()
            or not 0 <= Decimal(str(row["stake"])) <= 2500
        ):
            raise ValueError("Invalid observed stake")
        if (
            not 0 <= Decimal(str(row["confidence"])) <= 100
            or not Decimal(str(row["answer"])).is_finite()
        ):
            raise ValueError("Invalid observed answer or confidence")
    if sum(Decimal(str(row["stake"])) for row in rows) != 10000:
        raise ValueError("Observed stakes must total 10000")
    if (
        evidence.get("exact_submitted_at") is not None
        or evidence.get("exact_official_lock_at") is not None
    ):
        raise ValueError(
            "This observation-only record must not infer exact submission or lock times"
        )
    digest = version("completion-evidence-v1", evidence)
    key = KEY + str(number)
    previous = store.get(key)
    if previous:
        saved = store.load_snapshot(previous)
        if version("completion-evidence-v1", saved["evidence"]) != digest:
            raise ValueError(
                "Conflicting completion evidence; preserve the original observation"
            )
        return previous
    token = store.snapshot(
        "observed-round-completion",
        number,
        None,
        {"evidence": evidence, "evidence_hash": digest},
    )
    return store.put_if_absent(key, token)


def get(app, number):
    token = app.store.get(KEY + str(number))
    if not token:
        return None
    saved = app.store.load_snapshot(token)
    if version("completion-evidence-v1", saved["evidence"]) != saved["evidence_hash"]:
        raise ValueError("Completion evidence integrity failed")
    return saved["evidence"] | {
        "version": token,
        "evidence_hash": saved["evidence_hash"],
    }


def require_open(app, number):
    if get(app, number):
        raise ValueError(
            "Round is closed with an observed manual submission; phase execution is disabled. Saved discussion and audit history remain available."
        )
