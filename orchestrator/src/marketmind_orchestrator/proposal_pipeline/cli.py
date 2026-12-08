"""Lazy no-UI proposal command dispatch. All mutation roots are explicit."""

import argparse
import json
from pathlib import Path
from .contracts import canonical, digest


def bounded_delivery(answer, *, action, output=None, store=None):
    """The full canonical export stays on disk; the host gets a bounded view."""
    if action in {"replay", "drive", "export"}:
        envelope = answer if action == "export" else answer.get("export")
        if envelope is not None:
            result = (
                {}
                if action == "export"
                else {k: v for k, v in answer.items() if k != "export"}
            )
            manifest = {
                "path": str(output) if output else None,
                "canonical_sha256": digest(envelope),
                "bytes": len(canonical(envelope)),
                "accepted_package_ref": envelope.get("accepted_package_ref"),
                "status": envelope.get("status"),
                "chronology": envelope.get("chronology"),
            }
            result["export_manifest"] = manifest
            result["readable_markdown"] = envelope.get("readable_markdown")
            if len(canonical(result)) <= 128 * 1024:
                return result
    if len(canonical(answer)) <= 128 * 1024:
        return answer
    if store is None:
        raise ValueError("Oversized delivery requires an immutable artifact reference")
    reference = store.put(answer, limit=64 * 1024 * 1024)
    return {
        "status": answer.get("status"),
        "work_order_id": answer.get("work_order_id"),
        "artifact_ref": reference,
        "canonical_bytes": len(canonical(answer)),
        "question_ids": answer.get("question_ids"),
        "task_count": len(answer.get("tasks", [])),
        "current_receipt_count": len(answer.get("current_receipts", {})),
        "complete_representation": False,
        "reason": "Full artifact retained; this delivery is a bounded metadata view.",
    }


def main(argv=None):
    parser = argparse.ArgumentParser(prog="marketmind-orchestrator headless")
    parser.add_argument(
        "action",
        choices=[
            "preflight",
            "create",
            "plan",
            "next",
            "claim",
            "accept",
            "correct",
            "retry",
            "pause",
            "cancel",
            "resume",
            "status",
            "export",
            "replay",
            "drive",
            "recover",
            "collect",
        ],
    )
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--state-root", type=Path)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--request", type=Path)
    parser.add_argument("--capabilities", type=Path)
    parser.add_argument("--fixture")
    parser.add_argument("--work-order")
    parser.add_argument("--task")
    parser.add_argument("--host-ref", default="host-assisted-driver")
    parser.add_argument("--expect-revision", type=int)
    parser.add_argument("--event-id")
    parser.add_argument("--result", type=Path)
    parser.add_argument("--finding", type=Path)
    parser.add_argument("--source-id")
    parser.add_argument("--reason-code")
    parser.add_argument("--owner-stopped", action="store_true")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--kind", choices=["proposal"], default="proposal")
    parser.add_argument("--json", action="store_true")
    a = parser.parse_args(argv)
    if not a.workspace.is_absolute():
        parser.error("--workspace must be absolute")
    if a.action == "preflight":
        from .factory import default_manifest
        from .registry import StepRegistry
        from .handlers import base_handlers
        from .science import numerical_handlers

        registry = StepRegistry.load(
            a.manifest or default_manifest(), base_handlers() | numerical_handlers()
        )
        caps = json.loads(a.capabilities.read_text()) if a.capabilities else None
        from .capabilities import capability_challenge, validate_capability_manifest

        challenge = capability_challenge()
        capabilities_status = validate_capability_manifest(caps) if caps else None
        answer = {
            "schema_version": 1,
            "design_version": 3,
            "manifest_hash": registry.hash,
            "registered_handlers": len(registry.handlers),
            "state_opened": False,
            "ui_imported": False,
            "host_capabilities": caps,
            "live_host_verified": False,
            "capability_challenge": challenge,
            "capability_validation": capabilities_status,
            "missing_host_capabilities": "UNKNOWN" if caps is None else None,
        }
    else:
        if a.state_root is None or not a.state_root.is_absolute():
            parser.error("--state-root must be explicit and absolute")
        from .factory import create_coordinator

        c = create_coordinator(a.workspace, a.state_root, manifest=a.manifest)
        read = lambda p: json.loads(p.read_text())
        if (
            a.action
            in {
                "create",
                "next",
                "claim",
                "accept",
                "correct",
                "retry",
                "pause",
                "cancel",
                "resume",
                "replay",
                "collect",
            }
            and not a.event_id
        ):
            parser.error("--event-id is required")
        if a.action == "create":
            answer = c.create(read(a.request), event_id=a.event_id)
        elif a.action == "plan":
            answer = c.plan(a.work_order)
        elif a.action == "status":
            answer = c.status(a.work_order)
        elif a.action == "next":
            answer = c.next(
                a.work_order, expected_revision=a.expect_revision, event_id=a.event_id
            )
        elif a.action == "claim":
            answer = c.claim(a.task, host_ref=a.host_ref, event_id=a.event_id)
        elif a.action == "accept":
            answer = c.accept(
                a.task,
                read(a.result),
                expected_revision=a.expect_revision,
                event_id=a.event_id,
            )
        elif a.action == "correct":
            answer = c.correct(
                a.work_order,
                read(a.finding),
                expected_revision=a.expect_revision,
                event_id=a.event_id,
            )
        elif a.action == "retry":
            answer = c.retry(
                a.task,
                reason_code=a.reason_code,
                owner_stopped=a.owner_stopped,
                expected_revision=a.expect_revision,
                event_id=a.event_id,
            )
        elif a.action in {"pause", "cancel", "resume"}:
            answer = c.control(
                a.work_order,
                a.action,
                expected_revision=a.expect_revision,
                event_id=a.event_id,
            )
        elif a.action == "collect":
            import asyncio
            from .acquisition import collect_source

            answer = asyncio.run(
                collect_source(c, a.work_order, a.source_id, event_id=a.event_id)
            )
        elif a.action == "recover":
            answer = c.store.recovery_report()
        elif a.action == "export":
            answer = c.export(a.work_order, a.output)
        elif a.action == "drive":
            from .driver import AutomaticDriver

            answer = AutomaticDriver(c, None).run(a.work_order, output=a.output)
        else:
            from .driver import replay

            if a.fixture in {"builtin:one", "builtin:ten"}:
                from .fixtures import persisted_builtin

                f = persisted_builtin(c, a.fixture, event_id=a.event_id)
            else:
                f = read(Path(a.fixture))
            answer = replay(c, f, event_id=a.event_id, output=a.output)
    delivery = bounded_delivery(
        answer,
        action=a.action,
        output=a.output,
        store=c.store if a.action != "preflight" else None,
    )
    print(canonical(delivery).decode())
    return answer
