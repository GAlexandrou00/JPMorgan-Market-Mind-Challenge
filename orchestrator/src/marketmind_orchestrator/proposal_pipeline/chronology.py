"""Export chronology from accepted journals and the immutable package seal."""

from .contracts import instant


def classify_export(packet, current, request, *, exported_at, compatible):
    lock = request.get("official_lock", {})
    evidence = lock.get("evidence_ref") or lock.get("evidence_refs")
    known = (
        lock.get("status") in {"KNOWN", "VERIFIED", "EVIDENCED"}
        and lock.get("at") is not None
        and bool(evidence)
    )
    result = {
        "classification": "LOCK_OR_CLOCK_UNKNOWN",
        "official_lock_at": lock.get("at") if known else None,
        "lock_evidence_ref": evidence if known else None,
        "package_delivered_at": packet.get("delivered_at"),
        "exported_at": exported_at,
        "exported_after_lock": None,
        "approval_status": "UNKNOWN",
        "entry_status": "PROPOSED_NOT_ENTERED",
        "basis": "ACCEPTED_RECEIPT_JOURNALS_AND_IMMUTABLE_PACKAGE_SEAL",
        "historical_seal_rewritten": False,
    }
    if not known:
        return result
    deadline = instant(lock["at"])
    result["exported_after_lock"] = instant(exported_at) > deadline
    # P06's actual ancestor vector is the relevant packet's required check set;
    # later outcome-learning events cannot replace these original clocks.
    required = set()
    pending = ["ROUND:P06"]
    while pending:
        key = pending.pop()
        if key in required:
            continue
        required.add(key)
        receipt = current.get(key)
        if receipt:
            pending.extend(receipt.get("dependency_bindings", {}))
    clocks = []
    missing = []
    incomplete = []
    for key in sorted(required):
        receipt = current.get(key)
        if not receipt:
            missing.append(key)
            continue
        if receipt.get("outcome") in {"INCOMPLETE", "FAILED"}:
            incomplete.append(key)
        for field in ("computed_at", "checked_at", "accepted_at"):
            try:
                clocks.append(instant(receipt[field]))
            except (KeyError, TypeError, ValueError):
                missing.append(key + ":" + field)
    try:
        clocks.append(instant(packet["delivered_at"]))
    except (KeyError, TypeError, ValueError):
        missing.append("PACKAGE_DELIVERY_SEAL")
    result["unknown_clocks"] = missing
    result["incomplete_checks"] = incomplete
    if any(clock > deadline for clock in clocks):
        result["classification"] = "POST_LOCK_ANALYSIS"
    elif missing or not clocks:
        result["classification"] = "LOCK_OR_CLOCK_UNKNOWN"
    elif (
        not compatible
        or incomplete
        or packet.get("readiness") in {"INCOMPLETE", "STALE"}
    ):
        result["classification"] = "PRE_LOCK_INCOMPLETE"
    else:
        result["classification"] = "PRE_LOCK_VERIFIED"
    return result
