from decimal import Decimal as D
import hashlib
import json
import zlib

import pytest

from marketmind.forecasting.law_store import LawStore, canonical_bytes
from marketmind.forecasting.proposal import (
    calculate_proposal_question,
    confidence_proposal,
    validate_calculation_vector,
    assemble_packet,
    validate_release_uses,
    validate_summary_claim,
    chronology,
)


def question():
    return dict(
        question_id="Q01",
        target_hash="target",
        data_hash="data",
        void_probability="0",
        void_parameter_basis=dict(
            parameter_id="void_probability",
            scope_model_hash="target",
            value_or_distribution_ref="0",
            units="probability",
            role="PUBLICATION_STATUS_PROBABILITY",
            basis="DESIGN_DEFAULT",
            estimator_or_prior_version="synthetic_v1",
            rationale="Synthetic fixture always publishes",
            integration_location="PUBLICATION_BRANCH",
        ),
        law={
            "type": "discrete",
            "nodes": [
                {"value": "0", "weight": ".57"},
                {"value": "1", "weight": ".22"},
                {"value": "10", "weight": ".21"},
            ],
        },
        answers=["0", "1"],
        decimal_places=0,
        payoff=dict(
            reference_stake="1000",
            bullseye_tolerance="0",
            partial_tolerance="1",
            bullseye_payout_at_reference_stake="3000",
            partial_payout_at_reference_stake="1500",
            miss_payout_at_reference_stake="0",
            scaling_confirmed=True,
            scaling_rule="proportional",
            scaling_confirmation_source="fixture:rule",
            payout_semantics="gross",
            semantics_confirmation_source="fixture:ledger",
        ),
        confidence=dict(
            prompt="How confident are you that your forecast lands within ±1?",
            event="PARTIAL_OR_BETTER",
            denominator="UNCONDITIONAL",
            void_probability="0",
            quantum="1",
            quantum_status="PROPOSED",
            prompt_evidence_ref="original:span:4",
            event_evidence_ref="checked:span:4",
        ),
    )


def test_actual_scoring_confidence_and_pending_vector():
    row = calculate_proposal_question(question())
    assert row["answer"] == "0" and row["confidence"]["value"] == "79"
    assert row["probabilities"] == dict(
        bullseye=".57", partial_only=".22", miss=".21", void="0"
    ) or {k: D(v) for k, v in row["probabilities"].items()} == dict(
        bullseye=D(".57"), partial_only=D(".22"), miss=D(".21"), void=D(0)
    )
    assert D(row["expected_net"]) == 1040
    assert row["stake"] is None and validate_calculation_vector([row])["vector_hash"]
    with pytest.raises(ValueError, match="mixed"):
        assemble_packet(
            [row],
            dict(question_vector_hash="old"),
            {},
            accepted_at="2026-10-30T10:00:00Z",
        )


def test_void_and_ambiguous_confidence():
    p = dict(bullseye=".5", partial_only=".3", miss=".1", void=".1")
    c = question()["confidence"] | dict(
        void_probability=".1", denominator="VALID_RESOLUTION"
    )
    result = confidence_proposal(p, c, law_hash="l", answer="a", scoring_hash="s")
    assert result["value"] == "89"
    c["denominator"] = "UNCONDITIONAL"
    assert (
        confidence_proposal(p, c, law_hash="l", answer="a", scoring_hash="s")["value"]
        == "80"
    )
    c["denominator"] = "UNKNOWN"
    assert (
        confidence_proposal(p, c, law_hash="l", answer="a", scoring_hash="s")["value"]
        is None
    )
    c.update(event="AMBIGUOUS", denominator="UNCONDITIONAL")
    assert (
        confidence_proposal(p, c, law_hash="l", answer="a", scoring_hash="s")["value"]
        is None
    )


def test_lossless_tail_codec_and_bomb(tmp_path):
    law = {
        "type": "discrete",
        "nodes": [
            {"value": "0", "weight": "0.999999999999999999999999999999"},
            {"value": "1000000", "weight": "1e-30"},
        ],
    }
    store = LawStore(tmp_path)
    ref = store.put(law)
    assert store.get(ref) == law
    assert store.view(ref)["atom_count"] == 2
    bad = ref | {"raw_bytes": 64 * 1024 * 1024 + 1}
    with pytest.raises(ValueError, match="bound"):
        store.get(bad)
    # Actual compressed oversized stream, rather than trusting manifest lengths.
    packed = zlib.compress(b" " * 10000)
    (tmp_path / (ref["canonical_sha256"] + ".zlib")).write_bytes(packed)
    bad = ref | {
        "stored_sha256": hashlib.sha256(packed).hexdigest(),
        "stored_bytes": len(packed),
    }
    with pytest.raises(ValueError):
        LawStore(tmp_path, max_decompressed_bytes=500).get(bad)


