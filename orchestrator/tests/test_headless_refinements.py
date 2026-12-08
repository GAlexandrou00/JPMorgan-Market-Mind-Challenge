"""Round4 adversaries at real registered handler/tool boundaries, not probe copies."""

from copy import deepcopy
from pathlib import Path
import pytest

pytest.importorskip("marketmind")
from marketmind_orchestrator.proposal_pipeline.contracts import (
    HandlerContext,
    semantic_target_hash,
)
from marketmind_orchestrator.proposal_pipeline.fixtures import fixture
from marketmind_orchestrator.proposal_pipeline.handlers import base_handlers
from marketmind_orchestrator.proposal_pipeline.science import numerical_handlers
from marketmind.forecasting.law_store import LawStore


def context(tmp_path, step, request=None, parents=None, scope="Q01"):
    return HandlerContext(
        request or fixture(ten=False)["request"],
        scope,
        step,
        parents or {},
        tmp_path,
        "2026-11-01T10:00:00Z",
    )


def dispatch(ctx):
    return (base_handlers() | numerical_handlers())[ctx.step_id](ctx)


def test_f02_download_and_wrong_model_edge_fail_actual_evidence_handler(tmp_path):
    request = fixture(ten=False)["request"]
    q = request["questions"][0]
    q["critical_events"] = [
        dict(
            event_id="september_CPI",
            due_at="2026-09-30T10:00:00Z",
            materiality="CRITICAL",
        )
    ]
    q["claims"] = [
        dict(
            claim_id="september",
            evidence_refs=["snapshot:september:CPI"],
            linked_model_inputs=["september_feature"],
            available_at="2026-09-30T10:00:00Z",
        )
    ]
    q["release_uses"] = [
        dict(
            event_id="september_CPI",
            due_at="2026-09-30T10:00:00Z",
            materiality="CRITICAL",
            disposition="USED_INPUT",
            claim_refs=["september"],
            affected_feature_or_branch_refs=["september_feature"],
            target_hash=semantic_target_hash(q["target"]),
            available_at_status="KNOWN",
            acquisition_ref="snapshot:september",
            acquisition_status="ACQUIRED",
            rationale="Exact release data used",
            reviewer_ref="independent-review",
            assessed_at="2026-10-01T10:00:00Z",
        )
    ]
    # Download+matching terms has no consumed numerical data edge.
    assert dispatch(context(tmp_path, "F06", request)).outcome == "INCOMPLETE"
    q["rows"][0].update(row_id="september_feature", claim_refs=["september"])
    assert dispatch(context(tmp_path, "F06", request)).outcome == "ACCEPTED"
    q["rows"][0]["available_at"] = "2026-11-01T10:00:00Z"
    assert dispatch(context(tmp_path, "F06", request)).outcome == "INCOMPLETE"
    q["rows"][0]["available_at"] = "2026-10-01T09:00:00Z"
    q["release_uses"][0]["claim_refs"].append("missing_claim")
    assert dispatch(context(tmp_path, "F06", request)).outcome == "INCOMPLETE"
    q["release_uses"][0]["claim_refs"].pop()
    q["release_uses"][0]["affected_feature_or_branch_refs"] = ["july_feature"]
    assert dispatch(context(tmp_path, "F06", request)).outcome == "INCOMPLETE"


def test_f07_wrong_official_elicited_event_rejected_by_decision_handler(tmp_path):
    request = fixture(ten=False)["request"]
    q = request["questions"][0]
    q["confidence"]["event"] = "BULLSEYE"
    with pytest.raises(ValueError, match="elicited event"):
        dispatch(context(tmp_path, "L06", request))


def test_f10_canonical_j05_codec_and_bounded_delivery(tmp_path):
    result = dispatch(context(tmp_path, "J05"))
    ref = result.output["law_ref"]
    store = LawStore((tmp_path / "laws").absolute())
    law = store.get(ref)
    assert len(law["values"]) == 11 and min(map(float, law["weights"])) > 0
    assert result.output["law_view"]["complete_representation"] is False
    assert result.output["law_view"]["law_ref"] == ref
    path = tmp_path / "laws" / (ref["canonical_sha256"] + ".zlib")
    path.write_bytes(path.read_bytes()[:-1])
    with pytest.raises(ValueError):
        store.get(ref)


