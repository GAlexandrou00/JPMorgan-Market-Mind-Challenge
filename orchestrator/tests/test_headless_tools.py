from pathlib import Path
import pytest
from marketmind_orchestrator.proposal_pipeline.contracts import HandlerContext
from marketmind_orchestrator.proposal_pipeline.fixtures import fixture
from marketmind_orchestrator.proposal_pipeline.profiles import compile_profile
from marketmind_orchestrator.proposal_pipeline.tools import attach_profile_tools


def test_real_attached_scientific_calculator_and_scoped_read(tmp_path):
    pytest.importorskip("marketmind")
    f = fixture(ten=False)
    request = f["request"]
    q = request["questions"][0]
    c = HandlerContext(request, "Q01", "I01", {}, tmp_path, "2026-11-01T10:00:00Z")
    payload = {
        "target": q["target"],
        "observations": q["rows"],
        "payoff": {"CANARY": "secret rewards"},
    }
    attached = attach_profile_tools(
        compile_profile("H3"),
        c,
        payload=payload,
        context_isolation="PAYOUT_BLIND_ENFORCED",
    )
    assert set(attached["tools"]) == {"read_view", "fit"}
    view = attached["view"]
    assert "CANARY" not in str(view["payload"])
    result = attached["tools"]["fit"]({"view_hash": view["view_hash"]})
    assert (
        result["calculator_id"] == "fit"
        and result["code_hash"]
        and result["acceptance_created"] is False
    )
    assert (
        result["result"]["fit_hash"]
        and result["result"]["law"]["law_ref"]["canonical_sha256"]
    )
    with pytest.raises(PermissionError):
        attached["tools"]["read_view"]("/tmp/raw.qmd")
    with pytest.raises(ValueError):
        attached["tools"]["fit"](
            {"view_hash": view["view_hash"], "shell": "run arbitrary code"}
        )


def test_review_has_no_attached_tool_even_when_context_has_code(tmp_path):
    request = {"questions": [{"question_id": "Q01", "target": {}}]}
    ctx = HandlerContext(request, "Q01", "K06", {}, tmp_path, "2026-11-01T10:00:00Z")
    attached = attach_profile_tools(
        compile_profile("H5"),
        ctx,
        payload={"target": {}},
        context_isolation="PAYOUT_BLIND_ENFORCED",
    )
    assert attached["tools"] == {}
    with pytest.raises(PermissionError):
        attach_profile_tools(
            compile_profile("H5"), ctx, payload={}, context_isolation="UNKNOWN"
        )
