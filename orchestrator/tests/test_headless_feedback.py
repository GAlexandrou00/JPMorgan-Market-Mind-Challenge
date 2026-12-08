from copy import deepcopy
import pytest
from test_headless_transport import setup, reserve, output
from marketmind_orchestrator.proposal_pipeline.driver import AutomaticDriver
from marketmind_orchestrator.proposal_pipeline.feedback import (
    admit_correction,
    admit_worker_request,
)


def correction(task, **updates):
    return {
        "finding_id": "capture-fix",
        "severity": "MATERIAL",
        "evidence_refs": ["synthetic-original-capture"],
        "target_step": "A01",
        "input_hash": task["input_projection_hash"],
        "proposed_change_kind": "TARGET_CLARIFICATION",
        "proposed_input_patch_or_experiment": {
            "scope": "Q01",
            "changes": {"captured_fields": {"version": "corrected"}},
        },
        "scope_rationale": "Exact synthetic original capture correction",
        **updates,
    }


def test_driver_automatically_admits_and_applies_real_host_typed_input_correction(
    tmp_path,
):
    c, w, _, _ = setup(tmp_path, host=True)
    with c.store.connection(write=False) as sql:
        _, r = c._work(sql, w)
    r["host_steps"] = ["A01", "A02"]
    w = c.create(r, event_id="start-typed-feedback")["work_order_id"]

    class Host:
        def __init__(self):
            self.calls = 0

        def perform(self, task, delivery):
            if task["step_id"] == "A02":
                return {
                    "terminal_status": "CAPABILITY_UNAVAILABLE",
                    "output": {"status": "UNAVAILABLE"},
                }
            self.calls += 1
            return {
                "terminal_status": "COMPLETE",
                "output": {
                    "status": "CONDITIONAL",
                    "correction_requests": [correction(task)]
                    if self.calls == 1
                    else [],
                },
            }

    result = AutomaticDriver(c, Host()).run(w, output=tmp_path / "partial.json")
    assert (
        result["participant_intermediate_inputs"] == 0
        and result["status"] == "BLOCKED_CAPABILITY"
    )
    with c.store.connection(write=False) as sql:
        state, request = c._work(sql, w)
    assert request["questions"][0]["captured_fields"] == {"version": "corrected"}
    assert state["usage"]["host_requests"] == 3
    assert state["correction_counts"] and state["feedback_records"]
    assert result["export"]["packet"]["rows"][0]["answer"] is None


def test_feedback_cannot_override_final_cells_or_unowned_scope_or_stale_input(tmp_path):
    c, w, _, _ = setup(tmp_path, host=True)
    task = reserve(c, w)
    c.accept(
        task["task_id"], output(c, task, host=True), event_id="accept-feedback-parent"
    )
    bad = correction(task)
    bad["proposed_input_patch_or_experiment"]["changes"] = {"stakes": {"Q01": "2500"}}
    with pytest.raises(ValueError, match="calculated cells"):
        admit_correction(c, task["task_id"], bad, event_id="bad-stakes")
    with pytest.raises(ValueError, match="obsolete"):
        admit_correction(
            c,
            task["task_id"],
            correction(task, input_hash="0" * 64),
            event_id="stale-correction",
        )
    alternate = correction(task, proposed_change_kind="PREFERENCE_CHANGE_REQUEST")
    assert (
        admit_correction(c, task["task_id"], alternate, event_id="preference")["status"]
        == "UNAVAILABLE"
    )


def test_worker_request_is_bounded_scoped_and_never_implied_native_dispatch(tmp_path):
    c, w, _, _ = setup(tmp_path, host=True)
    task = reserve(c, w)
    c.accept(
        task["task_id"], output(c, task, host=True), event_id="accept-worker-parent"
    )
    request = {
        "parent_profile": "H1",
        "required_operations": [],
        "restricted_view_policy": "OFFICIAL_CAPTURE",
        "recursive": False,
    }
    first = admit_worker_request(c, task["task_id"], request, event_id="worker-1")
    assert first["status"] == "WORKER_CAPABILITY_UNAVAILABLE"
    second = admit_worker_request(
        c, task["task_id"], dict(request, recursive=True), event_id="worker-recursive"
    )
    assert second["status"] == "REJECTED"
    third = admit_worker_request(c, task["task_id"], request, event_id="worker-cap")
    assert third["status"] == "REJECTED"
    assert c.status(w)["usage"]["host_requests"] == 1