def test_f11_comparative_prose_reconciled_by_r03_handler(tmp_path):
    request = fixture(ten=False)["request"]
    rows = [
        dict(
            row_id="wednesday",
            metric_id="MAE",
            dataset_filter_id="six",
            central="8.589729",
            persistence="8.650698",
        ),
        dict(
            row_id="other",
            metric_id="MAE",
            dataset_filter_id="six",
            central="9",
            persistence="8",
        ),
    ]
    claim = dict(
        claim_id="throughout",
        metric_id="MAE",
        dataset_filter_id="six",
        candidate_refs=["persistence", "central"],
        row_refs=["wednesday", "other"],
        comparison_direction="LOWER",
        quantifier="ALL",
        tolerance="0",
    )
    request["evaluation_corpus"] = {"summary_claims": [{"claim": claim, "rows": rows}]}
    with pytest.raises(ValueError, match="contradicts"):
        dispatch(context(tmp_path, "R03", request, scope="SYSTEM"))
    claim["quantifier"] = "MIXED"
    assert (
        dispatch(context(tmp_path, "R03", request, scope="SYSTEM")).output[
            "summary_claims_checked"
        ]
        == 1
    )


def test_f12_p04_succeeds_before_portfolio_but_p06_rejects_mixed_vector(tmp_path):
    request = fixture(ten=False)["request"]
    row = dispatch(context(tmp_path, "L06", request)).output
    parents = {"Q01:P02": {"output": {"calculation": row}}, "Q01:L06": {"output": row}}
    accepted = dispatch(context(tmp_path, "P04", request, parents))
    assert accepted.outcome == "ACCEPTED" and accepted.output["stake"] is None
    parents = {
        "Q01:P04": {"output": row},
        "ROUND:N06": {
            "output": {
                "question_vector_hash": "STALE",
                "stakes": {"Q01": "2500"},
                "allocation_hash": "old",
                "created_at": "2026-11-01T09:00:00Z",
            }
        },
        "Q01:P05": {
            "output": {"complete": True, "scan_started_at": "2026-11-01T09:30:00Z"}
        },
    }
    with pytest.raises(ValueError, match="mixed"):
        dispatch(context(tmp_path, "P06", request, parents, scope="ROUND"))
    tampered = deepcopy(row)
    tampered["confidence"]["value"] = "99"
    parents = {
        "Q01:P02": {"output": {"calculation": tampered}},
        "Q01:L06": {"output": tampered},
    }
    with pytest.raises(ValueError, match="hash mismatch"):
        dispatch(context(tmp_path, "P04", request, parents))


def test_f08_low_coin_gap_preserves_exact_argmax_and_does_not_waive_critical_release(
    tmp_path,
):
    request = fixture(ten=False)["request"]
    q = request["questions"][0]
    q.pop("model")
    q["law"] = {
        "type": "discrete",
        "nodes": [
            {"value": "0", "weight": ".50005"},
            {"value": "1", "weight": ".49995"},
        ],
    }
    q["answers"] = ["0", "1"]
    q["parameter_basis"] = [
        dict(
            parameter_id="weights",
            scope_model_hash=semantic_target_hash(q["target"]),
            value_or_distribution_ref=[".50005", ".49995"],
            units="probability",
            role="MIXTURE_WEIGHT",
            basis="JUDGMENT",
            rationale="Synthetic close-answer fixture",
            integration_location="OUTCOME_LAW",
        )
    ]
    calculated = dispatch(context(tmp_path, "L06", request)).output
    assert (
        calculated["answer"] == "0"
        and calculated["review_materiality"] == "LOW_DECISION_MATERIALITY"
    )
    from decimal import Decimal

    assert 0 < Decimal(calculated["next_answer_improvement_at_maximum_stake"]) <= 1
    routed = dispatch(context(tmp_path, "L04", request)).output
    assert routed["review_materiality"] == "LOW_DECISION_MATERIALITY"
    q["critical_events"] = [
        dict(
            event_id="changed-session-horizon",
            due_at="2026-10-01T10:00:00Z",
            materiality="CRITICAL",
        )
    ]
    assert dispatch(context(tmp_path, "F06", request)).outcome == "INCOMPLETE"


