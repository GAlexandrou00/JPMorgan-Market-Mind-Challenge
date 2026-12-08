"""Single-start host driver; native host tools are an explicit injected port.

Replay uses recorded bounded analytical outputs through the identical acceptance
path. It never claims live research, human approvals or site entry.
"""

from __future__ import annotations
from copy import deepcopy
from typing import Protocol
from .contracts import TERMINAL, digest, now


class HostPort(Protocol):
    def perform(self, task: dict, view: dict) -> dict: ...


class ReplayHost:
    def __init__(self, recorded_outputs: dict, *, recover_once=()):
        self.outputs = deepcopy(recorded_outputs)
        self.recover_once = set(recover_once)

    def perform(self, task, view):
        if task["node"] in self.recover_once and task["attempt_generation"] == 0:
            return {
                "terminal_status": "TRANSPORT_FAILURE",
                "output": {},
                "actual_operations": [],
            }
        output = self.outputs.get(task["node"], self.outputs.get(task["step_id"]))
        if output is None:
            return {
                "terminal_status": "CAPABILITY_UNAVAILABLE",
                "output": {"status": "UNAVAILABLE"},
                "actual_operations": [],
            }
        # A unique recorded attempt is independent of the producer context, but
        # replay evidence is explicitly not proof of an actual live fresh session.
        output = deepcopy(output)
        if "independence" in output:
            output["independence"]["fresh_session_ref"] = (
                output["independence"].get("fresh_session_ref", task["node"])
                + ":"
                + task["task_id"]
            )
            output["independence"]["execution_kind"] = "REPLAY"
        return {
            "terminal_status": "COMPLETE",
            "output": output,
            "actual_operations": [
                {
                    "operation_id": "recorded_replay_delivery",
                    "receipt_ref": digest(view),
                    "execution_kind": "REPLAY",
                }
            ],
        }


