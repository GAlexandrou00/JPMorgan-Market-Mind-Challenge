"""Surface dated read-only site evidence without promoting it to formal records."""

from pathlib import Path
import re
from .storage import read_json


def latest_site_observation(root, round_number):
    folder = Path(root) / "data" / f"round_{round_number:02d}" / "observations"
    if not folder.exists():
        return None
    if folder.is_symlink():
        raise ValueError("Site observation folder cannot be a symlink")
    candidates = sorted(
        p
        for p in folder.iterdir()
        if re.fullmatch(r"results_review_[0-9]{8}\.json", p.name)
    )
    if not candidates:
        return None
    path = candidates[-1]
    if path.is_symlink():
        raise ValueError("Site observation cannot be a symlink")
    value = read_json(path.read_text())
    if (
        value.get("schema_version") != 1
        or value.get("round") != round_number
        or not isinstance(value.get("overview"), dict)
    ):
        raise ValueError("Invalid site observation identity/schema")
    if (
        value.get("source_is_competition_settlement") is not True
        or value.get("site_mutated") is not False
    ):
        raise ValueError("Expected explicitly read-only competition observation")
    return dict(
        reference=path.relative_to(Path(root)).as_posix(),
        observed_date=value.get("observed_date"),
        source=value.get("source"),
        overview=value["overview"],
        pending_questions=[
            r["question_id"]
            for r in value.get("questions", [])
            if r.get("event") == "pending"
        ],
        external_actuals_pending_settlement=[
            dict(question_id=r["question_id"], **r["external_resolution_evidence"])
            for r in value.get("questions", [])
            if r.get("event") == "pending" and r.get("external_resolution_evidence")
        ],
        formal_record_imported=False,
        warning="Read-only source observations; unknown official entry/lock/settlement times remain unknown. Formal ledgers and calibration below are separate.",
    )


def validate_outcome_observation(observation):
    """Validate a read-only capture without manufacturing a resolved result."""
    from .models import decimal, timestamp

    allowed = {
        "observation_id",
        "question_id",
        "status",
        "value",
        "unit",
        "target_hash",
        "vintage",
        "published_at",
        "observed_at",
        "evidence_refs",
        "gross_payout",
        "displayed_payout",
        "payout_semantics",
    }
    if not isinstance(observation, dict) or set(observation) - allowed:
        raise ValueError("Unknown outcome observation fields")
    if observation.get("status") not in {"PENDING", "RESOLVED", "VOID", "UNKNOWN"}:
        raise ValueError("Unknown outcome status")
    if not observation.get("question_id") or not observation.get("evidence_refs"):
        raise ValueError("Outcome identity and original evidence required")
    if observation["status"] == "RESOLVED":
        if any(
            observation.get(k) is None
            for k in ("value", "unit", "target_hash", "vintage")
        ):
            raise ValueError("Resolved target/value/unit/vintage required")
        decimal(observation["value"])
    for key in ("published_at", "observed_at"):
        if observation.get(key) is not None:
            timestamp(observation[key])
    for key in ("gross_payout", "displayed_payout"):
        if observation.get(key) is not None and decimal(observation[key]) < 0:
            raise ValueError("Observed payout cannot be negative")
    return dict(observation)


def validate_entry_observation(entry):
    """A proposal or missing capture never becomes an actual entered answer."""
    from .models import decimal, timestamp

    allowed = {
        "entry_id",
        "question_id",
        "answer",
        "stake",
        "confidence",
        "entered_at",
        "evidence_refs",
        "entry_status",
        "submission_snapshot",
    }
    if not isinstance(entry, dict) or set(entry) - allowed:
        raise ValueError("Unknown entry observation fields")
    if not entry.get("question_id") or not entry.get("evidence_refs"):
        raise ValueError("Original entry evidence required")
    if entry.get("entry_status") not in {"VERIFIED_ENTERED", "UNKNOWN"}:
        raise ValueError("Proposal is not evidence of entry")
    for key in ("answer", "stake", "confidence"):
        if entry.get(key) is not None:
            decimal(entry[key])
    if entry.get("stake") is not None and decimal(entry["stake"]) < 0:
        raise ValueError("Negative actual stake")
    if entry.get("entered_at") is not None:
        timestamp(entry["entered_at"])
    return dict(entry)


