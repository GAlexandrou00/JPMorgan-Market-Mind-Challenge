"""Actual one-shot final acquisition occurrences bound to the current portfolio."""

from __future__ import annotations
from dataclasses import replace
import hashlib
import json
from pathlib import Path
from .contracts import canonical, digest, exact_keys, instant
from .store import ProposalStore

COVERAGE_FIELDS = {
    "schema_version",
    "record_type",
    "work_order_id",
    "question_id",
    "allocation_hash",
    "allocation_receipt_ref",
    "required_source_ids",
    "source_checks",
    "scan_started_at",
    "scan_completed_at",
    "cutoff",
    "complete",
}


def validate_final_coverage(reference, context, portfolio):
    """Validate actual broker receipts and clocks; a nonempty string proves nothing."""
    store = ProposalStore(context.state_root, context.state_root.parent)
    value = store.get(reference, limit=128 * 1024)
    exact_keys(value, COVERAGE_FIELDS, COVERAGE_FIELDS)
    if (
        value["schema_version"] != 1
        or value["record_type"] != "FinalCoverageOccurrence"
    ):
        raise ValueError("Unknown final coverage occurrence")
    if (
        value["question_id"] != context.scope
        or value["work_order_id"] != portfolio["work_order_id"]
        or value["allocation_hash"] != portfolio["output"].get("allocation_hash")
        or value["allocation_receipt_ref"] != portfolio["receipt_id"]
    ):
        raise ValueError("Final coverage binds a stale/different allocation or scope")
    expected = sorted(context.question.get("source_ids", []))
    if sorted(value["required_source_ids"]) != expected or len(
        value["required_source_ids"]
    ) != len(set(expected)):
        raise ValueError("Final coverage source membership mismatch")
    start, end = instant(value["scan_started_at"]), instant(value["scan_completed_at"])
    if (
        not instant(portfolio["accepted_at"])
        <= start
        <= end
        <= instant(context.accepted_at)
    ):
        raise ValueError("Final coverage does not follow current allocation")
    if value["cutoff"] != context.request["cutoff"]:
        raise ValueError("Final coverage cutoff changed")
    checks = value["source_checks"]
    if sorted(x["source_id"] for x in checks) != expected:
        raise ValueError("Incomplete/duplicate final source coverage")
    for check in checks:
        exact_keys(
            check,
            {
                "source_id",
                "acquisition_receipt_ref",
                "baseline_raw_sha256",
                "unchanged",
            },
            {
                "source_id",
                "acquisition_receipt_ref",
                "baseline_raw_sha256",
                "unchanged",
            },
        )
        receipt = store.get(check["acquisition_receipt_ref"])
        if receipt.get("receipt_hash") != digest(
            {k: v for k, v in receipt.items() if k != "receipt_hash"}
        ):
            raise ValueError("Acquisition receipt hash mismatch")
        if (
            receipt.get("source_id") != check["source_id"]
            or receipt.get("status") != "SUCCESS"
            or receipt.get("access_scope") != "ORIGINAL_BODY"
            or not start <= instant(receipt["checked_at"]) <= end
        ):
            raise ValueError("Failed, missing, stale or unmatched final acquisition")
        reservation = receipt.get("budget_reservation")
        if not reservation:
            raise ValueError("Final acquisition lacks pre-I/O cycle reservation")
        with store.connection(write=False) as sql:
            work = json.loads(
                sql.execute(
                    "SELECT metadata FROM work_orders WHERE id=?",
                    (value["work_order_id"],),
                ).fetchone()[0]
            )
        settled = work.get("external_reservations", {}).get(
            reservation["reservation_id"], {}
        )
        if (
            settled.get("status") != "COMPLETE"
            or settled.get("source_id") != check["source_id"]
        ):
            raise ValueError("Unreconciled final acquisition allowance")
        frozen = store.get(receipt["raw_ref"])
        raw = bytes.fromhex(frozen["hex"])
        if (
            len(raw) != frozen["size_bytes"]
            or hashlib.sha256(raw).hexdigest() != receipt["raw_sha256"]
            or frozen["raw_sha256"] != receipt["raw_sha256"]
        ):
            raise ValueError("Final raw body integrity failure")
        source = context.request["sources"][check["source_id"]]
        baseline = source.get("raw")
        baseline_bytes = (
            baseline.encode() if isinstance(baseline, str) else canonical(baseline)
        )
        if (
            check["baseline_raw_sha256"] != hashlib.sha256(baseline_bytes).hexdigest()
            or receipt["raw_sha256"] != check["baseline_raw_sha256"]
            or check["unchanged"] is not True
        ):
            raise ValueError("Material final source delta requires affected reruns")
        context.reads.add("artifact:" + check["acquisition_receipt_ref"])
    if value["complete"] is not True:
        raise ValueError("Final coverage occurrence incomplete")
    context.reads.add("artifact:" + reference)
    return value


