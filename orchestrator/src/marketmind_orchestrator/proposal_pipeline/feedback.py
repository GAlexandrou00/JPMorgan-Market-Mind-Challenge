"""Code-owned admission of bounded analytical corrections and worker requests."""

from __future__ import annotations
from .contracts import digest, exact_keys
from .profiles import compile_profile, admit_worker

CORRECTION_FIELDS = {
    "finding_id",
    "category",
    "severity",
    "subject_ref",
    "subject_hash",
    "evidence_refs",
    "field_paths",
    "statement",
    "decision_relevance",
    "requested_verification",
    "blocking_scope",
    "target_step",
    "input_hash",
    "proposed_change_kind",
    "proposed_input_patch_or_experiment",
    "expected_descendants",
    "scope_rationale",
}
REQUIRED_CORRECTION = {
    "finding_id",
    "severity",
    "evidence_refs",
    "target_step",
    "input_hash",
    "proposed_change_kind",
    "proposed_input_patch_or_experiment",
    "scope_rationale",
}
KINDS = {
    "SOURCE_FIX",
    "NEW_EVIDENCE",
    "TARGET_CLARIFICATION",
    "MODEL_EXPERIMENT",
    "REGIME_ALTERNATIVE",
    "IMPLEMENTATION_REPAIR",
    "CONFIDENCE_MAPPING",
    "FRONTIER_CHALLENGE",
    "PREFERENCE_CHANGE_REQUEST",
}


def validate_correction(value):
    exact_keys(value, CORRECTION_FIELDS, REQUIRED_CORRECTION)
    if (
        value["severity"] not in {"BLOCKING", "MATERIAL", "MINOR"}
        or value["proposed_change_kind"] not in KINDS
    ):
        raise ValueError("Unknown correction severity/kind")
    if (
        not value["finding_id"]
        or not isinstance(value["evidence_refs"], list)
        or not value["evidence_refs"]
        or not all(isinstance(x, str) and x for x in value["evidence_refs"])
    ):
        raise ValueError("Correction requires exact evidence and finding identity")
    if not isinstance(value["scope_rationale"], str) or not value["scope_rationale"]:
        raise ValueError("Correction scope rationale required")
    return value


def corrections(output):
    values = output.get("correction_requests", output.get("corrections", []))
    if not isinstance(values, list):
        raise ValueError("Typed correction list required")
    for value in values:
        validate_correction(value)
    return values


def workers(output):
    values = output.get("worker_requests", [])
    if not isinstance(values, list) or any(
        not isinstance(value, dict) for value in values
    ):
        raise ValueError("Typed worker request list required")
    return values


