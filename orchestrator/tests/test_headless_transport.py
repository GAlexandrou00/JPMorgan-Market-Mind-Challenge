"""Fault tests through the actual isolated task/claim/accept/CAS boundaries."""

from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import threading

import pytest

from marketmind_orchestrator.proposal_pipeline.contracts import HandlerResult
from marketmind_orchestrator.proposal_pipeline.coordinator import ProposalCoordinator
from marketmind_orchestrator.proposal_pipeline.fixtures import fixture
from marketmind_orchestrator.proposal_pipeline.registry import StepRegistry
from marketmind_orchestrator.proposal_pipeline.factory import default_manifest


class Clock:
    def __init__(self):
        self.value = datetime(2026, 11, 1, 12, tzinfo=timezone.utc)

    def __call__(self):
        return self.value.isoformat()


def setup(tmp_path, *, host=False, questions=1, budget=None, handler=None):
    clock = Clock()
    request = fixture(ten=False, clock=clock)["request"]
    if questions == 2:
        q = deepcopy(request["questions"][0])
        q["question_id"] = "Q02"
        q["target"]["question_id"] = "Q02"
        request["question_ids"].append("Q02")
        request["questions"].append(q)
    request["host_steps"] = ["A01"] if host else []
    if budget:
        request["budgets"] = budget
    calls = []

    def fn(ctx):
        calls.append((ctx.scope, ctx.step_id))
        return HandlerResult("ACCEPTED", {"scope": ctx.scope, "step": ctx.step_id})

    manifest = json.loads(default_manifest().read_text())
    registry = StepRegistry(
        manifest, {s["id"]: handler or fn for s in manifest["steps"]}
    )
    c = ProposalCoordinator(tmp_path / "state", tmp_path, registry, clock=clock)
    w = c.create(request, event_id="create")
    return c, w["work_order_id"], clock, calls


def reserve(c, w, event="next"):
    r = c.next(w, expected_revision=c.status(w)["revision"], event_id=event)
    return c.claim(
        r["task"]["task_id"],
        host_ref="test-host",
        event_id="claim:" + r["task"]["task_id"],
    )


def output(c, t, *, complete=True, host=False):
    return {
        **{
            k: t[k]
            for k in (
                "task_id",
                "dispatch_hash",
                "claim_owner",
                "claim_nonce",
                "lease_generation",
                "attempt_generation",
                "cancellation_epoch",
            )
        },
        "started_at": c.clock(),
        "completed_at": c.clock(),
        "terminal_status": "COMPLETE" if complete else "TRANSPORT_FAILURE",
        "output": {"status": "ANALYSIS_COMPLETE"}
        if host
        else {"calculator": "RUN_MANDATORY"},
        "usage": {"input_tokens": None, "output_tokens": None},
    }


