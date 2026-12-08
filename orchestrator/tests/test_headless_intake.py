from copy import deepcopy
from pathlib import Path
import pytest
from marketmind_orchestrator.proposal_pipeline.contracts import HandlerContext
from marketmind_orchestrator.proposal_pipeline.fixtures import fixture
from marketmind_orchestrator.proposal_pipeline.handlers import intake, semantics
from marketmind_orchestrator.proposal_pipeline.factory import create_coordinator


def context(request, step, path, parents=None):
    return HandlerContext(
        request, "Q01", step, parents or {}, path, "2026-11-02T10:00:00Z"
    )


def test_wrong_round_or_question_identity_rejected_before_start_and_at_a01(tmp_path):
    r = fixture(ten=False)["request"]
    r["questions"][0]["target"]["round_id"] = "wrong-round"
    c = create_coordinator(tmp_path, tmp_path / "state")
    with pytest.raises(ValueError, match="Wrong round/question"):
        c.create(r, event_id="wrong-round")
    assert intake(context(r, "A01", tmp_path)).outcome == "INCOMPLETE"
    assert semantics(context(r, "C06", tmp_path)).outcome == "INCOMPLETE"
    assert not c.store.path.exists()


def test_supplied_independent_reference_is_not_verified_without_original_bound_check(
    tmp_path,
):
    r = fixture(ten=False)["request"]
    r["questions"][0].pop("capture_binding")
    q = r["questions"][0]
    assert q["independent_check_ref"] and q["independent_fields"]
    checked = intake(context(r, "A06", tmp_path))
    assert checked.outcome == "CONDITIONAL"
    assert checked.output["extraction_status"] == "TRANSCRIBED"
    assert checked.output["independent_check_ref"] is None


def test_a06_reextracts_original_and_detects_two_identical_wrong_copies(tmp_path):
    r = fixture(ten=False)["request"]
    q = r["questions"][0]
    baseline = intake(context(r, "A06", tmp_path))
    assert (
        baseline.outcome == "ACCEPTED"
        and baseline.output["extraction_status"] == "VERIFIED"
    )
    q["target"]["resolver_selector"]["field"] = "wrong-population"
    q["independent_fields"]["resolver_selector"] = deepcopy(
        q["target"]["resolver_selector"]
    )
    checked = intake(context(r, "A06", tmp_path))
    assert (
        checked.outcome == "INCOMPLETE"
        and "resolver_selector" in checked.output["critical_conflicts"]
    )
    parents = {"Q01:A06": {"step_id": "A06", "output": checked.output}}
    calendar = semantics(context(r, "C05", tmp_path, parents))
    ready = semantics(
        context(
            r,
            "C06",
            tmp_path,
            {"Q01:C05": {"step_id": "C05", "output": calendar.output}},
        )
    )
    assert ready.outcome == "INCOMPLETE" and not ready.output["scientific_readiness"]
