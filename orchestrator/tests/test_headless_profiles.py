from pathlib import Path
import pytest
from marketmind_orchestrator.proposal_pipeline.profiles import (
    compile_profile,
    bind_tools,
    admit_worker,
)
from marketmind_orchestrator.proposal_pipeline.views import project_view, load_reference


def test_scientific_payload_and_actual_tools_exclude_raw_context():
    p = compile_profile("H3")
    payload = {
        "target": {
            "variable_id": "inflation",
            "physical_unit": "pp",
            "payout": "CANARY",
        },
        "payoff": {"reward": "CANARY"},
        "raw": "CANARY PAYOUT",
        "chat": "CANARY",
        "claims": [
            {
                "claim_id": "c",
                "value": "2",
                "text": "CANARY",
                "evidence_refs": ["snapshot:span"],
            }
        ],
        "observations": [{"value": "1", "stake": "CANARY"}],
    }
    view = project_view(p, payload)
    assert "CANARY" not in str(view["payload"])
    tools = bind_tools(
        p,
        {"read_view": lambda ref: payload},
        payload=payload,
        context_isolation="PAYOUT_BLIND_ENFORCED",
    )
    assert tools["read_view"](view["view_hash"]) == view["payload"]
    with pytest.raises(PermissionError):
        tools["read_view"]("/repo/raw.qmd")
    with pytest.raises(PermissionError):
        bind_tools(
            p,
            {"open_source": lambda x: x},
            payload=payload,
            context_isolation="PAYOUT_BLIND_ENFORCED",
        )
    with pytest.raises(PermissionError):
        bind_tools(p, {}, payload=payload)


def test_zero_tool_review_and_complete_mode_contract():
    assert (
        bind_tools(compile_profile("H5"), {}, context_isolation="PAYOUT_BLIND_ENFORCED")
        == {}
    )
    with pytest.raises(PermissionError):
        bind_tools(
            compile_profile("H5"),
            {"read_view": lambda x: x},
            context_isolation="PAYOUT_BLIND_ENFORCED",
        )
    h = compile_profile("H6")
    assert h.output_contract == "ProposalRecipe" and "READY protected" in h.instructions
    with pytest.raises(ValueError):
        compile_profile("H6", "AUTHORIZED_OPERATION")
    with pytest.raises(ValueError):
        compile_profile("H3", view_policy="PORTFOLIO")


def test_progressive_reference_hash_path_and_bounds(tmp_path):
    root = Path(__file__).parents[1] / "skills"
    r = load_reference(root, "marketmind-core", "references/headless-authority.md")
    assert r["sha256"] and r["bytes"] < 32768
    with pytest.raises(ValueError):
        load_reference(
            root,
            "marketmind-core",
            "references/headless-authority.md",
            expected_hash="old",
        )
    with pytest.raises(PermissionError):
        load_reference(root, "marketmind-core", "../source-quality/SKILL.md")
    with pytest.raises(ValueError):
        load_reference(
            root, "marketmind-core", "references/headless-authority.md", max_bytes=1
        )


def test_worker_cannot_expand_context_tools_or_cycle_budget():
    parent = compile_profile("H2")
    req = {
        "parent_profile": "H2",
        "required_operations": ["search"],
        "restricted_view_policy": parent.view_policy,
    }
    assert admit_worker(
        parent, req, used=0, remaining_requests=1, available_operations=["search"]
    )
    for patch in (
        {"recursive": True},
        {"required_operations": ["shell"]},
        {"restricted_view_policy": "PORTFOLIO"},
    ):
        with pytest.raises(PermissionError):
            admit_worker(
                parent,
                req | patch,
                used=0,
                remaining_requests=1,
                available_operations=["search"],
            )
    with pytest.raises(PermissionError):
        admit_worker(
            parent, req, used=2, remaining_requests=1, available_operations=["search"]
        )


def test_independent_review_keeps_scientific_parameter_basis_and_reporting():
    p = compile_profile("H5")
    payload = {
        "laws": [
            {
                "kind": "reported_v1",
                "latent": {
                    "kind": "student_mixture_v1",
                    "locations": ["0"],
                    "scales": ["1"],
                    "dfs": ["5"],
                    "weights": ["1"],
                },
                "quantum": "1",
            }
        ],
        "parameter_basis": [
            {
                "parameter_id": "scale",
                "value_or_distribution_ref": "1",
                "rationale": "Estimated from eligible earlier residuals",
            }
        ],
    }
    view = project_view(p, payload)
    assert view["payload"]["laws"][0]["latent"]["scales"] == ["1"]
    assert (
        view["payload"]["parameter_basis"][0]["rationale"]
        == "Estimated from eligible earlier residuals"
    )
    payload["parameter_basis"][0]["rationale"] = (
        "Choose this scale because it maximizes bullseye payout"
    )
    view = project_view(p, payload)
    assert "payout" not in str(view["payload"]).casefold()
    assert view["critical_omissions"] == ["parameter_basis.0.rationale"]


def test_protected_materializer_preserves_procedures_and_reference_drift(tmp_path):
    import shutil
    from marketmind_orchestrator.runtime.skills import materialize
    from marketmind_orchestrator.agents.handoff import HANDOFF_SPEC

    source = Path(__file__).parents[1] / "skills"
    root = tmp_path / "skills"
    shutil.copytree(source, root)
    text, before = materialize(HANDOFF_SPEC, root)
    assert "HANDOFF NOT READY" in text and "NO_OFFICIAL_FORECAST_WRITE" in text
    reference = root / "codex-handoff/references/protected-operation.md"
    reference.write_text(
        reference.read_text() + "\nExact protected-scope clarification.\n"
    )
    _, after = materialize(HANDOFF_SPEC, root)
    assert set(before) == set(HANDOFF_SPEC.required_skills) and before != after
