"""Automatic configured acquisition with shared budget and versioned attachment."""

from __future__ import annotations
import json
from .contracts import digest
from .sources import SourceBroker


async def collect_source(
    coordinator,
    work_order,
    source_id,
    *,
    event_id,
    final=False,
    fetch=None,
    resolver=None,
):
    attach_event = event_id + ":attach"
    with coordinator.store.connection(write=False) as c:
        existing = c.execute(
            "SELECT result_ref,work_order FROM events WHERE event_id=?", (attach_event,)
        ).fetchone()
        if existing:
            if existing["work_order"] != work_order:
                raise ValueError("Conflicting acquisition command identity")
            result = coordinator.store.get(existing["result_ref"])
            pointer = (
                coordinator.store.root
                / "source-command-results"
                / (digest(event_id + ":fetch") + ".json")
            )
            if not pointer.is_file() or pointer.is_symlink():
                raise ValueError("Acquisition recovery evidence unavailable")
            original = coordinator.store.get(
                json.loads(pointer.read_text())["receipt_ref"]
            )
            if original["source_id"] != source_id:
                raise ValueError("Conflicting source scope")
            return result
        work, request = coordinator._work(c, work_order)
    if source_id not in request.get("sources", {}):
        raise PermissionError("Source outside configured round plan")
    source = request["sources"][source_id]
    specification = source.get("collector_spec")
    if not specification:
        raise ValueError("Configured collector specification unavailable")
    if specification.get("source_id") != source_id:
        raise ValueError("Collector/source identity mismatch")
    previous = (
        coordinator.store.get(source["acquisition_receipt_ref"])
        if source.get("acquisition_receipt_ref")
        else None
    )
    broker = SourceBroker(
        coordinator.store,
        coordinator=coordinator,
        work_order=work_order,
        fetch=fetch,
        resolver=resolver,
        final=final,
    )
    receipt = await broker.acquire(
        specification, event_id=event_id + ":fetch", previous=previous
    )
    receipt_ref = coordinator.store.put(receipt)
    raw = None
    if receipt.get("raw_ref"):
        frozen = coordinator.store.get(receipt["raw_ref"])
        raw = bytes.fromhex(frozen["hex"]).decode("utf-8-sig")
    observed = receipt["collector_observation"]
    changes = {
        "raw": raw,
        "status": "SUCCESS" if receipt["status"] == "SUCCESS" else "FAILED",
        "snapshot_hash": receipt.get("raw_sha256"),
        "checked_at": receipt["checked_at"],
        "published_at": observed.get("published_at"),
        "available_at": source.get("available_at"),
        "vintage_evidence": source.get("vintage_evidence", "UNKNOWN"),
        "error": observed.get("error"),
        "acquisition_receipt_ref": receipt_ref,
        "raw_ref": receipt.get("raw_ref"),
    }
    # Access does not establish publication/availability. A known publisher clock
    # can establish availability only under the source plan's explicit rule.
    if source.get("availability_rule") == "AT_EVIDENCED_PUBLICATION" and observed.get(
        "published_at"
    ):
        changes["available_at"] = observed["published_at"]
    current = coordinator.status(work_order)
    return coordinator.correct(
        work_order,
        {
            "scope": source_id,
            "changes": changes,
            "reason": "Fresh configured source acquisition; original bytes frozen before parsing",
            "evidence_refs": [
                receipt_ref,
                *([receipt["raw_ref"]] if receipt.get("raw_ref") else []),
            ],
        },
        expected_revision=current["revision"],
        event_id=attach_event,
    )
