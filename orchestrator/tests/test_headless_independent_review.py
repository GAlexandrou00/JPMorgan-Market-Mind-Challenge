"""Independent fault probes; synthetic stores and bounded temporary paths only."""

from pathlib import Path
import pytest
from test_headless_transport import setup, reserve, output


def test_export_rejects_lexical_parent_traversal(tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    c, w, _, _ = setup(workspace)
    with pytest.raises(ValueError, match="outside authorized"):
        c.export(w, workspace / ".." / "outside-authorized-workspace.json")
    assert not (tmp_path / "outside-authorized-workspace.json").exists()


def test_cancelled_completed_worker_settles_existing_reservation_once(tmp_path):
    c, w, _, _ = setup(tmp_path, host=True)
    t = reserve(c, w)
    r = output(c, t, host=True)
    c.control(
        w, "cancel", expected_revision=c.status(w)["revision"], event_id="cancel-review"
    )
    assert (
        c.accept(t["task_id"], r, event_id="late-review")["status"] == "STALE_REJECTED"
    )
    status = c.status(w)
    assert status["reserved"]["host_requests"] == 0
    assert status["reserved"]["compute_seconds"] == 0
    assert status["usage"]["host_requests"] == 1
    assert status["current_receipts"] == {} and status["status"] == "CANCELLED"


def test_duplicate_callback_cannot_rewrite_accepted_task_terminal_state(tmp_path):
    c, w, _, _ = setup(tmp_path)
    t = reserve(c, w)
    r = output(c, t)
    c.accept(t["task_id"], r, event_id="first-accept-review")
    rejected = c.accept(t["task_id"], r, event_id="duplicate-distinct-event-review")
    assert rejected["status"] == "STALE_REJECTED"
    tasks = c.status(w)["tasks"]
    assert (
        next(x for x in tasks if x["task_id"] == t["task_id"])["status"] == "ACCEPTED"
    )
    assert len(c.status(w)["current_receipts"]) == 1


def test_late_oversize_fetch_settlement_preserves_terminal_cancellation(tmp_path):
    c, w, _, _ = setup(tmp_path)
    reservation = c.reserve_external(
        w, "source_00", max_bytes=10, event_id="reserve-external-review"
    )
    c.control(
        w,
        "cancel",
        expected_revision=c.status(w)["revision"],
        event_id="cancel-external-review",
    )
    c.finish_external(
        reservation["reservation_id"],
        actual_bytes=11,
        success=False,
        event_id="finish-external-review",
    )
    assert c.status(w)["status"] == "CANCELLED"
    with pytest.raises(ValueError, match="Cancellation is terminal"):
        c.control(
            w,
            "resume",
            expected_revision=c.status(w)["revision"],
            event_id="resume-cancelled-review",
        )


def test_failed_trusted_calculation_consumes_observed_or_reserved_compute(tmp_path):
    import time

    def failed_calculation(context):
        time.sleep(0.02)
        raise ValueError("Synthetic calculator failure after actual work")

    c, w, _, _ = setup(tmp_path, handler=failed_calculation)
    t = reserve(c, w)
    r = output(c, t)
    with pytest.raises(ValueError, match="Synthetic calculator"):
        c.accept(t["task_id"], r, event_id="failed-compute-attempt")
    failure = dict(r, terminal_status="TECHNICAL_FAILURE", output={})
    assert (
        c.accept(t["task_id"], failure, event_id="settle-failed-compute")["status"]
        == "FAILED"
    )
    status = c.status(w)
    assert status["reserved"]["compute_seconds"] == 0
    assert status["usage"]["compute_seconds"] >= 0.02


def test_declared_observable_hard_token_ceiling_is_enforced_on_accept(tmp_path):
    c, w, _, _ = setup(tmp_path, host=True)
    with c.store.connection(write=False) as sql:
        _, request = c._work(sql, w)
    request["capabilities"]["token_usage_enforceable"] = True
    request["budgets"] = {"input_tokens": 1, "output_tokens": 1}
    try:
        second = c.create(request, event_id="create-token-ceiling-review")[
            "work_order_id"
        ]
    except ValueError as error:
        # The present native host has no hard-token reservation adapter; an
        # asserted capability must not manufacture enforcement authority.
        assert "token" in str(error).lower()
        return
    t = reserve(c, second, event="next-token-ceiling-review")
    r = output(c, t, host=True)
    r["usage"] = {
        "input_tokens": 2,
        "output_tokens": 2,
        "provenance": "SYNTHETIC_OBSERVABLE_PROVIDER_USAGE",
    }
    try:
        c.accept(t["task_id"], r, event_id="accept-over-token-ceiling-review")
    except ValueError:
        return
    status = c.status(second)
    assert status["status"] == "BUDGET_EXHAUSTED"
    assert not status["current_receipts"]


def test_repair_ceiling_is_per_consumed_input_without_resetting_cycle_usage(tmp_path):
    c, w, _, _ = setup(tmp_path, host=True)
    for attempt in range(3):
        t = reserve(c, w, event=f"input-version-attempt-{attempt}")
        assert t["attempt_generation"] == attempt
        c.accept(
            t["task_id"],
            output(c, t, complete=False, host=True),
            event_id=f"input-version-failure-{attempt}",
        )
        if attempt < 2:
            c.retry(
                t["task_id"],
                reason_code="TRANSPORT_FAILURE",
                event_id=f"input-version-retry-{attempt}",
            )
    before = c.status(w)
    assert before["usage"]["host_requests"] == 3
    c.correct(
        w,
        {
            "scope": "Q01",
            "changes": {
                "captured_fields": {"new_definition": "explicit corrected capture"}
            },
            "reason": "Synthetic genuinely new consumed intake input",
            "evidence_refs": ["fixture:new-capture"],
        },
        expected_revision=before["revision"],
        event_id="new-intake-input-version",
    )
    fresh = reserve(c, w, event="first-new-input-attempt")
    assert fresh["attempt_generation"] == 0
    assert c.status(w)["usage"]["host_requests"] == 3


def test_stale_result_usage_cannot_reduce_the_lifetime_budget(tmp_path):
    c, w, _, _ = setup(tmp_path, host=True)
    t = reserve(c, w)
    r = output(c, t, host=True)
    c.correct(
        w,
        {
            "scope": "Q01",
            "changes": {"captured_fields": {"replacement": "new capture"}},
            "reason": "Synthetic replaced consumed input",
            "evidence_refs": ["fixture:new"],
        },
        expected_revision=c.status(w)["revision"],
        event_id="replace-before-late-usage",
    )
    r["usage"] = {"compute_seconds": -100, "input_tokens": None, "output_tokens": None}
    try:
        c.accept(t["task_id"], r, event_id="negative-stale-usage")
    except ValueError:
        pass
    status = c.status(w)
    assert status["usage"]["compute_seconds"] >= 0
    assert not status["current_receipts"]


def test_post_compute_lease_expiry_still_fences_acceptance(tmp_path):
    from datetime import timedelta
    from marketmind_orchestrator.proposal_pipeline.contracts import HandlerResult

    clock_box = {}

    def completes_after_lease(context):
        clock_box["clock"].value += timedelta(seconds=121)
        return HandlerResult("ACCEPTED", {"actual": "calculated"})

    c, w, clock, _ = setup(tmp_path, handler=completes_after_lease)
    clock_box["clock"] = clock
    t = reserve(c, w)
    r = output(c, t)
    result = c.accept(t["task_id"], r, event_id="lease-expired-after-compute")
    assert (
        result["status"] == "STALE_REJECTED"
        and "TIMING_OR_LEASE_REJECTED" in result["reasons"]
    )
    assert not c.status(w)["current_receipts"]


def test_skill_reference_drift_after_compute_cannot_attach_old_review(
    tmp_path, monkeypatch
):
    from marketmind_orchestrator.proposal_pipeline import profiles

    original = profiles.materialize_profile
    count = []

    def changed_after_dispatch_and_initial_gate(*args, **kwargs):
        guidance = original(*args, **kwargs)
        count.append(1)
        if len(count) >= 3:
            guidance = dict(guidance, instructions_hash="synthetic-new-reference-hash")
        return guidance

    monkeypatch.setattr(
        profiles, "materialize_profile", changed_after_dispatch_and_initial_gate
    )
    c, w, _, _ = setup(tmp_path, host=True)
    t = reserve(c, w)
    result = c.accept(
        t["task_id"], output(c, t, host=True), event_id="skill-drift-after-compute"
    )
    assert (
        result["status"] == "STALE_REJECTED"
        and "PROFILE_SKILL_DRIFT" in result["reasons"]
    )
    assert not c.status(w)["current_receipts"]


def test_host_final_scan_cannot_be_completed_by_an_unverified_coverage_string(tmp_path):
    from marketmind_orchestrator.proposal_pipeline.contracts import HandlerContext
    from marketmind_orchestrator.proposal_pipeline.fixtures import fixture
    from marketmind_orchestrator.proposal_pipeline.handlers import technical

    request = fixture(ten=False)["request"]
    request["adapter"] = "HOST_ASSISTED"
    at = "2026-11-01T12:00:00Z"
    portfolio = {
        "outcome": "CONDITIONAL",
        "receipt_id": "accepted-current-allocation",
        "accepted_at": at,
        "output": {"allocation_hash": "current-portfolio"},
    }
    ctx = HandlerContext(
        request,
        "Q01",
        "P05",
        {"ROUND:N06": portfolio},
        tmp_path,
        at,
        host_output={"coverage_ref": "unverified-made-up-source-check"},
    )
    result = technical(ctx)
    assert not result.output["complete"]
