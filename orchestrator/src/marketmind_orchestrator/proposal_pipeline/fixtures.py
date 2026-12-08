"""Synthetic, frozen-evidence fixtures, never competition facts or calibrated laws."""

from copy import deepcopy
from datetime import timedelta
from .contracts import now, instant, semantic_target_hash

CUTOFF = "2026-10-30T09:00:00+00:00"


def fixture(*, ten=True, clock=now):
    count = 10 if ten else 1
    questions = []
    sources = {}
    for i in range(1, count + 1):
        qid = f"Q{i:02}"
        sid = f"source_{(i - 1) // 2:02}"
        kind = "D" if i % 3 == 1 else "E" if i % 3 == 2 else "E2"
        target = {
            "competition_id": "SYNTHETIC_MARKETMIND",
            "round_id": "replay_v3",
            "question_id": qid,
            "definition_version": "fixture_v1",
            "variable_id": f"synthetic_{i}",
            "expression_AST": {
                "op": "identity",
                "args": [
                    {
                        "component": "published_value",
                        "unit": "count" if kind in {"D", "E2"} else "unit",
                    }
                ],
            },
            "resolver_selector": {
                "publisher": "SYNTHETIC_FIXTURE",
                "table": "questions",
                "row": qid,
                "field": "published_value",
            },
            "physical_unit": "count" if kind in {"D", "E2"} else "unit",
            "scale": "1",
            "sign": 1,
            "information_cutoff": CUTOFF,
            "reporting_rule": {
                "kind": "EXACT_DISCRETE" if kind in {"D", "E2"} else "ROUND",
                **({"quantum": "1"} if kind == "E" else {}),
                "status": "VERIFIED",
                "tie_rule": "HALF_UP",
                "evidence_refs": [f"{sid}:reporting"],
            },
            "physical_support": ["0", "10"]
            if kind == "D"
            else ["0", None]
            if kind == "E2"
            else [None, None],
            "revision_policy": "FIRST_PUBLICATION",
            "observation_period": "SYNTHETIC_FUTURE_PERIOD",
            "publication_clock": "SYNTHETIC_09_00_UTC",
            "exact_wording_ref": f"{sid}:wording:{qid}",
            "calendar": {
                "timezone": "UTC",
                "session_count": 5,
                "class": "SYNTHETIC_FIXED_SESSIONS",
            },
        }
        if kind == "D":
            inputs = {
                "observations": [str((j * 7 + i) % 4 + 3) for j in range(30)],
                "support": [str(j) for j in range(0, 11)],
            }
            family = "F3"
            answers = [str(j) for j in range(0, 11)]
        elif kind == "E":
            inputs = {
                "responses": [str((j * 7 + i) % 11 - 5) for j in range(36)],
                "reporting_quantum": "1",
            }
            family = "F2"
            answers = [str(j) for j in range(-8, 9)]
        else:
            inputs = {"counts": [str((j * 5 + i) % 7 + 8) for j in range(20)]}
            family = "F4"
            answers = [str(j) for j in range(0, 25)]
        model = {
            "engine": kind,
            "inputs": inputs,
            "family": family,
            "frequency": "monthly",
            "metadata": {
                "same_categories": True,
                "same_denominator": True,
                "same_perimeter": True,
                "matched_horizon": True,
                "exact_text_scope": True,
                "exact_definition": True,
                "voter_support_matches": True,
                "parser_verified": True,
                "scope_matched": True,
                "exact_horizon": True,
                "stock_perimeter_matches": True,
                "first_publication_pairs": True,
            },
        }
        payoff = {
            "reference_stake": "1000",
            "bullseye_tolerance": "0" if kind in {"D", "E2"} else "1",
            "partial_tolerance": "1" if kind in {"D", "E2"} else "3",
            "bullseye_payout_at_reference_stake": str(4500 + 200 * i),
            "partial_payout_at_reference_stake": str(1800 + 50 * i),
            "miss_payout_at_reference_stake": "0",
            "scaling_confirmed": True,
            "scaling_rule": "proportional",
            "scaling_confirmation_source": "synthetic fixture proportional rule",
            "payout_semantics": "gross",
            "semantics_confirmation_source": "synthetic fixture ledger",
        }
        confidence = {
            "prompt": "How confident are you that your forecast lands within the partial interval?",
            "event": "PARTIAL_OR_BETTER",
            "denominator": "UNCONDITIONAL",
            "void_probability": "0",
            "prompt_evidence_ref": f"{sid}:confidence:{qid}",
            "event_evidence_ref": f"{sid}:confidence:{qid}",
            "quantum": "1",
            "quantum_status": "PROPOSED",
        }
        if i == 9:
            confidence.update(prompt="Confidence in your forecast", event="AMBIGUOUS")
        q = {
            "question_id": qid,
            "target": target,
            "wording": f"Synthetic fixture {qid}: first published exact table value.",
            "wording_evidence_refs": [f"{sid}:wording:{qid}"],
            "independent_fields": deepcopy(target),
            "independent_check_ref": f"synthetic-independent-extract:{qid}",
            "sections": {
                k: "CAPTURED"
                for k in ("background", "resolution", "bands", "stake", "confidence")
            },
            "payoff": payoff,
            "model": model,
            "answers": answers,
            "decimal_places": 0,
            "confidence": confidence,
            "void_probability": "0",
            "void_parameter_basis": {
                "parameter_id": "void_probability",
                "scope_model_hash": semantic_target_hash(target),
                "value_or_distribution_ref": "0",
                "units": "probability",
                "role": "PUBLICATION_STATUS_PROBABILITY",
                "basis": "DESIGN_DEFAULT",
                "estimator_or_prior_version": "synthetic_publication_v1",
                "rationale": "Synthetic fixture always publishes; no empirical or official-event claim.",
                "uncertainty_method_or_absence": "SYNTHETIC_FIXED_RULE",
                "integration_location": "PUBLICATION_BRANCH",
            },
            "source_ids": [sid],
            "optional": True,
            "minimum_stake": "250",
            "maximum_stake": "2500",
            "rows": [
                {
                    "row_id": f"{qid}-{j}",
                    "value": v,
                    "available_at": "2026-10-01T09:00:00+00:00",
                    "vintage_evidence": "PUBLISHER_CLAIM",
                    "unit": target["physical_unit"],
                }
                for j, v in enumerate(
                    inputs.get(
                        "observations",
                        inputs.get("responses", inputs.get("counts", [])),
                    )
                )
            ],
            "claims": [],
            "release_uses": [],
        }
        if i == 10:
            q.pop("model")
            q["limitations"] = [
                "Essential synthetic scientific model input intentionally unavailable."
            ]
        questions.append(q)
        source = sources.setdefault(
            sid,
            {
                "adapter": "LOCAL_JSON",
                "status": "SUCCESS",
                "published_at": "2026-10-30T08:30:00+00:00",
                "available_at": "2026-10-30T08:30:00+00:00",
                "checked_at": "2026-10-30T09:00:00+00:00",
                "vintage_evidence": "PUBLISHER_CLAIM",
                "signal_id": sid,
                "raw": {"questions": {}},
            },
        )
        source["raw"]["questions"][qid] = {
            "target_hash": semantic_target_hash(target),
            "model_inputs": inputs,
            "published_value": "NOT_YET_RESOLVED",
            "official_capture": {
                "target": deepcopy(target),
                "payoff_display": {
                    k: v
                    for k, v in payoff.items()
                    if k
                    in {
                        "reference_stake",
                        "bullseye_tolerance",
                        "partial_tolerance",
                        "bullseye_payout_at_reference_stake",
                        "partial_payout_at_reference_stake",
                        "miss_payout_at_reference_stake",
                        "bands",
                    }
                },
                "confidence_prompt": confidence["prompt"],
            },
        }
    from .intake import critical_values, TARGET_FIELDS
    import hashlib
    from .contracts import canonical

    for q in questions:
        sid = q["source_ids"][0]
        base = ["questions", q["question_id"], "official_capture"]
        paths = {key: base + ["target", key] for key in TARGET_FIELDS}
        paths.update(
            payoff_display=base + ["payoff_display"],
            confidence_prompt=base + ["confidence_prompt"],
        )
        q["capture_binding"] = {
            "source_id": sid,
            "snapshot_hash": hashlib.sha256(canonical(sources[sid]["raw"])).hexdigest(),
            "field_paths": paths,
        }
        q["independent_fields"] = critical_values(q)
    request = {
        "schema_version": 1,
        "mode": "PROPOSAL_ONLY",
        "adapter": "REPLAY",
        "round_id": "replay_v3",
        "fixture_id": "mixed_ten_v3" if ten else "one_question_v3",
        "question_ids": [q["question_id"] for q in questions],
        "questions": questions,
        "sources": sources,
        "instruction_ref": "synthetic-single-start-instruction",
        "authority_ref": "synthetic-proposal-only-authority",
        "cutoff": CUTOFF,
        "deadline_at": (instant(clock()) + timedelta(hours=3)).isoformat(),
        "official_lock": {"at": None, "status": "UNKNOWN"},
        "host_steps": ["K06"],
        "capabilities": {
            "host_kind": "REPLAY",
            "context_isolation": "RECORDED_FRESH_VIEW",
            "tokens": None,
        },
        "mechanics": {
            "bankroll": "10000",
            "stake_quantum": "1",
            "cash_retained": True,
            "full_deployment": False,
            "status": "conditional",
            "evidence": "synthetic retained-cash/gross/proportional",
            "scaling": "proportional",
            "payout_semantics": "gross",
        },
        "policy": {"include_frontier": ten, "include_sensitivities": ten},
        "budgets": {},
        "test_evidence": {},
        "evaluation_corpus": {},
    }
    review = {
        "status": "CONDITIONAL",
        "claims": [],
        "findings": [],
        "reviewed_dimensions": [
            "target",
            "sources",
            "vintages",
            "parameters",
            "support",
            "selection",
            "uncertainty",
        ],
        "independence": {
            "fresh_session_ref": "frozen-independent-review",
            "producer_session_excluded": True,
            "shared_evidence_groups": ["frozen-source-package"],
            "known_limits": ["Synthetic replay, no live reviewer quality claim."],
        },
        "concise_rationale": "Recorded synthetic review: executable recipe and uncertainty basis checked; empirical skill remains unproven.",
        "unresolved": ["Synthetic law; no forecasting calibration claim."],
    }
    output = {
        "schema_version": 1,
        "fixture_id": request["fixture_id"],
        "request": request,
        "host_outputs": {"K06": review},
        "recover_once": ["Q01:K06"],
        "corrections": [],
    }
    if ten:
        changed = deepcopy(questions[3]["model"])
        changed["inputs"]["observations"].append("7")
        corrected_rows = deepcopy(questions[3]["rows"])
        corrected_rows.append(
            {
                "row_id": "Q04-delta",
                "value": "7",
                "available_at": "2026-10-30T08:55:00+00:00",
                "vintage_evidence": "PUBLISHER_CLAIM",
                "unit": "count",
            }
        )
        sources["delta_Q04"] = {
            "adapter": "LOCAL_JSON",
            "status": "SUCCESS",
            "published_at": "2026-10-30T08:55:00+00:00",
            "available_at": "2026-10-30T08:55:00+00:00",
            "checked_at": CUTOFF,
            "vintage_evidence": "PUBLISHER_CLAIM",
            "signal_id": "delta_Q04",
            "raw": {
                "questions": {
                    "Q04": {
                        "target_hash": semantic_target_hash(questions[3]["target"]),
                        "model_inputs": changed["inputs"],
                        "published_value": "NOT_YET_RESOLVED",
                    }
                }
            },
        }
        output["corrections"] = [
            {
                "after_node": "Q04:P04",
                "patch": {
                    "scope": "Q04",
                    "changes": {
                        "model": changed,
                        "rows": corrected_rows,
                        "source_ids": ["source_01", "delta_Q04"],
                        "anchor": "synthetic-corrected-origin-v2",
                    },
                    "reason": "Frozen material evidence correction changes the current scientific input after first calculation.",
                    "evidence_refs": ["synthetic-delta-check-Q04-v2"],
                },
            }
        ]
    return output


def persisted_builtin(coordinator, kind, *, event_id):
    """Freeze operational clocks once, so duplicate starts have an identical body."""
    import json
    import os
    from .contracts import digest, canonical

    if kind not in {"builtin:one", "builtin:ten"}:
        raise ValueError("Unknown builtin fixture")
    coordinator.store.initialize()
    root = coordinator.store.root / "builtin-starts"
    root.mkdir(exist_ok=True, mode=0o700)
    path = root / (digest(event_id) + ".json")
    if path.is_symlink():
        raise ValueError("Builtin fixture pointer symlink rejected")
    if path.exists():
        pointer = json.loads(path.read_text())
        if pointer["kind"] != kind:
            raise ValueError("Conflicting builtin fixture identity")
        return coordinator.store.get(pointer["fixture_ref"])
    frozen = fixture(ten=kind == "builtin:ten", clock=coordinator.clock)
    ref = coordinator.store.put(frozen)
    raw = canonical({"kind": kind, "fixture_ref": ref})
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    return frozen