def test_duplicate_delivery_conflicting_event_and_no_approval(tmp_path):
    c, w, clock, calls = setup(tmp_path)
    first = c.next(w, expected_revision=0, event_id="dispatch")
    assert c.next(w, expected_revision=0, event_id="dispatch") == first
    with pytest.raises(ValueError, match="Conflicting event"):
        c.next(w, expected_revision=1, event_id="dispatch")
    t = c.claim(first["task"]["task_id"], host_ref="host", event_id="claim")
    accepted = c.accept(t["task_id"], output(c, t), event_id="accept")
    assert c.accept(t["task_id"], output(c, t), event_id="accept") == accepted
    assert calls == [("Q01", "A01")]
    with c.store.connection(write=False) as sql:
        tables = {
            r[0]
            for r in sql.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        assert not tables & {"approvals", "forecasts", "workflow"}


def test_completed_staging_survives_acceptance_rollback_and_restart_without_recompute(
    tmp_path, monkeypatch
):
    c, w, clock, calls = setup(tmp_path)
    task = reserve(c, w)
    response = output(c, task)
    original = c.store.event

    def crash(connection, event_id, *args, **kwargs):
        if event_id == "accept-staged":
            raise RuntimeError("simulated crash before acceptance commit")
        return original(connection, event_id, *args, **kwargs)

    monkeypatch.setattr(c.store, "event", crash)
    with pytest.raises(RuntimeError, match="simulated crash"):
        c.accept(task["task_id"], response, event_id="accept-staged")
    assert calls == [("Q01", "A01")]
    assert c.status(w)["current_receipts"] == {}
    restarted = ProposalCoordinator(c.store.root, tmp_path, c.registry, clock=clock)
    assert restarted.recover_staged(task["task_id"])["status"] == "ACCEPTED"
    assert calls == [("Q01", "A01")]
    assert len(restarted.status(w)["current_receipts"]) == 1
    assert (
        restarted.accept(task["task_id"], response, event_id="accept-staged")["status"]
        == "ACCEPTED"
    )


def test_staged_result_cannot_survive_cancel_fence(tmp_path, monkeypatch):
    c, w, clock, calls = setup(tmp_path)
    task = reserve(c, w)
    response = output(c, task)
    original = c.store.event

    def crash(connection, event_id, *args, **kwargs):
        if event_id == "accept-staged":
            raise RuntimeError("simulated crash")
        return original(connection, event_id, *args, **kwargs)

    monkeypatch.setattr(c.store, "event", crash)
    with pytest.raises(RuntimeError):
        c.accept(task["task_id"], response, event_id="accept-staged")
    c.control(
        w, "cancel", expected_revision=c.status(w)["revision"], event_id="cancel-staged"
    )
    monkeypatch.setattr(c.store, "event", original)
    assert c.recover_staged(task["task_id"])["status"] == "STALE_REJECTED"
    assert c.status(w)["current_receipts"] == {} and calls == [("Q01", "A01")]


def test_cancel_late_result_is_quarantined_and_cannot_publish(tmp_path):
    c, w, clock, calls = setup(tmp_path)
    t = reserve(c, w)
    r = output(c, t)
    c.control(w, "cancel", expected_revision=c.status(w)["revision"], event_id="cancel")
    accepted = c.accept(t["task_id"], r, event_id="late")
    assert accepted["status"] == "STALE_REJECTED"
    assert calls == []
    assert c.status(w)["current_receipts"] == {}
    assert c.export(w, tmp_path / "partial.json")["packet"]["rows"][0]["answer"] is None


def test_independent_question_churn_does_not_reject_valid_result(tmp_path):
    c, w, clock, calls = setup(tmp_path, questions=2)
    q1 = reserve(c, w, "first")
    q2 = reserve(c, w, "second")
    assert q1["scope"] == "Q01" and q2["scope"] == "Q02"
    c.accept(q2["task_id"], output(c, q2), event_id="accept-q2")
    assert (
        c.accept(
            q1["task_id"], output(c, q1), event_id="accept-q1", expected_revision=0
        )["status"]
        == "ACCEPTED"
    )
    assert set(c.status(w)["current_receipts"]) == {"Q01:A01", "Q02:A01"}


def test_running_acceptance_fences_duplicate_and_cancellation(tmp_path):
    started = threading.Event()
    finish = threading.Event()
    count = []

    def handler(ctx):
        count.append(1)
        started.set()
        assert finish.wait(5)
        return HandlerResult("ACCEPTED", {"value": "calculated"})

    c, w, clock, calls = setup(tmp_path, handler=handler)
    t = reserve(c, w)
    r = output(c, t)
    with ThreadPoolExecutor(max_workers=2) as pool:
        pending = pool.submit(c.accept, t["task_id"], r, event_id="accept")
        assert started.wait(2)
        assert (
            c.accept(t["task_id"], r, event_id="accept")["status"]
            == "ACCEPTANCE_IN_PROGRESS"
        )
        c.control(
            w, "cancel", expected_revision=c.status(w)["revision"], event_id="cancel"
        )
        finish.set()
        out = pending.result(timeout=5)
    assert out["status"] == "STALE_REJECTED" and count == [1]
    assert c.status(w)["current_receipts"] == {}


def test_expired_lease_needs_owner_reconciliation_and_fences_old_attempt(tmp_path):
    c, w, clock, calls = setup(tmp_path)
    old = reserve(c, w)
    old_result = output(c, old)
    clock.value += timedelta(seconds=121)
    with pytest.raises(ValueError, match="owner must be reconciled"):
        c.retry(
            old["task_id"],
            reason_code="OWNER_RECONCILED_STOPPED",
            event_id="unsafe-retry",
        )
    c.retry(
        old["task_id"],
        reason_code="OWNER_RECONCILED_STOPPED",
        owner_stopped=True,
        event_id="reconciled",
    )
    replacement = reserve(c, w, "replacement")
    assert replacement["attempt_generation"] == 1
    assert (
        c.accept(old["task_id"], old_result, event_id="old-result")["status"]
        == "STALE_REJECTED"
    )
    assert (
        c.accept(replacement["task_id"], output(c, replacement), event_id="new-result")[
            "status"
        ]
        == "ACCEPTED"
    )


def test_durable_shared_budget_survives_retry_and_restart(tmp_path):
    c, w, clock, calls = setup(tmp_path, host=True, budget={"max_host_requests": 2})
    t = reserve(c, w)
    c.accept(t["task_id"], output(c, t, complete=False, host=True), event_id="failure")
    c.retry(t["task_id"], reason_code="TRANSPORT_FAILURE", event_id="retry")
    restarted = ProposalCoordinator(
        tmp_path / "state", tmp_path, c.registry, clock=clock
    )
    r = restarted.next(
        w,
        expected_revision=restarted.status(w)["revision"],
        event_id="next-after-restart",
    )
    assert r["status"] == "BUDGET_EXHAUSTED"
    assert restarted.status(w)["usage"]["host_requests"] == 1
    assert restarted.status(w)["usage"]["input_tokens"] is None


def test_compute_and_fetch_worst_case_reservations_before_work(tmp_path):
    c, w, clock, calls = setup(
        tmp_path,
        budget={"max_compute_seconds": 1, "max_external_fetches": 2, "max_bytes": 100},
    )
    r = c.next(w, expected_revision=0, event_id="over-compute")
    assert r["status"] == "BUDGET_EXHAUSTED" and calls == []
    # Separate live work order because exhaustion does not grant another allowance.
    second = tmp_path / "second"
    second.mkdir()
    c, w, clock, calls = setup(
        second, budget={"max_external_fetches": 10, "max_bytes": 100}
    )
    reservation = c.reserve_external(
        w, "source_00", max_bytes=80, event_id="reserve-fetch"
    )
    with pytest.raises(ValueError, match="byte"):
        c.reserve_external(w, "source_00", max_bytes=1, event_id="second-fetch")
    failed = c.finish_external(
        reservation["reservation_id"],
        actual_bytes=12,
        success=False,
        event_id="finish-fetch",
    )
    assert failed["status"] == "FAILED"
    assert (
        c.status(w)["usage"]["external_fetches"] == 1
        and c.status(w)["usage"]["bytes"] == 12
    )


def test_orphan_does_not_become_current_and_path_escape_rejected(tmp_path):
    c, w, clock, calls = setup(tmp_path)
    c.store.put({"fake_ready": True})
    report = c.store.recovery_report()
    assert report["verified_receipts"] == 0 and not report["automatic_relaunch"]
    assert c.status(w)["current_receipts"] == {}
    with pytest.raises(ValueError, match="outside authorized"):
        c.export(w, tmp_path.parent / "escape.json")
    symlink = tmp_path / "linked"
    symlink.symlink_to(tmp_path / "state", target_is_directory=True)
    with pytest.raises(ValueError, match="symlink"):
        c.export(w, symlink / "export.json")


def test_driver_reconciles_completed_local_lease_expiry_with_same_lifetime_budget(
    tmp_path,
):
    from marketmind_orchestrator.proposal_pipeline.driver import AutomaticDriver

    clock = Clock()
    count = []

    def completed(ctx):
        count.append(ctx.step_id)
        if len(count) == 1:
            clock.value += timedelta(seconds=601)
        return HandlerResult("ACCEPTED", {"scope": ctx.scope, "step": ctx.step_id})

    c, w, _, _ = setup(tmp_path, handler=completed)
    c.clock = clock
    with c.store.connection(write=False) as sql:
        _, request = c._work(sql, w)
    request["host_steps"] = ["A02"]
    w = c.create(request, event_id="lease-recovery-driver")["work_order_id"]
    result = AutomaticDriver(c, None).run(
        w, output=tmp_path / "partial-local-recovery.json"
    )
    status = c.status(w)
    assert result["recoveries"] == 1 and count == ["A01", "A01"]
    assert status["current_receipts"]["Q01:A01"]["current"]
    assert len(status["repairs"]) == 1 and sum(status["repairs"].values()) == 1
    assert result["participant_intermediate_inputs"] == 0