def test_release_download_is_not_assessment():
    release = dict(
        event_id="CPI",
        target_hash="target",
        materiality="CRITICAL",
        due_at="2026-09-01T10:00:00Z",
        claim_refs=["c"],
        disposition="UNASSESSED",
        available_at_status="KNOWN",
        acquisition_ref="downloaded",
        acquisition_status="ACQUIRED",
        affected_feature_or_branch_refs=[],
        rationale="Assessed source impact",
        reviewer_ref="independent-review",
        assessed_at="2026-09-02T10:00:00Z",
    )
    claims = {
        "c": dict(
            evidence_refs=["downloaded"],
            linked_model_inputs=[],
            available_at="2026-09-01T10:00:00Z",
        )
    }
    assert not validate_release_uses([release], claims, "2026-10-01T10:00:00Z")[
        "complete"
    ]
    release.update(
        disposition="USED_INPUT", affected_feature_or_branch_refs=["inflation"]
    )
    assert not validate_release_uses([release], claims, "2026-10-01T10:00:00Z")[
        "complete"
    ]
    claims["c"]["linked_model_inputs"] = ["inflation"]
    assert not validate_release_uses([release], claims, "2026-10-01T10:00:00Z")[
        "complete"
    ]
    assert validate_release_uses(
        [release], claims, "2026-10-01T10:00:00Z", {"inflation": ["c"]}
    )["complete"]


def test_late_verification_never_certifies_prelock():
    result = chronology(
        computed_at="2026-10-28T10:00:00Z",
        checked_at="2026-10-29T10:00:00Z",
        delivered_at="2026-10-28T20:00:00Z",
        lock_at="2026-10-28T23:59:00Z",
    )
    assert result == dict(
        pre_lock_verified=False, approval_known=False, entry_known=False
    )


def test_real_comparative_counterexample():
    rows = [
        dict(
            row_id="wed",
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
        claim_id="claim",
        metric_id="MAE",
        dataset_filter_id="six",
        candidate_refs=["persistence", "central"],
        row_refs=["wed", "other"],
        comparison_direction="LOWER",
        quantifier="ALL",
        tolerance="0",
    )
    with pytest.raises(ValueError, match="contradicts"):
        validate_summary_claim(claim, rows)
    claim["quantifier"] = "MIXED"
    assert validate_summary_claim(claim, rows)["generated_result"] == "MIXED"


def test_official_partial_prompt_rejects_wrong_bullseye_ast():
    q = question()
    q["confidence"]["event"] = "BULLSEYE"
    with pytest.raises(ValueError, match="contradicts"):
        calculate_proposal_question(q)
    q["confidence"].update(
        prompt="Confidence in your forecast", event="PARTIAL_OR_BETTER"
    )
    assert calculate_proposal_question(q)["confidence"]["value"] is None


def test_packet_does_not_upgrade_unresolved_numerical_precision():
    row = calculate_proposal_question(question())
    portfolio = dict(
        question_vector_hash=validate_calculation_vector([row])["vector_hash"],
        created_at="2026-10-30T10:00:00Z",
        allocation_hash="allocation",
        stakes={"Q01": "250"},
        allocation={"selected": {"status": "NUMERICAL_PRECISION_UNRESOLVED"}},
    )
    coverage = dict(
        complete=True,
        scan_started_at="2026-10-30T10:01:00Z",
        allocation_hash="allocation",
    )
    packet = assemble_packet(
        [row], portfolio, coverage, accepted_at="2026-10-30T10:02:00Z"
    )
    assert packet["readiness"] == "INCOMPLETE_NUMERICAL_PRECISION"
    assert packet["questions"][0]["stake"] == "250"
    portfolio["allocation"]["selected"]["status"] = "APPROXIMATE_WITH_BOUND"
    assert (
        assemble_packet([row], portfolio, coverage, accepted_at="2026-10-30T10:02:00Z")[
            "readiness"
        ]
        == "REVIEWED_CONDITIONAL"
    )
    portfolio["allocation"]["selected"]["status"] = "SOLVER_FAILED"
    assert (
        assemble_packet([row], portfolio, coverage, accepted_at="2026-10-30T10:02:00Z")[
            "readiness"
        ]
        == "INCOMPLETE_NUMERICAL"
    )
