"""Independent critical-field extraction from the frozen original capture."""

from decimal import Decimal, InvalidOperation
import hashlib
import json
from .contracts import canonical, digest, exact_keys

TARGET_FIELDS = {
    "competition_id",
    "round_id",
    "question_id",
    "expression_AST",
    "resolver_selector",
    "physical_unit",
    "reporting_rule",
    "information_cutoff",
    "revision_policy",
    "calendar",
}
DISPLAY_FIELDS = {
    "reference_stake",
    "bullseye_tolerance",
    "partial_tolerance",
    "bullseye_payout_at_reference_stake",
    "partial_payout_at_reference_stake",
    "miss_payout_at_reference_stake",
    "bands",
}


def critical_values(question):
    values = {k: question.get("target", {}).get(k) for k in TARGET_FIELDS}
    values["payoff_display"] = {
        k: v for k, v in question.get("payoff", {}).items() if k in DISPLAY_FIELDS
    }
    values["confidence_prompt"] = question.get("confidence", {}).get("prompt")
    return values


def _equal(left, right):
    if isinstance(left, dict) and isinstance(right, dict):
        return set(left) == set(right) and all(_equal(left[k], right[k]) for k in left)
    if isinstance(left, (list, tuple)) and isinstance(right, (list, tuple)):
        return len(left) == len(right) and all(
            _equal(x, y) for x, y in zip(left, right)
        )
    if isinstance(left, bool) or isinstance(right, bool):
        return type(left) is type(right) and left == right
    if left is None or right is None:
        return left is right
    try:
        a, b = Decimal(str(left)), Decimal(str(right))
        return a.is_finite() and b.is_finite() and a == b
    except InvalidOperation:
        return left == right


def verify_capture(question, sources):
    binding = question.get("capture_binding")
    candidate = critical_values(question)
    base = {
        "critical_fields": sorted(candidate),
        "critical_conflicts": [],
        "missing_critical_fields": [],
        "extraction_status": "TRANSCRIBED",
        "independent_check_ref": None,
        "verification_basis": "SOURCE_CAPTURE_NOT_YET_INDEPENDENTLY_REEXTRACTED",
    }
    if not binding:
        return base
    exact_keys(
        binding,
        {"source_id", "snapshot_hash", "field_paths"},
        {"source_id", "snapshot_hash", "field_paths"},
    )
    sid = binding["source_id"]
    source = sources.get(sid)
    if source is None or sid not in question.get("source_ids", []):
        raise ValueError("Original capture outside question source scope")
    raw = source.get("raw")
    raw_bytes = raw.encode() if isinstance(raw, str) else canonical(raw)
    actual_hash = hashlib.sha256(raw_bytes).hexdigest()
    if binding["snapshot_hash"] != actual_hash:
        base["critical_conflicts"] = ["ORIGINAL_CAPTURE_HASH_CHANGED"]
        return base

    def pairs(items):
        result = {}
        for k, v in items:
            if k in result:
                raise ValueError("Duplicate original capture field")
            result[k] = v
        return result

    parsed = (
        json.loads(raw, parse_float=Decimal, object_pairs_hook=pairs)
        if isinstance(raw, str)
        else raw
    )
    paths = binding["field_paths"]
    if not isinstance(paths, dict):
        raise ValueError("Original field selectors required")
    missing = sorted(set(candidate) - set(paths))
    conflicts = []
    extracted = {}
    for key in sorted(set(candidate) & set(paths)):
        path = paths[key]
        if not isinstance(path, list) or any(
            not isinstance(x, (str, int)) or isinstance(x, bool) for x in path
        ):
            raise ValueError("Pure original-capture field selector required")
        value = parsed
        try:
            for part in path:
                value = value[part]
        except (KeyError, TypeError, IndexError):
            missing.append(key)
            continue
        extracted[key] = value
        if not _equal(value, candidate[key]):
            conflicts.append(key)
    independent = question.get("independent_fields", {})
    # Supplied independent extracts are compared with original bytes too; two
    # copies of a mistaken parsed object are not an independent source check.
    for key in set(independent) & set(extracted):
        if not _equal(independent[key], extracted[key]):
            conflicts.append(key + ":INDEPENDENT_EXTRACT")
    verified = (
        not missing
        and not conflicts
        and source.get("status") in {"SUCCESS", "UNCHANGED"}
    )
    return base | {
        "missing_critical_fields": sorted(set(missing)),
        "critical_conflicts": sorted(set(conflicts)),
        "extraction_status": "VERIFIED" if verified else "TRANSCRIBED",
        "independent_check_ref": digest(
            {
                "extractor": "frozen_capture_field_extractor_v1",
                "snapshot_hash": actual_hash,
                "paths": paths,
                "values": extracted,
            }
        )
        if verified
        else None,
        "capture_snapshot_hash": actual_hash,
        "capture_source_id": sid,
        "verification_basis": "CODE_REEXTRACTED_ORIGINAL_CAPTURE_FIELDS"
        if verified
        else "SOURCE_CAPTURE_CONFLICT_OR_MISSING_FIELDS",
    }