def admit_correction(coordinator, task_id, correction, *, event_id):
    validate_correction(correction)
    payload = digest(
        {"command": "admit_correction", "task_id": task_id, "correction": correction}
    )
    with coordinator.store.connection() as sql:
        old = coordinator.store.duplicate(sql, event_id, payload)
        if old is not None:
            return old
        import json

        row = sql.execute(
            "SELECT metadata FROM tasks WHERE id=?", (task_id,)
        ).fetchone()
        if row is None:
            raise ValueError("Unknown correction parent task")
        task = json.loads(row[0])
        w, request = coordinator._work(sql, task["work_order_id"])
        if task["status"] != "ACCEPTED" or task["kind"] != "HOST":
            raise ValueError(
                "Only a completed admitted analytical task can request correction"
            )
        target = correction["target_step"]
        if target not in coordinator.registry.steps:
            raise ValueError("Correction target responsibility unknown")
        patch = correction["proposed_input_patch_or_experiment"]
        status = "ADMITTED"
        reason = None
        if correction["proposed_change_kind"] in {
            "PREFERENCE_CHANGE_REQUEST",
            "IMPLEMENTATION_REPAIR",
            "FRONTIER_CHALLENGE",
        }:
            status = "UNAVAILABLE"
            reason = "Separate preference/construction/registered frontier experiment authority required"
            patch = None
        else:
            exact_keys(patch, {"scope", "changes"}, {"scope", "changes"})
            scope = patch["scope"]
            if scope not in {*request["question_ids"], *request.get("sources", {})}:
                raise ValueError(
                    "Correction scope outside configured question/source set"
                )
            if task["scope"] in request["question_ids"] and scope not in {
                task["scope"],
                *next(
                    q for q in request["questions"] if q["question_id"] == task["scope"]
                ).get("source_ids", []),
            }:
                raise ValueError("Question profile cannot correct an unrelated scope")
            if correction["input_hash"] not in {
                task["input_projection_hash"],
                coordinator._input_hash(f"{scope}:{target}", request),
            }:
                raise ValueError(
                    "Correction refers to obsolete/unmatched input version"
                )
            changes = patch["changes"]
            if not isinstance(changes, dict) or not changes:
                raise ValueError("Concrete typed input patch required")
            if set(changes) & {
                "stakes",
                "coins",
                "p_bullseye",
                "p_partial_only",
                "p_miss",
                "confidence_value",
                "policy",
                "authority_ref",
                "analysis_hash",
                "recipe_hash",
                "payoff_hash",
                "target_hash",
                "data_hash",
            }:
                raise ValueError(
                    "Correction cannot replace calculated cells, derived hashes or preference/authority"
                )
            if correction["proposed_change_kind"] in {
                "MODEL_EXPERIMENT",
                "REGIME_ALTERNATIVE",
            }:
                model = changes.get("model")
                if model and model.get("engine") not in {"E", "E2", "L", "D", "P"}:
                    raise ValueError("Unregistered model plugin unavailable")
                if changes.get("law") and not changes.get("parameter_basis"):
                    raise ValueError(
                        "New full-law judgment requires influential parameter basis"
                    )
        key = digest(
            [
                task["profile_id"],
                task["scope"],
                task.get("repair_key", task["input_projection_hash"]),
            ]
        )
        counts = w.setdefault("correction_counts", {})
        if counts.get(key, 0) >= w["budget"]["max_repairs_per_input"]:
            status = "UNAVAILABLE"
            reason = "Same-profile/input correction ceiling exhausted"
        counts[key] = counts.get(key, 0) + 1
        record = {
            "status": status,
            "reason": reason,
            "task_id": task_id,
            "finding_id": correction["finding_id"],
            "patch": None
            if patch is None
            else {
                "scope": patch["scope"],
                "changes": patch["changes"],
                "reason": correction.get("statement") or correction["scope_rationale"],
                "evidence_refs": correction["evidence_refs"],
            },
        }
        ref = coordinator.store.put(record)
        w.setdefault("feedback_records", []).append(ref)
        w["revision"] += 1
        coordinator._save(sql, w)
        return coordinator.store.event(
            sql, event_id, payload, record, w["work_order_id"], coordinator.clock()
        )


def admit_worker_request(coordinator, task_id, worker, *, event_id):
    import json

    payload = digest({"command": "admit_worker", "task_id": task_id, "worker": worker})
    with coordinator.store.connection() as sql:
        old = coordinator.store.duplicate(sql, event_id, payload)
        if old is not None:
            return old
        row = sql.execute(
            "SELECT metadata FROM tasks WHERE id=?", (task_id,)
        ).fetchone()
        if row is None:
            raise ValueError("Unknown worker parent")
        task = json.loads(row[0])
        w, request = coordinator._work(sql, task["work_order_id"])
        if task["status"] != "ACCEPTED" or task["kind"] != "HOST":
            raise ValueError("Worker request requires an accepted analytical parent")
        profile = compile_profile(task["profile_id"])
        key = digest(
            [
                task["profile_id"],
                task["scope"],
                task.get("repair_key", task["input_projection_hash"]),
            ]
        )
        counts = w.setdefault("worker_counts", {})
        used = counts.get(key, 0)
        remaining = (
            w["budget"]["max_host_requests"]
            - w["usage"]["host_requests"]
            - w["reserved"]["host_requests"]
        )
        try:
            admit_worker(
                profile,
                worker,
                used=used,
                remaining_requests=remaining,
                available_operations=task.get("allowed_operations", []),
            )
            status = "WORKER_CAPABILITY_UNAVAILABLE"
            reason = "No registered native fresh restricted worker execution port"
        except (ValueError, PermissionError) as error:
            status = "REJECTED"
            reason = str(error)
        counts[key] = used + 1
        record = {
            "status": status,
            "reason": reason,
            "task_id": task_id,
            "authority": "PROPOSAL_ONLY",
            "recursive_dispatch": False,
        }
        ref = coordinator.store.put(record)
        w.setdefault("feedback_records", []).append(ref)
        w["revision"] += 1
        coordinator._save(sql, w)
        return coordinator.store.event(
            sql, event_id, payload, record, w["work_order_id"], coordinator.clock()
        )