def reconcile_observed_payout(observation, entry, payout):
    """Match the actual pair with canonical scoring, preserving bonus contradictions."""
    from .models import decimal
    from .scoring import (
        classify_outcome,
        payout_for_event,
        gross_and_profit,
        UnsupportedMechanic,
    )

    observation = validate_outcome_observation(observation)
    entry = validate_entry_observation(entry)
    if observation["question_id"] != entry["question_id"]:
        raise ValueError("Cross-question outcome/entry pair")
    result = {
        "question_id": entry["question_id"],
        "status": "UNMATCHED",
        "event": None,
        "observed_gross": None,
        "observed_net": None,
        "modeled_gross": None,
        "difference": None,
        "bonus_status": "UNKNOWN",
        "evidence_refs": [*observation["evidence_refs"], *entry["evidence_refs"]],
    }
    if (
        observation["status"] != "RESOLVED"
        or entry.get("entry_status") != "VERIFIED_ENTERED"
        or entry.get("answer") is None
        or entry.get("stake") is None
    ):
        result["reason"] = (
            "Pending/void/unknown outcome or missing verified entry; no miss inferred"
        )
        return result
    stake = decimal(entry["stake"])
    event = classify_outcome(
        decimal(entry["answer"]), decimal(observation["value"]), payout
    )
    result["event"] = event
    gross = observation.get("gross_payout")
    if gross is None and observation.get("displayed_payout") is not None:
        semantics = observation.get("payout_semantics", "unknown")
        if semantics not in {"gross", "profit"}:
            result["reason"] = "Observed displayed payout semantics unknown"
            return result
        displayed = decimal(observation["displayed_payout"])
        gross = (
            displayed if semantics == "gross" or event == "miss" else displayed + stake
        )
    if gross is None:
        result["reason"] = "No matched observed payout"
        return result
    gross = decimal(gross)
    result.update(observed_gross=str(gross), observed_net=str(gross - stake))
    try:
        modeled_display = payout_for_event(payout, stake, event)
        modeled, _ = gross_and_profit(modeled_display, stake, event, payout)
    except UnsupportedMechanic:
        modeled = None
    if modeled is None:
        result.update(
            status="CONDITIONAL", reason="Modeled scaling/gross semantics unknown"
        )
    else:
        difference = gross - modeled
        result.update(
            status="MATCH" if difference == 0 else "CONTRADICTION",
            modeled_gross=str(modeled),
            difference=str(difference),
            reason=None
            if difference == 0
            else "Observed payout differs; do not force an unsupported bonus multiplier",
        )
    return result


def pair_original_outcome(observation, entry, *, original_snapshot):
    """Require the immutable original law and trusted pre-lock clocks for scoring."""
    from .models import decimal, timestamp
    from .forecasting.law_store import content_hash
    from .forecasting.proposal import resolve_law
    from .forecasting.model_validation import proper_loss

    observation = validate_outcome_observation(observation)
    entry = validate_entry_observation(entry)
    result = {
        "evaluation_eligible": False,
        "question_id": entry["question_id"],
        "original_law_hash": None,
        "proper_loss": None,
        "actual_entry": entry,
        "outcome": observation,
        "latest_law_substitution": False,
        "calibration_claimed": False,
        "sample_count": 0,
        "reason": None,
    }
    if observation["question_id"] != entry["question_id"]:
        raise ValueError("Outcome and entry identity mismatch")
    if (
        observation["status"] != "RESOLVED"
        or entry.get("entry_status") != "VERIFIED_ENTERED"
    ):
        result["reason"] = "No resolved outcome/verified original entry pair"
        return result
    if not original_snapshot:
        result["reason"] = "Immutable original submission snapshot unavailable"
        return result
    snap = original_snapshot
    required = {
        "question_id",
        "target_hash",
        "law",
        "law_hash",
        "answer",
        "stake",
        "computed_at",
        "checked_at",
        "delivered_at",
        "entered_at",
        "lock_at",
        "clock_evidence_refs",
        "clock_evidence_class",
        "primary_loss",
        "reporting_quantum",
    }
    if set(snap) - required or required - set(snap):
        raise ValueError("Incomplete or unknown original snapshot fields")
    if (
        snap["question_id"] != entry["question_id"]
        or snap["target_hash"] != observation["target_hash"]
    ):
        result["reason"] = "Original target identity mismatch"
        return result
    if any(
        entry.get(k) is None or decimal(entry[k]) != decimal(snap[k])
        for k in ("answer", "stake")
    ):
        result["reason"] = "Original law package differs from captured actual entry"
        return result
    if content_hash(snap["law"]) != snap["law_hash"]:
        raise ValueError("Original law content hash mismatch")
    result["original_law_hash"] = snap["law_hash"]
    clocks = ("computed_at", "checked_at", "delivered_at", "entered_at", "lock_at")
    if (
        any(snap.get(k) is None for k in clocks)
        or not snap["clock_evidence_refs"]
        or snap["clock_evidence_class"] != "TRUSTED_ORIGINAL_RECEIPTS"
    ):
        result["reason"] = (
            "Unknown/unverified original clocks; later verification cannot certify pre-lock completion"
        )
        return result
    c = {k: timestamp(snap[k]) for k in clocks}
    if (
        not c["computed_at"] <= c["checked_at"] <= c["delivered_at"] <= c["lock_at"]
        or c["entered_at"] > c["lock_at"]
    ):
        result["reason"] = (
            "Original calculation/check/delivery or entry occurred after lock"
        )
        return result
    if entry.get("entered_at") and timestamp(entry["entered_at"]) != c["entered_at"]:
        result["reason"] = "Actual entry clock conflicts with original snapshot"
        return result
    law = resolve_law(snap["law"])
    loss = proper_loss(
        law,
        observation["value"],
        kind=snap["primary_loss"],
        reporting_quantum=snap["reporting_quantum"],
    )
    from math import isfinite

    result.update(
        evaluation_eligible=True,
        proper_loss=str(loss) if isfinite(loss) else "INFINITE_IMPOSSIBLE_OUTCOME",
        primary_loss=snap["primary_loss"],
        sample_count=1,
        reason=None,
        distinction="One proper-score observation is not a calibrated model or policy lesson",
    )
    return result