async def fresh_final_scan(
    coordinator, work_order, question_id, *, event_id, fetch=None, resolver=None
):
    """Fetch once per current allocation version; do not recalculate unchanged laws."""
    from .sources import SourceBroker

    with coordinator.store.connection(write=False) as sql:
        work, request = coordinator._work(sql, work_order)
        current = coordinator._current(sql, work_order)
    portfolio = current.get("ROUND:N06")
    if (
        not portfolio
        or not coordinator._valid("ROUND:N06", request, current)
        or not portfolio["output"].get("allocation_hash")
    ):
        return {"status": "INCOMPLETE", "reason_code": "CURRENT_ALLOCATION_UNAVAILABLE"}
    questions = {q["question_id"]: q for q in request["questions"]}
    if question_id not in questions:
        raise ValueError("Question outside current work order")
    allocation_hash = portfolio["output"]["allocation_hash"]
    started = coordinator.clock()
    checks = {}
    changed = []
    missing = []
    broker = SourceBroker(
        coordinator.store,
        coordinator=coordinator,
        work_order=work_order,
        fetch=fetch,
        resolver=resolver,
        final=True,
    )
    # Every question's final occurrence shares the same immutable acquisition set.
    for sid in sorted(
        {s for q in request["questions"] for s in q.get("source_ids", [])}
    ):
        source = request["sources"][sid]
        specification = source.get("collector_spec")
        if not specification:
            missing.append(sid)
            continue
        previous = (
            coordinator.store.get(source["acquisition_receipt_ref"])
            if source.get("acquisition_receipt_ref")
            else None
        )
        receipt = await broker.acquire(
            specification,
            event_id="final-source:" + work_order + ":" + allocation_hash + ":" + sid,
            previous=previous,
        )
        receipt_ref = coordinator.store.put(receipt)
        baseline = source.get("raw")
        baseline_bytes = (
            baseline.encode() if isinstance(baseline, str) else canonical(baseline)
        )
        unchanged = (
            receipt.get("status") == "SUCCESS"
            and receipt.get("raw_sha256") == hashlib.sha256(baseline_bytes).hexdigest()
        )
        # Availability/vintage gates remain current even when bytes match.
        published = receipt.get("collector_observation", {}).get("published_at")
        if (
            published is not None
            and source.get("published_at") is not None
            and published != source["published_at"]
        ):
            unchanged = False
        checks[sid] = {
            "source_id": sid,
            "acquisition_receipt_ref": receipt_ref,
            "baseline_raw_sha256": hashlib.sha256(baseline_bytes).hexdigest(),
            "unchanged": unchanged,
        }
        if not unchanged:
            raw = (
                bytes.fromhex(coordinator.store.get(receipt["raw_ref"])["hex"]).decode(
                    "utf-8-sig"
                )
                if receipt.get("raw_ref")
                else None
            )
            changes = {
                "raw": raw,
                "status": "SUCCESS" if receipt["status"] == "SUCCESS" else "FAILED",
                "snapshot_hash": receipt.get("raw_sha256"),
                "checked_at": receipt["checked_at"],
                "published_at": published,
                "available_at": source.get("available_at"),
                "vintage_evidence": source.get("vintage_evidence", "UNKNOWN"),
                "acquisition_receipt_ref": receipt_ref,
                "raw_ref": receipt.get("raw_ref"),
                "error": receipt.get("collector_observation", {}).get("error"),
            }
            latest = coordinator.status(work_order)
            coordinator.correct(
                work_order,
                {
                    "scope": sid,
                    "changes": changes,
                    "reason": "Material final acquisition delta; affected descendants must rerun",
                    "evidence_refs": [receipt_ref],
                },
                expected_revision=latest["revision"],
                event_id=event_id + ":delta:" + sid,
            )
            changed.append(sid)
    if changed:
        return {"status": "RERUN_REQUIRED", "changed_sources": changed}
    if missing:
        return {
            "status": "INCOMPLETE",
            "reason_code": "FINAL_SOURCE_CAPABILITY_UNAVAILABLE",
            "source_ids": missing,
        }
    completed = coordinator.clock()
    refs = {}
    for qid, q in questions.items():
        occurrence = {
            "schema_version": 1,
            "record_type": "FinalCoverageOccurrence",
            "work_order_id": work_order,
            "question_id": qid,
            "allocation_hash": allocation_hash,
            "allocation_receipt_ref": portfolio["receipt_id"],
            "required_source_ids": sorted(q.get("source_ids", [])),
            "source_checks": [checks[s] for s in sorted(q.get("source_ids", []))],
            "scan_started_at": min(
                [
                    coordinator.store.get(x["acquisition_receipt_ref"])["checked_at"]
                    for x in checks.values()
                ],
                default=started,
            ),
            "scan_completed_at": completed,
            "cutoff": request["cutoff"],
            "complete": True,
        }
        refs[qid] = coordinator.store.put(occurrence, limit=128 * 1024)
    return {
        "status": "COMPLETE",
        "coverage_refs": refs,
        "allocation_hash": allocation_hash,
    }
