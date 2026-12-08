from copy import deepcopy
import pytest
from marketmind.models import PayoutDefinition
from marketmind.site_observations import (
    validate_outcome_observation,
    validate_entry_observation,
    reconcile_observed_payout,
    pair_original_outcome,
)
from marketmind.forecasting.law_store import content_hash


def records():
    observation = {
        "observation_id": "obs",
        "question_id": "Q01",
        "status": "RESOLVED",
        "value": "2",
        "unit": "count",
        "target_hash": "target",
        "vintage": "FIRST",
        "published_at": "2026-10-30T10:00:00Z",
        "observed_at": "2026-10-30T11:00:00Z",
        "evidence_refs": ["original:result"],
        "gross_payout": "3000",
    }
    entry = {
        "entry_id": "entry",
        "question_id": "Q01",
        "answer": "2",
        "stake": "1000",
        "confidence": None,
        "entered_at": "2026-10-28T21:00:00Z",
        "entry_status": "VERIFIED_ENTERED",
        "evidence_refs": ["original:entry"],
    }
    law = {
        "type": "discrete",
        "nodes": [{"value": "2", "weight": ".75"}, {"value": "5", "weight": ".25"}],
    }
    snapshot = {
        "question_id": "Q01",
        "target_hash": "target",
        "law": law,
        "law_hash": content_hash(law),
        "answer": "2",
        "stake": "1000",
        "computed_at": "2026-10-28T10:00:00Z",
        "checked_at": "2026-10-28T11:00:00Z",
        "delivered_at": "2026-10-28T12:00:00Z",
        "entered_at": entry["entered_at"],
        "lock_at": "2026-10-28T23:59:00Z",
        "clock_evidence_refs": ["journal:compute", "journal:review", "capture:entry"],
        "clock_evidence_class": "TRUSTED_ORIGINAL_RECEIPTS",
        "primary_loss": "LOG_MASS",
        "reporting_quantum": "1",
    }
    payout = PayoutDefinition.from_mapping(
        {
            "reference_stake": "1000",
            "bullseye_tolerance": "0",
            "partial_tolerance": "1",
            "bullseye_payout_at_reference_stake": "3000",
            "partial_payout_at_reference_stake": "1500",
            "miss_payout_at_reference_stake": "0",
            "scaling_confirmed": True,
            "scaling_rule": "proportional",
            "scaling_confirmation_source": "fixture:rule",
            "payout_semantics": "gross",
            "semantics_confirmation_source": "fixture:ledger",
        }
    )
    return observation, entry, snapshot, payout


def test_pending_zero_is_not_a_miss_and_cannot_be_scored():
    obs, entry, snap, payout = records()
    obs.update(status="PENDING", value="0", gross_payout="0")
    assert validate_outcome_observation(obs)["status"] == "PENDING"
    assert reconcile_observed_payout(obs, entry, payout)["event"] is None
    assert not pair_original_outcome(obs, entry, original_snapshot=snap)[
        "evaluation_eligible"
    ]


def test_exact_original_pair_and_payout_contradictions():
    obs, entry, snap, payout = records()
    pair = pair_original_outcome(obs, entry, original_snapshot=snap)
    assert pair["evaluation_eligible"] and float(pair["proper_loss"]) == pytest.approx(
        0.2876820724517809
    )
    assert reconcile_observed_payout(obs, entry, payout)["status"] == "MATCH"
    obs["gross_payout"] = "6000"
    result = reconcile_observed_payout(obs, entry, payout)
    assert (
        result["status"] == "CONTRADICTION"
        and result["difference"] == "3000"
        and result["bonus_status"] == "UNKNOWN"
    )


def test_missing_original_or_post_lock_check_never_uses_current_law():
    obs, entry, snap, payout = records()
    assert not pair_original_outcome(obs, entry, original_snapshot=None)[
        "evaluation_eligible"
    ]
    snap["checked_at"] = "2026-10-29T10:00:00Z"
    assert not pair_original_outcome(obs, entry, original_snapshot=snap)[
        "evaluation_eligible"
    ]
    snap["checked_at"] = None
    assert (
        "Unknown" in pair_original_outcome(obs, entry, original_snapshot=snap)["reason"]
    )


def test_proposal_and_changed_actual_entry_not_evidence_of_original_law():
    obs, entry, snap, payout = records()
    entry["entry_status"] = "PROPOSED"
    with pytest.raises(ValueError, match="Proposal"):
        validate_entry_observation(entry)
    entry["entry_status"] = "VERIFIED_ENTERED"
    entry["answer"] = "3"
    assert not pair_original_outcome(obs, entry, original_snapshot=snap)[
        "evaluation_eligible"
    ]