def test_r04_real_cost_matched_comparison_is_optional_empirical_evidence_not_permanent_noop(
    tmp_path,
):
    request = fixture(ten=False)["request"]
    assert (
        dispatch(context(tmp_path, "R04", request, scope="SYSTEM")).outcome
        == "NOT_APPLICABLE"
    )
    from marketmind.forecasting.proposal import content_hash

    law = {"type": "discrete", "nodes": [{"value": "0", "weight": "1"}]}
    row = dict(
        case_id="one",
        target_hash="t",
        information_cutoff="2026-10-01T09:00:00Z",
        information_hash="i",
        required_coverage_hash="c",
        allowance=dict(requests=1, bytes=100, compute_seconds=1, elapsed_seconds=10),
        usage=dict(requests=0, bytes=10, compute_seconds=0.1, elapsed_seconds=1),
        primary_loss="BRIER",
        metric_group="same-target",
        status="COMPLETE",
        law=law,
        actual="0",
        freeze_receipt=dict(
            journal_ref="synthetic-journal",
            accepted_at="2026-10-01T10:00:00Z",
            law_hash=content_hash(law),
        ),
        outcome_available_at="2026-10-02T10:00:00Z",
    )
    request["evaluation_corpus"] = {
        "shadow_comparison": {
            "mode": "FROZEN_REPLAY",
            "arms": ["BASE", "REVIEW"],
            "rows": [row | dict(arm_id="BASE"), row | dict(arm_id="REVIEW")],
        }
    }
    comparison = dispatch(context(tmp_path, "R04", request, scope="SYSTEM")).output[
        "comparison"
    ]
    assert (
        comparison["claim_scope"] == "FROZEN_MECHANICS_ONLY"
        and comparison["calibration_established"] is False
    )


def test_f01_real_coordinator_band_invalidation_reuses_science_but_changed_definition_rejects_old_law(
    tmp_path,
):
    from marketmind_orchestrator.proposal_pipeline.factory import create_coordinator
    from marketmind_orchestrator.proposal_pipeline.driver import (
        replay,
        AutomaticDriver,
        ReplayHost,
    )
    from marketmind_orchestrator.proposal_pipeline.contracts import canonical
    import hashlib

    value = fixture(ten=False)
    coordinator = create_coordinator(tmp_path, tmp_path / "state")
    first = replay(
        coordinator, value, event_id="f01-start", output=tmp_path / "first.json"
    )
    assert first["status"] == "PROPOSAL_CONDITIONAL"
    wid = first["work_order_id"]
    before = coordinator.status(wid)
    with coordinator.store.connection(write=False) as connection:
        original = coordinator.artifacts.resolve(
            coordinator._current(connection, wid)["Q01:H02"]["output"]
        )
    old_law = original["law"]
    source_id = value["request"]["questions"][0]["source_ids"][0]
    raw = deepcopy(value["request"]["sources"][source_id]["raw"])
    raw["questions"]["Q01"]["official_capture"]["payoff_display"][
        "bullseye_tolerance"
    ] = ".1"
    q = deepcopy(value["request"]["questions"][0])
    q["payoff"]["bullseye_tolerance"] = ".1"
    q["capture_binding"]["snapshot_hash"] = hashlib.sha256(canonical(raw)).hexdigest()
    from marketmind_orchestrator.proposal_pipeline.intake import critical_values

    q["independent_fields"] = critical_values(q)
    coordinator.correct(
        wid,
        {
            "scope": source_id,
            "changes": {"raw": raw},
            "reason": "Synthetic original band correction",
            "evidence_refs": ["new-original-capture"],
        },
        expected_revision=before["revision"],
        event_id="f01-source",
    )
    change = coordinator.correct(
        wid,
        {
            "scope": "Q01",
            "changes": {
                k: q[k] for k in ("payoff", "capture_binding", "independent_fields")
            },
            "reason": "Exact captured band changed",
            "evidence_refs": ["new-original-capture"],
        },
        expected_revision=coordinator.status(wid)["revision"],
        event_id="f01-band",
    )
    assert "Q01:L06" in change["invalidated"] and "ROUND:N06" in change["invalidated"]
    second = AutomaticDriver(coordinator, ReplayHost(value["host_outputs"])).run(
        wid, output=tmp_path / "second.json"
    )
    assert second["status"] == "PROPOSAL_CONDITIONAL"
    with coordinator.store.connection(write=False) as connection:
        after = coordinator.artifacts.resolve(
            coordinator._current(connection, wid)["Q01:H02"]["output"]
        )
    assert after["law"] == old_law and after["computed_at"] == original["computed_at"]
    target = deepcopy(q["target"])
    target["variable_id"] = "monthly_instead_of_annual_inflation"
    coordinator.correct(
        wid,
        {
            "scope": "Q01",
            "changes": {"target": target},
            "reason": "Same QID now a different scientific definition",
            "evidence_refs": ["target-correction"],
        },
        expected_revision=coordinator.status(wid)["revision"],
        event_id="f01-target",
    )
    assert (
        coordinator.status(wid)["current_receipts"].get("Q01:P04", {}).get("current")
        is not True
    )
    exported = coordinator.export(wid, tmp_path / "changed-target.json")
    assert (
        exported["accepted_package_ref"] is None
        and exported["packet"]["rows"][0]["answer"] is None
    )