class AutomaticDriver:
    def __init__(
        self,
        coordinator,
        host: HostPort | None,
        *,
        host_ref="host-driver",
        corrections=(),
        max_iterations=5000,
    ):
        self.coordinator = coordinator
        self.host = host
        self.host_ref = host_ref
        self.corrections = list(corrections)
        self.max_iterations = max_iterations

    def _event_seen(self, event_id):
        with self.coordinator.store.connection(write=False) as c:
            return (
                c.execute(
                    "SELECT 1 FROM events WHERE event_id=?", (event_id,)
                ).fetchone()
                is not None
            )

    def _correct(self, wid, status):
        for i, item in enumerate(self.corrections):
            event = f"driver-correction:{wid}:{i}"
            if self._event_seen(event):
                continue
            trigger = status["current_receipts"].get(item["after_node"])
            if trigger and trigger["current"]:
                self.coordinator.correct(
                    wid,
                    item["patch"],
                    expected_revision=status["revision"],
                    event_id=event,
                )
                return True
        return False

    def run(self, work_order, *, output=None):
        processed = 0
        recoveries = 0
        for _ in range(self.max_iterations):
            status = self.coordinator.status(work_order)
            if status["status"] in TERMINAL or status["status"] in {
                "PAUSED_USER",
                "PAUSED_USAGE_LIMIT",
            }:
                break
            completed = [
                t
                for t in status["tasks"]
                if t["status"] == "RUNNING"
                and t.get("staged_result_ref")
                and t.get("staged_host_result_ref")
            ]
            if completed:
                self.coordinator.recover_staged(completed[0]["task_id"])
                recoveries += 1
                continue
            if self._correct(work_order, status):
                continue
            next_result = self.coordinator.next(
                work_order,
                expected_revision=status["revision"],
                event_id=f"driver-next:{work_order}:{status['revision']}",
            )
            if "task" not in next_result:
                if next_result["status"] == "REVALIDATED_REUSE":
                    continue
                if next_result["status"] == "NO_ADMITTED_TASK":
                    break
                if next_result["status"] == "WAITING_HOST":
                    # Resume only unclaimed deliveries. Running/expired ownership
                    # is not treated as proof that the prior host stopped.
                    fresh = self.coordinator.status(work_order)
                    unclaimed = [
                        t for t in fresh["tasks"] if t["status"] == "WAITING_HOST"
                    ]
                    if not unclaimed:
                        break
                    task = unclaimed[0]
                else:
                    break
            else:
                task = next_result["task"]
            if task["step_id"] == "E02":
                with self.coordinator.store.connection(write=False) as connection:
                    _, request = self.coordinator._work(connection, work_order)
                source = request.get("sources", {}).get(task["scope"], {})
                if source.get("raw") is None and source.get("collector_spec"):
                    import asyncio
                    from .acquisition import collect_source

                    asyncio.run(
                        collect_source(
                            self.coordinator,
                            work_order,
                            task["scope"],
                            event_id="driver-source:" + task["task_id"],
                        )
                    )
                    # No external worker was launched; reconcile the obsolete reservation before replanning.
                    self.coordinator.abandon_unstarted(
                        task["task_id"],
                        event_id="driver-source-reconcile:" + task["task_id"],
                    )
                    continue
            if task["step_id"] == "P05":
                with self.coordinator.store.connection(write=False) as connection:
                    _, request = self.coordinator._work(connection, work_order)
                if request["adapter"] == "HOST_ASSISTED":
                    import asyncio
                    from .final_coverage import fresh_final_scan

                    scan = asyncio.run(
                        fresh_final_scan(
                            self.coordinator,
                            work_order,
                            task["scope"],
                            event_id="driver-final:" + task["task_id"],
                        )
                    )
                    if scan["status"] == "RERUN_REQUIRED":
                        self.coordinator.abandon_unstarted(
                            task["task_id"],
                            event_id="driver-final-reconcile:" + task["task_id"],
                        )
                        continue
                    if scan["status"] == "COMPLETE":
                        self.coordinator.attach_final_coverage(
                            work_order,
                            scan["coverage_refs"],
                            scan["allocation_hash"],
                            event_id="driver-final-attach:" + task["task_id"],
                        )
            if task["status"] in {
                "ACCEPTED",
                "FAILED",
                "INTERRUPTED",
                "STALE_REJECTED",
            }:
                break
            if task["kind"] == "HOST" and self.host is None:
                break
            claimed = self.coordinator.claim(
                task["task_id"],
                host_ref=self.host_ref,
                event_id=f"driver-claim:{task['task_id']}",
                lease_seconds=600 if task["kind"] == "DETERMINISTIC" else 120,
            )
            started = self.coordinator.clock()
            if claimed["kind"] == "HOST":
                view = self.coordinator.store.get(claimed["input_view_ref"])
                guidance = self.coordinator.store.get(claimed["instructions_ref"])
                delivery = {
                    "view": view,
                    "instructions": guidance["text"],
                    "loaded_references": guidance["loaded_references"],
                    "allowed_operations": claimed["allowed_operations"],
                    "instructions_hash": guidance["instructions_hash"],
                }
                response = self.host.perform(claimed, delivery)
            else:
                response = {
                    "terminal_status": "COMPLETE",
                    "output": {"calculator": "RUN_MANDATORY"},
                    "actual_operations": [
                        {
                            "operation_id": "trusted_registered_handler",
                            "step_id": claimed["step_id"],
                        }
                    ],
                }
            result = {
                k: claimed[k]
                for k in (
                    "task_id",
                    "dispatch_hash",
                    "claim_owner",
                    "claim_nonce",
                    "lease_generation",
                    "attempt_generation",
                    "cancellation_epoch",
                )
            }
            result.update(
                started_at=started,
                completed_at=self.coordinator.clock(),
                terminal_status=response["terminal_status"],
                output=response["output"],
                actual_operations=response.get("actual_operations", []),
                host_run_ref=f"{self.host_ref}:{claimed['task_id']}",
                usage={
                    "requests": 1 if claimed["kind"] == "HOST" else 0,
                    "input_tokens": None,
                    "output_tokens": None,
                    "provenance": "OBSERVED_HOST_REQUESTS_TOKENS_UNKNOWN",
                },
            )
            try:
                outcome = self.coordinator.accept(
                    claimed["task_id"],
                    result,
                    event_id=f"driver-accept:{claimed['task_id']}",
                )
            except (ValueError, KeyError, TypeError, ImportError) as exc:
                # Persist the technical failure through the same trusted boundary;
                # no malformed output becomes a successful analytical receipt.
                result["terminal_status"] = "TECHNICAL_FAILURE"
                result["output"] = {}
                outcome = self.coordinator.accept(
                    claimed["task_id"],
                    result,
                    event_id=f"driver-failure:{claimed['task_id']}",
                )
                outcome["failure_detail"] = str(exc)
            processed += 1
            if (
                outcome["status"] == "STALE_REJECTED"
                and claimed["kind"] == "DETERMINISTIC"
                and outcome.get("reasons") == ["TIMING_OR_LEASE_REJECTED"]
            ):
                # This synchronous trusted calculator has returned; its owned
                # child has exited. Retry only under the original lifetime and
                # shared same-input repair allowance. Never extend authority.
                try:
                    self.coordinator.retry(
                        claimed["task_id"],
                        reason_code="OWNER_RECONCILED_STOPPED",
                        event_id=f"driver-expired-local:{claimed['task_id']}",
                        owner_stopped=True,
                    )
                    recoveries += 1
                    continue
                except ValueError:
                    latest = self.coordinator.status(work_order)
                    if latest["status"] not in TERMINAL:
                        self.coordinator.next(
                            work_order,
                            expected_revision=latest["revision"],
                            event_id=f"driver-expired-stop:{claimed['task_id']}",
                        )
                    break
            if outcome["status"] == "ACCEPTED" and claimed["kind"] == "HOST":
                from .feedback import (
                    corrections,
                    workers,
                    admit_correction,
                    admit_worker_request,
                )

                for index, finding in enumerate(corrections(response["output"])):
                    decision = admit_correction(
                        self.coordinator,
                        claimed["task_id"],
                        finding,
                        event_id=f"driver-feedback:{claimed['task_id']}:{index}",
                    )
                    if decision["status"] == "ADMITTED":
                        latest = self.coordinator.status(work_order)
                        self.coordinator.correct(
                            work_order,
                            decision["patch"],
                            expected_revision=latest["revision"],
                            event_id=f"driver-feedback-apply:{claimed['task_id']}:{index}",
                        )
                for index, request in enumerate(workers(response["output"])):
                    admit_worker_request(
                        self.coordinator,
                        claimed["task_id"],
                        request,
                        event_id=f"driver-worker:{claimed['task_id']}:{index}",
                    )
            if outcome["status"] == "FAILED":
                if (
                    claimed["attempt_generation"]
                    >= status["budget"]["max_repairs_per_input"]
                ):
                    return {
                        "status": "INCOMPLETE_TECHNICAL_FAILURE",
                        "work_order_id": work_order,
                        "failure": outcome,
                        "processed_tasks": processed,
                        "recoveries": recoveries,
                        "export": self.coordinator.export(work_order, output)
                        if output
                        else None,
                    }
                if response["terminal_status"] in {
                    "CAPABILITY_UNAVAILABLE",
                    "USAGE_LIMIT",
                }:
                    break
                self.coordinator.retry(
                    claimed["task_id"],
                    reason_code="TRANSPORT_FAILURE"
                    if response["terminal_status"] == "TRANSPORT_FAILURE"
                    else "TECHNICAL_REPAIR",
                    event_id=f"driver-retry:{claimed['task_id']}",
                    owner_stopped=True,
                )
                recoveries += 1
        else:
            raise RuntimeError("Bounded driver iteration limit reached")
        final = self.coordinator.status(work_order)
        return {
            "status": final["status"],
            "work_order_id": work_order,
            "processed_tasks": processed,
            "recoveries": recoveries,
            "participant_intermediate_inputs": 0,
            "usage": final["usage"],
            "export": self.coordinator.export(work_order, output) if output else None,
        }


def replay(coordinator, fixture, *, event_id, output=None):
    request = fixture["request"]
    if request["adapter"] != "REPLAY":
        raise ValueError("Replay fixture must declare REPLAY")
    work = coordinator.create(request, event_id=event_id)
    host = ReplayHost(
        fixture.get("host_outputs", {}), recover_once=fixture.get("recover_once", [])
    )
    return AutomaticDriver(
        coordinator,
        host,
        host_ref="frozen-replay-host",
        corrections=fixture.get("corrections", []),
    ).run(work["work_order_id"], output=output)
