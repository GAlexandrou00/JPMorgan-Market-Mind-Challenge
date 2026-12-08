"""Proposal-step coordination beneath CoreOrchestrator; no legacy approvals."""

from __future__ import annotations
from copy import deepcopy
from datetime import timedelta
import json
from pathlib import Path
import re
import secrets
import time
from .contracts import (
    DENIED,
    TERMINAL,
    HandlerContext,
    HandlerResult,
    canonical,
    digest,
    exact_keys,
    instant,
    now,
    validate_json,
)
from .registry import StepRegistry, project_receipt
from .store import ProposalStore, scoped_path

DEFAULT_BUDGET = {
    "max_host_requests": 80,
    "max_external_fetches": 160,
    "max_bytes": 32 * 1024 * 1024,
    "max_context_bytes": 8 * 1024 * 1024,
    "max_context_per_request": 128 * 1024,
    "max_compute_seconds": 1800,
    "max_wall_seconds": 10800,
    "max_parallel_analytical": 2,
    "max_repairs_per_input": 2,
    "max_specialist_requests_per_head_input": 2,
    "final_reserve_fraction": "0.20",
    "input_tokens": None,
    "output_tokens": None,
}
COMPUTE_BOUNDS = {"N04": 180, "N03": 30, "N05": 30, "M04": 30, "P02": 120}
HOST_OUTPUT_KEYS = {
    "status",
    "claims",
    "findings",
    "reviewed_dimensions",
    "independence",
    "corrections",
    "unresolved",
    "concise_rationale",
    "coverage_ref",
    "numerical_receipts",
    "correction_requests",
    "worker_requests",
}


class RequestSnapshot(dict):
    """A hash-verified immutable-input snapshot identity for pure projection caches."""

    content_ref: str


class ProposalCoordinator:
    def __init__(self, state_root, workspace, registry: StepRegistry, *, clock=now):
        self.store = ProposalStore(Path(state_root), Path(workspace))
        self.registry = registry
        self.clock = clock
        from .artifacts import ArtifactTransport

        self.artifacts = ArtifactTransport(self.store)
        self._input_projection_cache = {}

    def _work(self, c, work_order):
        row = c.execute(
            "SELECT * FROM work_orders WHERE id=?", (work_order,)
        ).fetchone()
        if row is None:
            raise ValueError("Unknown work order")
        w = json.loads(row["metadata"])
        w.setdefault("external_reservations", {})
        for key in ("external_fetches", "bytes"):
            w["reserved"].setdefault(key, 0)
        request = RequestSnapshot(self.store.get(row["request_ref"]))
        request.content_ref = row["request_ref"]
        return w, request

    def _save(self, c, w):
        c.execute(
            "UPDATE work_orders SET metadata=? WHERE id=?",
            (canonical(w).decode(), w["work_order_id"]),
        )

    def _current(self, c, work_order):
        rows = c.execute(
            "SELECT p.scope,p.step_id,r.artifact_ref FROM current_receipts p JOIN receipts r ON r.id=p.receipt_id WHERE p.work_order=?",
            (work_order,),
        ).fetchall()
        return {
            f"{r['scope']}:{r['step_id']}": self.store.get(
                r["artifact_ref"], _trusted=True
            )
            for r in rows
        }

    @staticmethod
    def _scope_hash(scope, request):
        if scope == "ROUND":
            return digest(
                {
                    "questions": request["questions"],
                    "mechanics": request.get("mechanics"),
                    "policy": request.get("policy"),
                }
            )
        if scope == "SYSTEM":
            return digest(
                {
                    "test_evidence": request.get("test_evidence"),
                    "evaluation_corpus": request.get("evaluation_corpus"),
                }
            )
        q = next((x for x in request["questions"] if x["question_id"] == scope), None)
        return digest(q if q is not None else request.get("sources", {}).get(scope))

    def _input_hash(self, node, request):
        """Field consumption, distinct from full provenance and transaction clocks."""
        cache_key = (getattr(request, "content_ref", None), node)
        if cache_key[0] and cache_key in self._input_projection_cache:
            return self._input_projection_cache[cache_key]
        scope, step = node.rsplit(":", 1)
        q = next((q for q in request["questions"] if q["question_id"] == scope), None)
        if q is None:
            if scope in request.get("sources", {}):
                source = request["sources"][scope]
                fields = {
                    "E02": ("raw", "status", "snapshot_hash", "error", "checked_at"),
                    "E04": (
                        "published_at",
                        "available_at",
                        "vintage_evidence",
                        "checked_at",
                    ),
                    "E06": ("signal_id",),
                }.get(step, tuple(source))
                value = {k: source.get(k) for k in fields}
            elif scope == "ROUND":
                value = {
                    "mechanics": request.get("mechanics"),
                    "policy": request.get("policy"),
                }
                if step == "B04":
                    value["domains"] = [
                        {
                            k: q.get(k)
                            for k in (
                                "question_id",
                                "minimum_stake",
                                "maximum_stake",
                                "stake_quantum",
                                "optional",
                                "commitment",
                                "fixed_stake",
                                "current_stake",
                            )
                        }
                        for q in request["questions"]
                    ]
                if step.startswith(("M", "N")):
                    value["dependence"] = request.get("dependence")
                if step == "P06":
                    value["summary_claims"] = request.get("summary_claims")
            else:
                value = {
                    "test_evidence": request.get("test_evidence"),
                    "evaluation_corpus": request.get("evaluation_corpus"),
                    "system_manifest": self.registry.hash,
                }
        else:
            fields = {
                "A01": ("question_id", "capture", "captured_fields", "target"),
                "A02": ("wording", "wording_evidence_refs"),
                "A03": ("sections",),
                "A04": ("target",),
                "A05": ("target",),
                "A06": (
                    "target",
                    "payoff",
                    "confidence",
                    "capture_binding",
                    "independent_fields",
                    "independent_check_ref",
                    "wording_evidence_refs",
                ),
                "B01": ("payoff",),
                "B02": ("payoff",),
                "B03": ("payoff",),
                "C01": ("target",),
                "C02": ("target",),
                "C03": ("target",),
                "C04": ("target",),
                "C05": ("target",),
                "C06": ("target",),
                "D01": ("reference_class",),
                "D02": ("source_ids", "target"),
                "D03": ("external_forecasts",),
                "D04": ("critical_events", "drivers"),
                "D05": ("source_ids", "discretionary_sources"),
                "D06": (),
                "E01": ("source_ids",),
                "E03": ("source_selectors", "source_ids", "source_parser"),
                "E05": ("source_ids",),
                "F01": ("target",),
                "F02": ("source_ids",),
                "F03": ("source_ids",),
                "F04": ("contradictions",),
                "F05": ("external_forecasts",),
                "F06": ("critical_events", "release_uses", "claims"),
                "G01": ("dataset", "target"),
                "G02": ("dataset", "rows"),
                "G03": ("dataset", "rows"),
                "G04": (),
                "G05": ("target",),
                "G06": ("source_ids",),
                "O01": ("source_ids", "critical_events"),
                "O02": ("source_ids",),
                "O03": ("critical_events",),
                "O04": ("source_ids",),
                "O06": (),
                "P05": ("source_ids", "release_uses", "critical_events"),
                "Q01": ("outcome",),
                "Q02": ("actual_entry",),
                "Q03": ("outcome", "actual_entry"),
                "Q04": ("outcome", "actual_entry"),
                "Q05": ("outcome", "actual_entry"),
                "Q06": ("outcome", "actual_entry"),
            }.get(step)
            if step[0] in "HIJK":
                fields = (
                    "target",
                    "model",
                    "law",
                    "parameter_basis",
                    "scenario_tree",
                    "scenario_outcome_space",
                    "scenario_parameter_basis",
                    "void_probability",
                    "void_parameter_basis",
                    "publication_status_recipe",
                    "uncertainty_channels",
                    "evaluation_cases",
                    "evaluation_recipes",
                    "exploratory",
                    "horizon",
                    "challengers",
                    "plugin_requests",
                )
                if step == "J04":
                    fields = (*fields, "alternatives")
            elif step.startswith("L"):
                fields = (
                    "payoff",
                    "answers",
                    "answer_domain",
                    "decimal_places",
                    "void_probability",
                    "void_gross_return",
                    "maximum_stake",
                )
                if step == "L04":
                    fields = (*fields, "alternatives")
                if step == "L06":
                    fields = (*fields, "confidence")
            elif step in {"P01", "P02", "P04"}:
                fields = (
                    "target",
                    "model",
                    "law",
                    "parameter_basis",
                    "payoff",
                    "answers",
                    "answer_domain",
                    "decimal_places",
                    "confidence",
                    "void_probability",
                    "void_gross_return",
                )
            value = {k: q.get(k) for k in (fields or ())}
            if "target" in value and value["target"] is not None:
                from marketmind.forecasting.contracts import semantic_target_projection
                from .views import SCIENTIFIC_FIELDS

                value["target"] = semantic_target_projection(
                    {k: v for k, v in value["target"].items() if k in SCIENTIFIC_FIELDS}
                )
            if step in {"F02", "F03", "O02", "O04", "P05"}:
                value["source_metadata"] = {
                    sid: request.get("sources", {}).get(sid, {})
                    for sid in q.get("source_ids", [])
                }
        result = digest(
            {
                "projection_version": 1,
                "step": step,
                "scope": scope,
                "input": value,
                "cutoff": request["cutoff"],
            }
        )
        if cache_key[0]:
            if len(self._input_projection_cache) > 8192:
                self._input_projection_cache.clear()
            self._input_projection_cache[cache_key] = result
        return result

    def _bindings(self, node, request, current, extra_keys=()):
        out = {}
        dependencies = self.registry.dependencies(node, request)
        dependencies.update({key: "FULL_RECEIPT" for key in extra_keys})
        for key, projection in dependencies.items():
            if key not in current:
                return None
            receipt = current[key]
            out[key] = {
                "producer_scope": receipt["scope"],
                "producer_step": receipt["step_id"],
                "projection_id": projection,
                "projection_version": 1,
                "projected_input_hash": digest(project_receipt(receipt, projection)),
                "receipt_ref": receipt["receipt_id"],
                "gate_outcome": receipt["outcome"],
                "acceptance_generation": receipt["acceptance_generation"],
            }
        return out

    def _valid(
        self, node, request, current, active=None, memo=None, check_lineage=True
    ):
        memo = {} if memo is None else memo
        memo_key = (node, check_lineage)
        if memo_key in memo:
            return memo[memo_key]
        if node not in current:
            return False
        active = set() if active is None else active
        if node in active:
            return False
        active.add(node)
        deps = self.registry.dependencies(node, request)
        receipt = current[node]
        if receipt.get("implementation_hash") != self.registry.implementation_hash:
            return False
        if receipt.get("input_projection_hash") != self._input_hash(node, request):
            return False
        bindings = receipt["dependency_bindings"]
        if not set(deps) <= set(bindings):
            return False
        deps.update(
            {
                key: binding["projection_id"]
                for key, binding in bindings.items()
                if key not in deps
            }
        )
        for key, proj in deps.items():
            if not self._valid(key, request, current, active.copy(), memo):
                return False
            if bindings[key]["projected_input_hash"] != digest(
                project_receipt(current[key], proj)
            ):
                return False
            if check_lineage and (
                bindings[key]["receipt_ref"] != current[key]["receipt_id"]
                or bindings[key]["acceptance_generation"]
                != current[key]["acceptance_generation"]
            ):
                return False
        memo[memo_key] = True
        return True

    def _ready_nodes(self, request, current):
        memo = {}
        for node in self.registry.nodes(request):
            if self._valid(node, request, current, memo=memo):
                continue
            deps = self.registry.dependencies(node, request)
            if all(self._valid(d, request, current, memo=memo) for d in deps):
                yield node

    def create(self, request, *, event_id):
        allowed = {
            "schema_version",
            "mode",
            "adapter",
            "competition_id",
            "round_id",
            "question_ids",
            "questions",
            "sources",
            "mechanics",
            "policy",
            "instruction_ref",
            "authority_ref",
            "cutoff",
            "deadline_at",
            "official_lock",
            "capabilities",
            "budgets",
            "host_steps",
            "baseline_refs",
            "capability_nonce",
            "dependence",
            "summary_claims",
            "requested_outputs",
            "evaluation_corpus",
            "release_evidence",
            "test_evidence",
            "fixture_id",
        }
        exact_keys(
            request,
            allowed,
            {
                "schema_version",
                "mode",
                "adapter",
                "round_id",
                "question_ids",
                "questions",
                "instruction_ref",
                "authority_ref",
                "cutoff",
                "deadline_at",
            },
        )
        validate_json(request)
        if (
            type(request["schema_version"]) is not int
            or request["schema_version"] != 1
            or request["mode"] != "PROPOSAL_ONLY"
        ):
            raise ValueError("Only v1 PROPOSAL_ONLY authority is implemented")
        if request["adapter"] not in {"OFFLINE", "REPLAY", "HOST_ASSISTED"}:
            raise ValueError("Unknown execution adapter")
        if not request["instruction_ref"] or not request["authority_ref"]:
            raise ValueError("Trusted host instruction/authority references required")
        ids = request["question_ids"]
        if (
            not ids
            or len(ids) != len(set(ids))
            or any(not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", x) for x in ids)
        ):
            raise ValueError("Invalid/duplicate question IDs")
        if [q["question_id"] for q in request["questions"]] != ids:
            raise ValueError("Exact configured question membership/order required")
        if any(
            not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", x)
            for x in request.get("sources", {})
        ):
            raise ValueError("Invalid source ID")
        competitions = {
            q.get("target", {}).get("competition_id") for q in request["questions"]
        }
        if len(competitions) != 1 or None in competitions:
            raise ValueError("Question scientific competition identities must match")
        if request.get("competition_id") is not None and competitions != {
            request["competition_id"]
        }:
            raise ValueError("Configured competition identity mismatch")
        for q in request["questions"]:
            target = q.get("target", {})
            if (
                target.get("round_id") != request["round_id"]
                or target.get("question_id") != q["question_id"]
            ):
                raise ValueError("Wrong round/question identity in scientific target")
            if set(q.get("source_ids", [])) - set(request.get("sources", {})):
                raise ValueError("Unknown question source")
        at = self.clock()
        cutoff = instant(request["cutoff"])
        deadline = instant(request["deadline_at"])
        if request["adapter"] != "REPLAY" and cutoff > instant(at):
            raise ValueError(
                "Future information cutoff cannot be treated as known current information"
            )
        if deadline <= instant(at):
            raise ValueError("Operational deadline already elapsed")
        budget = DEFAULT_BUDGET | request.get("budgets", {})
        if set(budget) - set(DEFAULT_BUDGET):
            raise ValueError("Unknown budget ceiling")
        for k, v in budget.items():
            if k.startswith("max_") and (
                isinstance(v, bool) or not isinstance(v, (int, float)) or v < 0
            ):
                raise ValueError("Invalid finite budget ceiling")
        if budget["max_parallel_analytical"] > 2:
            raise ValueError("Standard policy concurrency cannot exceed two")
        caps = request.get("capabilities", {})
        if request["adapter"] == "HOST_ASSISTED":
            from .capabilities import validate_capability_manifest

            validate_capability_manifest(
                caps, expected_nonce=request.get("capability_nonce"), at=at
            )
        if any(budget[k] is not None for k in ("input_tokens", "output_tokens")):
            raise ValueError(
                "Hard token ceiling unavailable: no registered native host adapter can reserve and enforce exact tokens; capability assertions cannot grant enforcement"
            )
        self.store.initialize()
        payload = digest({"command": "create", "request": request})
        with self.store.connection() as c:
            old = self.store.duplicate(c, event_id, payload)
            if old is not None:
                return old
            ref = self.store.put(request)
            wid = "proposal-" + digest({"request": ref, "event_id": event_id})[:24]
            w = {
                "work_order_id": wid,
                "schema_version": 1,
                "request_ref": ref,
                "created_at": at,
                "revision": 0,
                "status": "CREATED",
                "cancellation_epoch": 0,
                "authority_hash": digest(request["authority_ref"]),
                "manifest_hash": self.registry.hash,
                "implementation_hash": self.registry.implementation_hash,
                "denied_operations": list(DENIED),
                "budget": budget,
                "usage": {
                    "host_requests": 0,
                    "external_fetches": 0,
                    "bytes": 0,
                    "context_bytes": 0,
                    "compute_seconds": 0,
                    "input_tokens": None,
                    "output_tokens": None,
                },
                "reserved": {
                    "host_requests": 0,
                    "compute_seconds": 0,
                    "external_fetches": 0,
                    "bytes": 0,
                },
                "external_reservations": {},
                "current_package_ref": None,
                "stop_reason": None,
                "repairs": {},
            }
            c.execute(
                "INSERT INTO work_orders VALUES(?,?,?)",
                (wid, ref, canonical(w).decode()),
            )
            return self.store.event(c, event_id, payload, w, wid, at)

    def plan(self, work_order):
        with self.store.connection(write=False) as c:
            w, request = self._work(c, work_order)
            current = self._current(c, work_order)
            ready = list(self._ready_nodes(request, current))
            return {
                "work_order_id": work_order,
                "revision": w["revision"],
                "status": w["status"],
                "ready_nodes": ready,
                "accepted_nodes": sum(
                    self._valid(k, request, current) for k in current
                ),
                "total_nodes": sum(1 for _ in self.registry.nodes(request)),
                "missing_handlers": sorted(
                    set(self.registry.steps) - set(self.registry.handlers)
                ),
            }

    def status(self, work_order):
        with self.store.connection(write=False) as c:
            w, request = self._work(c, work_order)
            current = self._current(c, work_order)
            tasks = [
                json.loads(r[0])
                for r in c.execute(
                    "SELECT metadata FROM tasks WHERE work_order=?", (work_order,)
                )
            ]
            validity = {}
            return w | {
                "question_ids": request["question_ids"],
                "tasks": tasks,
                "current_receipts": {
                    k: {
                        "receipt_id": v["receipt_id"],
                        "outcome": v["outcome"],
                        "current": self._valid(k, request, current, memo=validity),
                    }
                    for k, v in current.items()
                },
            }

    def _admit(self, w, request, *, host=False, final=False):
        at = instant(self.clock())
        if w["status"] in TERMINAL or w["status"] in {
            "PAUSED_USER",
            "PAUSED_USAGE_LIMIT",
        }:
            raise ValueError("Work-order state does not permit dispatch")
        if (
            at >= instant(request["deadline_at"])
            or (at - instant(w["created_at"])).total_seconds()
            >= w["budget"]["max_wall_seconds"]
        ):
            w["status"] = "DEADLINE_EXHAUSTED"
            w["stop_reason"] = "Operational deadline/elapsed ceiling"
            return False
        fraction = 1 if final else 0.8
        if (
            host
            and w["usage"]["host_requests"] + w["reserved"]["host_requests"] + 1
            > w["budget"]["max_host_requests"] * fraction
        ):
            w["status"] = "BUDGET_EXHAUSTED"
            w["stop_reason"] = "Cycle request budget/final reserve"
            return False
        if (
            w["usage"]["compute_seconds"] + w["reserved"]["compute_seconds"]
            >= w["budget"]["max_compute_seconds"] * fraction
        ):
            w["status"] = "BUDGET_EXHAUSTED"
            w["stop_reason"] = "Cycle compute budget/final reserve"
            return False
        return True

    def _revalidate_lineage(self, c, w, request, current):
        memo = {}
        for node, old in current.items():
            if not self._valid(node, request, current, memo=memo, check_lineage=False):
                continue
            extra = [
                key
                for key in old["dependency_bindings"]
                if key not in self.registry.dependencies(node, request)
            ]
            bindings = self._bindings(node, request, current, extra)
            if not any(
                binding["receipt_ref"] != old["dependency_bindings"][key]["receipt_ref"]
                for key, binding in bindings.items()
            ):
                continue
            if any(
                binding["gate_outcome"] in {"INCOMPLETE", "FAILED"}
                for binding in bindings.values()
            ):
                continue
            w["revision"] += 1
            receipt = {k: v for k, v in old.items() if k != "receipt_id"}
            receipt.update(
                dependency_bindings=bindings,
                checked_at=self.clock(),
                accepted_at=self.clock(),
                acceptance_generation=w["revision"],
                receipt_kind="RevalidatedReuseReceipt",
                immutable_calculation_ref=old.get(
                    "immutable_calculation_ref", old["receipt_id"]
                ),
                revalidated_from=old["receipt_id"],
            )
            rid = digest(receipt)
            receipt["receipt_id"] = rid
            ref = self.store.put(receipt, limit=128 * 1024)
            scope, step = node.rsplit(":", 1)
            c.execute(
                "INSERT INTO receipts VALUES(?,?,?,?,?,?)",
                (rid, w["work_order_id"], scope, step, ref, self.clock()),
            )
            c.execute(
                "UPDATE current_receipts SET receipt_id=? WHERE work_order=? AND scope=? AND step_id=?",
                (rid, w["work_order_id"], scope, step),
            )
            self._save(c, w)
            return {
                "status": "REVALIDATED_REUSE",
                "receipt_id": rid,
                "original_computed_at": old["computed_at"],
                "revision": w["revision"],
            }
        return None

    def next(self, work_order, *, expected_revision, event_id):
        self.registry.verify_implementation()
        payload = digest(
            {
                "command": "next",
                "work_order": work_order,
                "expected_revision": expected_revision,
            }
        )
        with self.store.connection() as c:
            old = self.store.duplicate(c, event_id, payload)
            if old is not None:
                return old
            w, request = self._work(c, work_order)
            if w["revision"] != expected_revision:
                raise ValueError("Work-order CAS mismatch")
            if not self._admit(w, request):
                w["revision"] += 1
                self._save(c, w)
                return self.store.event(
                    c,
                    event_id,
                    payload,
                    {"status": w["status"], "revision": w["revision"]},
                    work_order,
                    self.clock(),
                )
            current = self._current(c, work_order)
            reuse = self._revalidate_lineage(c, w, request, current)
            if reuse:
                return self.store.event(
                    c, event_id, payload, reuse, work_order, self.clock()
                )
            active = [
                json.loads(r[0])
                for r in c.execute(
                    "SELECT metadata FROM tasks WHERE work_order=?", (work_order,)
                )
            ]
            active = [
                t
                for t in active
                if t["status"] in {"WAITING_HOST", "CLAIMED", "RUNNING"}
            ]
            active_nodes = {t["node"] for t in active}
            candidates = [
                n for n in self._ready_nodes(request, current) if n not in active_nodes
            ]
            # A single current numerical/research writer per question; independent scopes may progress.
            candidates = [
                n
                for n in candidates
                if n.split(":")[0] not in {t["scope"] for t in active}
            ]
            if not candidates:
                if not active and w.get("current_package_ref"):
                    packet = self.store.get(w["current_package_ref"])
                    w["status"] = (
                        "PROPOSAL_READY"
                        if packet["outcome"] == "ACCEPTED"
                        else "PROPOSAL_CONDITIONAL"
                        if packet["outcome"] == "CONDITIONAL"
                        else "INCOMPLETE_EVIDENCE"
                    )
                    w["revision"] += 1
                    self._save(c, w)
                result = {
                    "status": "WAITING_HOST"
                    if active
                    else w["status"]
                    if w.get("current_package_ref")
                    else "NO_ADMITTED_TASK",
                    "revision": w["revision"],
                    "active_tasks": [t["task_id"] for t in active],
                }
                return self.store.event(
                    c, event_id, payload, result, work_order, self.clock()
                )
            node = candidates[0]
            scope, step = node.rsplit(":", 1)
            spec = self.registry.steps[step]
            host = step in request.get("host_steps", ["K06"])
            if (
                host
                and step == "K06"
                and self._calculation_gate(scope, step, current, request) is not None
            ):
                host = False
            if host and request["adapter"] == "OFFLINE":
                w["status"] = "BLOCKED_CAPABILITY"
                w["stop_reason"] = (
                    "External analysis/review requires an admitted host adapter"
                )
            if host and not self._admit(w, request, host=True, final=step == "P05"):
                w["revision"] += 1
                self._save(c, w)
                return self.store.event(
                    c,
                    event_id,
                    payload,
                    {"status": w["status"], "revision": w["revision"]},
                    work_order,
                    self.clock(),
                )
            if host and len(active) >= w["budget"]["max_parallel_analytical"]:
                return self.store.event(
                    c,
                    event_id,
                    payload,
                    {"status": "WAITING_HOST", "revision": w["revision"]},
                    work_order,
                    self.clock(),
                )
            compute_bound = COMPUTE_BOUNDS.get(step, 2)
            remaining = (
                instant(request["deadline_at"]) - instant(self.clock())
            ).total_seconds()
            lifetime = min(
                w["budget"]["max_wall_seconds"],
                (
                    instant(request["deadline_at"]) - instant(w["created_at"])
                ).total_seconds(),
            )
            reserve = 600 if lifetime >= 1200 else 0.2 * lifetime
            if remaining < compute_bound + (2 if step == "P05" else reserve):
                w["status"] = "DEADLINE_EXHAUSTED"
                w["stop_reason"] = (
                    "Insufficient worst-case calculator/review/final-export time"
                )
                w["revision"] += 1
                self._save(c, w)
                return self.store.event(
                    c,
                    event_id,
                    payload,
                    {"status": w["status"], "revision": w["revision"]},
                    work_order,
                    self.clock(),
                )
            available = (
                w["budget"]["max_compute_seconds"] * (1 if step == "P05" else 0.8)
                - w["usage"]["compute_seconds"]
                - w["reserved"]["compute_seconds"]
            )
            if compute_bound > available:
                w["status"] = "BUDGET_EXHAUSTED"
                w["stop_reason"] = (
                    "Worst-case calculator reservation cannot fit remaining cycle compute allowance"
                )
                w["revision"] += 1
                self._save(c, w)
                return self.store.event(
                    c,
                    event_id,
                    payload,
                    {"status": w["status"], "revision": w["revision"]},
                    work_order,
                    self.clock(),
                )
            bindings = self._bindings(node, request, current)
            at = self.clock()
            repair_key = digest(
                [
                    node,
                    self._input_hash(node, request),
                    {k: v["projected_input_hash"] for k, v in bindings.items()},
                ]
            )
            attempt = w["repairs"].get(repair_key, 0)
            key = digest(
                [
                    work_order,
                    node,
                    {k: v["projected_input_hash"] for k, v in bindings.items()},
                    self._input_hash(node, request),
                    attempt,
                ]
            )
            existing = c.execute(
                "SELECT metadata FROM tasks WHERE reservation_key=?", (key,)
            ).fetchone()
            if existing:
                task = json.loads(existing[0])
                if task["status"] != "ACCEPTED":
                    return self.store.event(
                        c,
                        event_id,
                        payload,
                        {"task": task, "revision": w["revision"]},
                        work_order,
                        at,
                    )
                # A correction may retire a receipt without changing this cheap
                # handler's consumed values. The former accepted task is history,
                # not a newly current receipt. Recheck through a fresh dispatch;
                # scientific numerical memoization still preserves the real fit.
                key = digest(
                    [
                        key,
                        "CURRENT_GATE_REVALIDATION",
                        w["revision"],
                        self.registry.implementation_hash,
                    ]
                )
            tid = "task-" + key[:24]
            task = {
                "task_id": tid,
                "work_order_id": work_order,
                "node": node,
                "scope": scope,
                "step_id": step,
                "status": "WAITING_HOST" if host else "RESERVED",
                "kind": "HOST" if host else "DETERMINISTIC",
                "cancellation_epoch": w["cancellation_epoch"],
                "attempt_generation": attempt,
                "repair_key": repair_key,
                "lease_generation": 0,
                "claim_owner": None,
                "claim_nonce": None,
                "lease_until": None,
                "authority_hash": w["authority_hash"],
                "parent_bindings": bindings,
                "manifest_hash": self.registry.hash,
                "implementation_hash": self.registry.implementation_hash,
                "request_ref": w["request_ref"],
                "created_at": at,
                "deadline_at": request["deadline_at"],
                "expected_revision": w["revision"],
                "input_projection_hash": self._input_hash(node, request),
                "profile_id": spec["owner"],
                "step_definition_hash": digest(spec),
                "capability_manifest_hash": digest(request.get("capabilities", {})),
                "compute_reservation_seconds": compute_bound,
                "cancelled": False,
            }
            if host:
                from .profiles import compile_profile, materialize_profile
                from .tools import attach_profile_tools
                from .views import project_view

                profile = compile_profile(spec["owner"])
                q = next(
                    (q for q in request["questions"] if q["question_id"] == scope), {}
                )
                extra = (
                    [
                        f"{scope}:{st}"
                        for st in ("F06", "G06", "J01", "J06")
                        if f"{scope}:{st}" in current
                    ]
                    if spec["owner"] in {"H3", "H5"}
                    else []
                )
                bindings = self._bindings(node, request, current, extra)
                task["parent_bindings"] = bindings
                task["view_parent_keys"] = extra

                def out(st):
                    return current.get(f"{scope}:{st}", {}).get("output", {})

                from .artifacts import is_reference

                claims = out("F06").get("claims", [])
                source_refs = list(q.get("source_ids", []))
                if is_reference(claims):
                    source_refs.append(claims)
                    claims = []
                elif isinstance(claims, dict):
                    claims = list(claims.values())
                scientific = {
                    "target": q.get("target", {}),
                    "cutoff": request["cutoff"],
                    "claims": claims,
                    "dataset_manifest": out("G06"),
                    "laws": [out("J06").get("law")] if out("J06").get("law") else [],
                    "fits": out("H06").get("fit", {}),
                    "validation": out("K05"),
                    "parameter_basis": out("J01").get("parameter_basis", []),
                    "source_refs": source_refs,
                    "release_uses": q.get("release_uses", []),
                }
                mixed = scientific | {
                    "payoff": q.get("payoff"),
                    "confidence": q.get("confidence"),
                    "mechanics": request.get("mechanics"),
                    "scope": scope,
                    "calculations": out("L06"),
                    "coverage": out("E05"),
                    "recipe": out("P01"),
                }
                payload_view = scientific if spec["owner"] in {"H3", "H5"} else mixed
                view = project_view(profile, payload_view)
                skills_root = Path(__file__).resolve().parents[3] / "skills"
                guidance = materialize_profile(profile, skills_root)
                isolation = (
                    "PAYOUT_BLIND_ENFORCED"
                    if request["adapter"] == "REPLAY"
                    else "UNKNOWN"
                )
                if request["adapter"] == "HOST_ASSISTED":
                    from .capabilities import validate_capability_manifest

                    try:
                        admitted = validate_capability_manifest(
                            request.get("capabilities", {}),
                            expected_nonce=request.get("capability_nonce"),
                            at=self.clock(),
                            require_isolation=profile.fresh_context_required,
                        )
                    except ValueError as error:
                        admitted = {
                            "admitted": False,
                            "isolation_verified": False,
                            "reason": str(error),
                        }
                    if not admitted["admitted"]:
                        w["status"] = "BLOCKED_CAPABILITY"
                        w["stop_reason"] = admitted.get(
                            "reason", "Required fresh scoped native host unavailable"
                        )
                        w["revision"] += 1
                        self._save(c, w)
                        return self.store.event(
                            c,
                            event_id,
                            payload,
                            {
                                "status": w["status"],
                                "revision": w["revision"],
                                "reason": w["stop_reason"],
                            },
                            work_order,
                            self.clock(),
                        )
                    isolation = (
                        "PAYOUT_BLIND_ENFORCED"
                        if admitted["isolation_verified"]
                        else "NOT_ENFORCEABLE"
                    )
                if (
                    profile.fresh_context_required
                    and isolation != "PAYOUT_BLIND_ENFORCED"
                ):
                    w["status"] = "BLOCKED_CAPABILITY"
                    w["stop_reason"] = (
                        "Fresh restricted profile context cannot be enforced"
                    )
                    w["revision"] += 1
                    self._save(c, w)
                    return self.store.event(
                        c,
                        event_id,
                        payload,
                        {"status": w["status"], "revision": w["revision"]},
                        work_order,
                        self.clock(),
                    )
                context = HandlerContext(
                    request,
                    scope,
                    step,
                    {k: v for k, v in current.items() if k in bindings},
                    self.store.root,
                    at,
                    artifact_resolver=self.artifacts.resolve,
                )
                attached = attach_profile_tools(
                    profile, context, payload=payload_view, context_isolation=isolation
                )
                task["allowed_operations"] = sorted(attached["tools"])
                task["missing_operations"] = attached["missing_operations"]
                task["tool_enforcement"] = attached["enforcement"]
                task["skill_refs"] = guidance["loaded_references"]
                task["instructions_hash"] = guidance["instructions_hash"]
                task["instructions_ref"] = self.store.put(guidance, limit=128 * 1024)
                view_bytes = len(canonical(view)) + guidance["delivered_bytes"]
                if (
                    view_bytes > w["budget"]["max_context_per_request"]
                    or w["usage"]["context_bytes"] + view_bytes
                    > w["budget"]["max_context_bytes"] * 0.8
                ):
                    w["status"] = "BUDGET_EXHAUSTED"
                    w["stop_reason"] = "Host delivery byte budget"
                    w["revision"] += 1
                    self._save(c, w)
                    return self.store.event(
                        c,
                        event_id,
                        payload,
                        {"status": w["status"], "revision": w["revision"]},
                        work_order,
                        at,
                    )
                task["input_view_ref"] = self.store.put(
                    view, limit=w["budget"]["max_context_per_request"]
                )
                task["input_view_hash"] = digest(view)
                task["profile_hash"] = profile.profile_hash
                w["reserved"]["host_requests"] += 1
                w["usage"]["context_bytes"] += view_bytes
            task["dispatch_hash"] = digest(task)
            w["reserved"]["compute_seconds"] += compute_bound
            envref = self.store.put(task)
            c.execute(
                "INSERT INTO tasks VALUES(?,?,?,?,?,?,?)",
                (tid, work_order, key, scope, step, envref, canonical(task).decode()),
            )
            w["revision"] += 1
            w["status"] = "WAITING_HOST" if host else "ACTIVE"
            self._save(c, w)
            return self.store.event(
                c,
                event_id,
                payload,
                {"task": task, "revision": w["revision"]},
                work_order,
                at,
            )

    def claim(self, task_id, *, host_ref, event_id, lease_seconds=120):
        payload = digest(
            {
                "command": "claim",
                "task_id": task_id,
                "host_ref": host_ref,
                "lease_seconds": lease_seconds,
            }
        )
        with self.store.connection() as c:
            old = self.store.duplicate(c, event_id, payload)
            if old is not None:
                return old
            row = c.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
            if row is None:
                raise ValueError("Unknown task")
            t = json.loads(row["metadata"])
            w, request = self._work(c, t["work_order_id"])
            if not self._admit(w, request, final=t["step_id"] == "P05"):
                raise ValueError("Admission closed")
            if t["status"] not in {"WAITING_HOST", "RESERVED"}:
                raise ValueError(
                    "Task already owned or terminal; explicit reconciliation required"
                )
            if not 0 < lease_seconds <= 600:
                raise ValueError("Invalid bounded lease")
            t.update(
                status="CLAIMED",
                claim_owner=host_ref,
                claim_nonce=secrets.token_hex(16),
                lease_generation=t["lease_generation"] + 1,
                lease_until=(
                    instant(self.clock()) + timedelta(seconds=lease_seconds)
                ).isoformat(),
            )
            c.execute(
                "UPDATE tasks SET metadata=? WHERE id=?",
                (canonical(t).decode(), task_id),
            )
            return self.store.event(
                c, event_id, payload, t, w["work_order_id"], self.clock()
            )

    def context(self, task_id, *, host_output=None):
        with self.store.connection(write=False) as c:
            row = c.execute(
                "SELECT metadata FROM tasks WHERE id=?", (task_id,)
            ).fetchone()
            if row is None:
                raise ValueError("Unknown task")
            t = json.loads(row[0])
            w, request = self._work(c, t["work_order_id"])
            current = self._current(c, t["work_order_id"])
            parents = {k: v for k, v in current.items() if k in t["parent_bindings"]}
            return HandlerContext(
                request,
                t["scope"],
                t["step_id"],
                parents,
                self.store.root,
                self.clock(),
                host_output,
                artifact_resolver=self.artifacts.resolve,
            )

    def compute(self, task_id, *, host_output=None):
        ctx = self.context(task_id, host_output=host_output)
        fn = self.registry.handlers.get(ctx.step_id)
        if fn is None:
            return HandlerResult(
                "INCOMPLETE",
                {"reason_code": "HANDLER_UNIMPLEMENTED", "step_id": ctx.step_id},
            )
        return fn(ctx)

    @staticmethod
    def _calculation_gate(scope, step, current, request):
        if (
            scope not in request["question_ids"]
            or step[0] not in "HIJKL"
            and step not in {"P01", "P02", "P04"}
        ):
            return None
        q = next(q for q in request["questions"] if q["question_id"] == scope)
        reason = None
        if not q.get("model") and not q.get("law"):
            reason = "PREDICTIVE_LAW_UNAVAILABLE"
        readiness = current.get(f"{scope}:C06", {}).get("output", {})
        if not readiness.get("scientific_readiness"):
            reason = "SCIENTIFIC_TARGET_NOT_READY"
        for evidence in (
            "A04",
            "A06",
            "E03",
            "E05",
            "F01",
            "F02",
            "F04",
            "F06",
            "G02",
            "G03",
            "G04",
            "G05",
            "G06",
        ):
            r = current.get(f"{scope}:{evidence}")
            if r and r["outcome"] in {"INCOMPLETE", "FAILED"}:
                reason = "CRITICAL_EVIDENCE_INCOMPLETE"
        if step.startswith("L") or step in {"P01", "P02", "P04"}:
            review = current.get(f"{scope}:K06", {})
            if review.get("outcome") in {"INCOMPLETE", "FAILED"} or not review.get(
                "output", {}
            ).get("law"):
                reason = "REVIEWED_FROZEN_LAW_UNAVAILABLE"
        if reason:
            return HandlerResult(
                "INCOMPLETE",
                {
                    "question_id": scope,
                    "status": "INCOMPLETE",
                    "reason_code": reason,
                    "answer": None,
                    "confidence": None,
                    "probabilities": None,
                    "stake": None,
                    "stake_status": "PENDING_PORTFOLIO",
                },
            )
        return None

    def _cancelled(self, work_order, cancellation_epoch):
        with self.store.connection(write=False) as c:
            w, _ = self._work(c, work_order)
            return (
                w["status"] == "CANCELLED"
                or w["cancellation_epoch"] != cancellation_epoch
            )

    @staticmethod
    def _settle_budget(w, t, *, elapsed=None, usage=None):
        """Once-only settlement, including late/cancelled/failed calculations."""
        if t.get("reservation_reconciled"):
            return
        usage = usage or {}
        w["reserved"]["compute_seconds"] -= t.get("compute_reservation_seconds", 0)
        observed = elapsed if elapsed is not None else t.get("compute_elapsed_seconds")
        if observed is None:
            observed = (
                t.get("compute_reservation_seconds", 0)
                if t.get("calculation_started_at") or t.get("status") == "RUNNING"
                else 0
            )
            t["compute_usage_basis"] = (
                "CONSERVATIVE_RESERVATION_CHARGE" if observed else "NOT_STARTED"
            )
        else:
            t["compute_usage_basis"] = "OBSERVED_CALCULATOR_ELAPSED"
        w["usage"]["compute_seconds"] += max(0, observed) + (
            usage.get("compute_seconds") or 0
        )
        if t["kind"] == "HOST":
            w["reserved"]["host_requests"] -= 1
            w["usage"]["host_requests"] += 1
        t["reservation_reconciled"] = True

    def _stage_compute(
        self, task_id, result, event_id, payload, expected_revision=None
    ):
        """Run trusted code without holding the metadata writer; final CAS fences races."""
        with self.store.connection() as c:
            old = self.store.duplicate(c, event_id, payload)
            if old is not None:
                return {"duplicate": old}
            row = c.execute(
                "SELECT metadata FROM tasks WHERE id=?", (task_id,)
            ).fetchone()
            if row is None:
                raise ValueError("Unknown task")
            t = json.loads(row[0])
            w, request = self._work(c, t["work_order_id"])
            current = self._current(c, t["work_order_id"])
            if t["status"] == "RUNNING" and result["terminal_status"] == "COMPLETE":
                if (
                    t.get("acceptance_event_id") == event_id
                    and t.get("acceptance_payload_hash") == payload
                ):
                    if t.get("staged_result_ref"):
                        saved = self.store.get(
                            t["staged_result_ref"], limit=64 * 1024 * 1024
                        )
                        if (
                            saved["task_id"] != task_id
                            or saved["acceptance_payload_hash"] != payload
                            or saved["implementation_hash"]
                            != self.registry.implementation_hash
                        ):
                            raise ValueError("Staged calculator binding mismatch")
                        return {
                            "computed": HandlerResult(**saved["handler_result"]),
                            "elapsed": saved["elapsed"],
                            "actual_reads": saved["actual_reads"],
                            "computed_at": saved["computed_at"],
                        }
                    return {"in_progress": True}
                raise ValueError(
                    "Task acceptance already running; explicit owner reconciliation required"
                )
            if result["terminal_status"] != "COMPLETE":
                return {}
            if (
                w["status"] in TERMINAL
                or w["status"] in {"PAUSED_USER", "PAUSED_USAGE_LIMIT"}
                or t["status"] != "CLAIMED"
            ):
                return {}
            if any(
                result[k] != t[k]
                for k in (
                    "task_id",
                    "dispatch_hash",
                    "claim_owner",
                    "claim_nonce",
                    "lease_generation",
                    "attempt_generation",
                    "cancellation_epoch",
                )
            ):
                return {}
            if (
                t["cancellation_epoch"] != w["cancellation_epoch"]
                or t["authority_hash"] != w["authority_hash"]
            ):
                return {}
            if request["adapter"] == "HOST_ASSISTED" and t["kind"] == "HOST":
                from .capabilities import validate_capability_manifest

                try:
                    capability = validate_capability_manifest(
                        request["capabilities"],
                        expected_nonce=request.get("capability_nonce"),
                        at=self.clock(),
                        require_isolation=t["profile_id"] in {"H3", "H5", "H7"},
                    )
                    if not capability["admitted"]:
                        return {}
                except ValueError:
                    return {}
            if t["capability_manifest_hash"] != digest(request.get("capabilities", {})):
                return {}
            if t["implementation_hash"] != self.registry.implementation_hash:
                return {}
            if t["input_projection_hash"] != self._input_hash(t["node"], request):
                return {}
            if t["kind"] == "HOST":
                from .profiles import compile_profile, materialize_profile

                profile = compile_profile(t["profile_id"])
                guidance = materialize_profile(
                    profile, Path(__file__).resolve().parents[3] / "skills"
                )
                if (
                    profile.profile_hash != t["profile_hash"]
                    or guidance["instructions_hash"] != t["instructions_hash"]
                ):
                    return {}
            bindings = self._bindings(
                t["node"], request, current, t.get("view_parent_keys", ())
            )
            if bindings is None or any(
                k not in bindings
                or bindings[k]["projected_input_hash"] != v["projected_input_hash"]
                for k, v in t["parent_bindings"].items()
            ):
                return {}
            if (
                instant(result["started_at"]) > instant(result["completed_at"])
                or instant(result["completed_at"]) > instant(self.clock())
                or instant(self.clock()) > instant(t["lease_until"])
            ):
                return {}
            if instant(self.clock()) > instant(t["deadline_at"]):
                return {}
            t["status"] = "RUNNING"
            t["acceptance_event_id"] = event_id
            t["acceptance_payload_hash"] = payload
            t["calculation_started_at"] = self.clock()
            t["acceptance_expected_revision"] = expected_revision
            t["staged_host_result_ref"] = self.store.put(result, limit=128 * 1024)
            c.execute(
                "UPDATE tasks SET metadata=? WHERE id=?",
                (canonical(t).decode(), task_id),
            )
        host_output = result["output"] if t["kind"] == "HOST" else None
        if (
            t["step_id"] == "P05"
            and request["adapter"] == "HOST_ASSISTED"
            and host_output is None
        ):
            final = w.get("final_coverage", {})
            if final.get("allocation_hash") == current.get("ROUND:N06", {}).get(
                "output", {}
            ).get("allocation_hash"):
                host_output = {
                    "status": "ANALYSIS_COMPLETE",
                    "coverage_ref": final.get("coverage_refs", {}).get(t["scope"]),
                }
        if host_output is not None:
            exact_keys(host_output, HOST_OUTPUT_KEYS, {"status"})
            from .feedback import corrections, workers

            corrections(host_output)
            workers(host_output)

            def check(v):
                if isinstance(v, dict):
                    if set(v) & {
                        "stakes",
                        "coins",
                        "p_bullseye",
                        "p_partial_only",
                        "p_miss",
                        "confidence_value",
                        "official_write_mode",
                        "actor_kind",
                    }:
                        raise ValueError(
                            "Host cannot replace numerical output or authority"
                        )
                    for x in v.values():
                        check(x)
                elif isinstance(v, list):
                    for x in v:
                        check(x)

            check(host_output)
        elif result["output"] != {"calculator": "RUN_MANDATORY"}:
            raise ValueError("Registered mandatory calculator request required")
        ctx = HandlerContext(
            request,
            t["scope"],
            t["step_id"],
            {k: v for k, v in current.items() if k in bindings},
            self.store.root,
            self.clock(),
            host_output,
            cancellation_check=lambda: self._cancelled(
                t["work_order_id"], t["cancellation_epoch"]
            ),
            artifact_resolver=self.artifacts.resolve,
        )
        gate = self._calculation_gate(t["scope"], t["step_id"], current, request)
        if t["step_id"] == "K06" and t.get("input_view_ref"):
            omitted = self.store.get(t["input_view_ref"]).get("critical_omissions", [])
            if omitted:
                gate = HandlerResult(
                    "INCOMPLETE",
                    {
                        "question_id": t["scope"],
                        "reason_code": "CRITICAL_SCIENTIFIC_REVIEW_VIEW_WITHHELD",
                        "critical_omissions": omitted,
                    },
                    calculation_status="NOT_RUN",
                )
        before = time.monotonic()
        try:
            computed = gate or self.registry.handlers.get(
                t["step_id"],
                lambda c: HandlerResult(
                    "INCOMPLETE", {"reason_code": "HANDLER_UNIMPLEMENTED"}
                ),
            )(ctx)
            if not isinstance(computed, HandlerResult):
                raise ValueError("Handler contract violation")
        finally:
            elapsed = time.monotonic() - before
            # This is execution evidence only: it never promotes a numerical output.
            with self.store.connection() as execution:
                row = execution.execute(
                    "SELECT metadata FROM tasks WHERE id=?", (task_id,)
                ).fetchone()
                actual = json.loads(row[0])
                if actual.get("acceptance_event_id") == event_id:
                    actual["compute_elapsed_seconds"] = elapsed
                    actual["calculator_completed_at"] = self.clock()
                    execution.execute(
                        "UPDATE tasks SET metadata=? WHERE id=?",
                        (canonical(actual).decode(), task_id),
                    )
        if elapsed > t.get("compute_reservation_seconds", 2) + 0.05:
            computed = HandlerResult(
                "INCOMPLETE",
                {
                    "reason_code": "CALCULATOR_TIME_BOUND_EXCEEDED",
                    "elapsed_seconds": str(elapsed),
                    "reserved_seconds": t.get("compute_reservation_seconds"),
                },
            )
        computed_at = self.clock()
        staged_result = computed.as_dict()
        staged_result["output"] = self.artifacts.compact(staged_result["output"])
        saved = {
            "task_id": task_id,
            "acceptance_payload_hash": payload,
            "implementation_hash": self.registry.implementation_hash,
            "handler_result": staged_result,
            "elapsed": elapsed,
            "actual_reads": sorted(ctx.reads),
            "computed_at": computed_at,
        }
        staged_ref = self.store.put(saved, limit=64 * 1024 * 1024)
        with self.store.connection() as execution:
            row = execution.execute(
                "SELECT metadata FROM tasks WHERE id=?", (task_id,)
            ).fetchone()
            actual = json.loads(row[0])
            if (
                actual.get("acceptance_event_id") == event_id
                and actual.get("acceptance_payload_hash") == payload
            ):
                actual["staged_result_ref"] = staged_ref
                execution.execute(
                    "UPDATE tasks SET metadata=? WHERE id=?",
                    (canonical(actual).decode(), task_id),
                )
        return {
            "computed": computed,
            "elapsed": elapsed,
            "actual_reads": sorted(ctx.reads),
            "computed_at": computed_at,
        }

    def recover_staged(self, task_id):
        """Finish a durably completed calculator through the unchanged acceptance fences.

        Unknown running owners are never relaunched. An orphan blob is insufficient;
        both immutable results must be linked by the exact running attempt.
        """
        with self.store.connection(write=False) as c:
            row = c.execute(
                "SELECT metadata FROM tasks WHERE id=?", (task_id,)
            ).fetchone()
            if row is None:
                raise ValueError("Unknown task")
            task = json.loads(row[0])
        if (
            task["status"] != "RUNNING"
            or not task.get("staged_result_ref")
            or not task.get("staged_host_result_ref")
        ):
            raise ValueError(
                "No durably completed staged calculator; reconcile actual owner"
            )
        result = self.store.get(task["staged_host_result_ref"], limit=128 * 1024)
        return self.accept(
            task_id,
            result,
            event_id=task["acceptance_event_id"],
            expected_revision=task.get("acceptance_expected_revision"),
        )

    def accept(self, task_id, result, *, event_id, expected_revision=None):
        allowed = {
            "task_id",
            "dispatch_hash",
            "claim_owner",
            "claim_nonce",
            "lease_generation",
            "attempt_generation",
            "cancellation_epoch",
            "started_at",
            "completed_at",
            "terminal_status",
            "output",
            "usage",
            "actual_operations",
            "host_run_ref",
        }
        exact_keys(
            result, allowed, allowed - {"usage", "actual_operations", "host_run_ref"}
        )
        validate_json(result)
        if result["terminal_status"] not in {
            "COMPLETE",
            "TRANSPORT_FAILURE",
            "MALFORMED_OUTPUT",
            "TECHNICAL_FAILURE",
            "CAPABILITY_UNAVAILABLE",
            "USAGE_LIMIT",
            "CANCELLED",
            "TIMEOUT",
            "INTERRUPTED",
        }:
            raise ValueError("Unknown host terminal status")
        if not isinstance(
            result["actual_operations"] if "actual_operations" in result else [], list
        ):
            raise ValueError("Actual operation receipts must be a list")
        if (
            result["terminal_status"] == "COMPLETE"
            and result.get("output", {}).get("status") is not None
            and result["output"]["status"]
            not in {"ANALYSIS_COMPLETE", "CONDITIONAL", "INCOMPLETE", "UNAVAILABLE"}
        ):
            raise ValueError("Unknown analytical output status")
        usage = result.get("usage", {})
        exact_keys(
            usage,
            {
                "requests",
                "input_tokens",
                "output_tokens",
                "compute_seconds",
                "external_fetches",
                "bytes",
                "wall_ms",
                "provenance",
                "unknown_fields",
            },
        )
        for key, value in usage.items():
            if key == "provenance":
                if not isinstance(value, str) or len(value) > 512:
                    raise ValueError("Bounded usage provenance string required")
                continue
            if key == "unknown_fields":
                if (
                    not isinstance(value, list)
                    or any(
                        k
                        not in {
                            "requests",
                            "input_tokens",
                            "output_tokens",
                            "compute_seconds",
                            "external_fetches",
                            "bytes",
                            "wall_ms",
                        }
                        for k in value
                    )
                    or any(usage.get(k) is not None for k in value)
                ):
                    raise ValueError("Unknown usage fields must be explicit nulls")
                continue
            if value is None:
                continue
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or value < 0
            ):
                raise ValueError("Invalid nonnegative observed usage")
            if key != "compute_seconds" and type(value) is not int:
                raise ValueError("Observed counts/tokens/bytes must be integers")
        payload = digest(
            {
                "command": "accept",
                "task_id": task_id,
                "result": result,
                "expected_revision": expected_revision,
            }
        )
        # Quarantine before acceptance; failed/stale results remain historical, never current.
        quarantine_ref = self.store.put(result, limit=128 * 1024)
        self.registry.verify_implementation()
        staged = self._stage_compute(
            task_id, result, event_id, payload, expected_revision
        )
        if "duplicate" in staged:
            return staged["duplicate"]
        if staged.get("in_progress"):
            return {"status": "ACCEPTANCE_IN_PROGRESS", "task_id": task_id}
        with self.store.connection() as c:
            old = self.store.duplicate(c, event_id, payload)
            if old is not None:
                return old
            row = c.execute(
                "SELECT metadata FROM tasks WHERE id=?", (task_id,)
            ).fetchone()
            if row is None:
                raise ValueError("Unknown task")
            t = json.loads(row[0])
            wid = t["work_order_id"]
            w, request = self._work(c, wid)
            current = self._current(c, wid)
            failures = []
            if w["status"] in TERMINAL or w["status"] in {
                "PAUSED_USER",
                "PAUSED_USAGE_LIMIT",
            }:
                failures.append("WORK_ORDER_NOT_ATTACHABLE")
            expected_state = (
                "RUNNING"
                if result["terminal_status"] == "COMPLETE"
                else t["status"]
                if t["status"] in {"CLAIMED", "RUNNING"}
                else "CLAIMED"
            )
            if (
                t["status"] != expected_state
                or result["terminal_status"] == "COMPLETE"
                and t.get("acceptance_event_id") != event_id
            ):
                failures.append("ATTEMPT_NOT_CURRENT_NONTERMINAL")
            for k in (
                "task_id",
                "dispatch_hash",
                "claim_owner",
                "claim_nonce",
                "lease_generation",
                "attempt_generation",
                "cancellation_epoch",
            ):
                if result[k] != t[k]:
                    failures.append("STALE_" + k.upper())
            if (
                t["cancellation_epoch"] != w["cancellation_epoch"]
                or t["authority_hash"] != w["authority_hash"]
            ):
                failures.append("AUTHORITY_CANCEL_FENCE")
            if request["adapter"] == "HOST_ASSISTED" and t["kind"] == "HOST":
                from .capabilities import validate_capability_manifest

                try:
                    capability = validate_capability_manifest(
                        request["capabilities"],
                        expected_nonce=request.get("capability_nonce"),
                        at=self.clock(),
                        require_isolation=t["profile_id"] in {"H3", "H5", "H7"},
                    )
                    if not capability["admitted"]:
                        failures.append("CAPABILITY_UNAVAILABLE")
                except ValueError:
                    failures.append("CAPABILITY_MANIFEST_STALE_OR_INVALID")
            completed = instant(result["completed_at"])
            started = instant(result["started_at"])
            if (
                started > completed
                or completed > instant(self.clock())
                or completed > instant(t["deadline_at"])
                or completed > instant(t["lease_until"])
                or instant(self.clock()) > instant(t["lease_until"])
                or instant(self.clock()) > instant(t["deadline_at"])
            ):
                failures.append("TIMING_OR_LEASE_REJECTED")
            bindings = self._bindings(
                t["node"], request, current, t.get("view_parent_keys", ())
            )
            if bindings is None or any(
                k not in bindings
                or bindings[k]["projected_input_hash"] != v["projected_input_hash"]
                for k, v in t["parent_bindings"].items()
            ):
                failures.append("STALE_PARENT_VECTOR")
            self.registry.verify_implementation()
            if t["capability_manifest_hash"] != digest(request.get("capabilities", {})):
                failures.append("CAPABILITY_MANIFEST_REPLACED")
            if t["implementation_hash"] != self.registry.implementation_hash:
                failures.append("IMPLEMENTATION_DRIFT")
            if t["input_projection_hash"] != self._input_hash(t["node"], request):
                failures.append("INPUT_VERSION_REPLACED")
            if t["kind"] == "HOST":
                from .profiles import compile_profile, materialize_profile

                profile = compile_profile(t["profile_id"])
                guidance = materialize_profile(
                    profile, Path(__file__).resolve().parents[3] / "skills"
                )
                if (
                    profile.profile_hash != t["profile_hash"]
                    or guidance["instructions_hash"] != t["instructions_hash"]
                ):
                    failures.append("PROFILE_SKILL_DRIFT")
            if failures:
                # A second callback is historical data; never rewrite an accepted
                # or explicitly reconciled terminal attempt or republish its pointer.
                if t["status"] not in {"ACCEPTED", "INTERRUPTED", "STALE_REJECTED"}:
                    self._settle_budget(
                        w,
                        t,
                        elapsed=staged.get("elapsed"),
                        usage=result.get("usage", {}),
                    )
                    t["status"] = "STALE_REJECTED"
                    c.execute(
                        "UPDATE tasks SET metadata=? WHERE id=?",
                        (canonical(t).decode(), task_id),
                    )
                    self._save(c, w)
                return self.store.event(
                    c,
                    event_id,
                    payload,
                    {
                        "status": "STALE_REJECTED",
                        "reasons": failures,
                        "quarantine_ref": quarantine_ref,
                    },
                    wid,
                    self.clock(),
                )
            usage = result.get("usage", {})
            if result["terminal_status"] != "COMPLETE":
                self._settle_budget(w, t, usage=usage)
                t["status"] = "FAILED"
                t["failure_code"] = result["terminal_status"]
                c.execute(
                    "UPDATE tasks SET metadata=? WHERE id=?",
                    (canonical(t).decode(), task_id),
                )
                if result["terminal_status"] == "USAGE_LIMIT":
                    w["status"] = "PAUSED_USAGE_LIMIT"
                    w["stop_reason"] = "Confirmed host usage limit; no paid fallback"
                elif result["terminal_status"] == "CAPABILITY_UNAVAILABLE":
                    w["status"] = "BLOCKED_CAPABILITY"
                    w["stop_reason"] = (
                        "Admitted host capability unavailable for "
                        + t["profile_id"]
                        + ":"
                        + t["step_id"]
                    )
                w["revision"] += 1
                self._save(c, w)
                return self.store.event(
                    c,
                    event_id,
                    payload,
                    {
                        "status": "FAILED",
                        "revision": w["revision"],
                        "quarantine_ref": quarantine_ref,
                    },
                    wid,
                    self.clock(),
                )
            host_output = None
            if t["kind"] == "HOST":
                host_output = result["output"]
                exact_keys(host_output, HOST_OUTPUT_KEYS, {"status"})

                def no_numeric_override(v):
                    if isinstance(v, dict):
                        if set(v) & {
                            "stakes",
                            "coins",
                            "p_bullseye",
                            "p_partial_only",
                            "p_miss",
                            "confidence_value",
                            "official_write_mode",
                            "actor_kind",
                        }:
                            raise ValueError(
                                "Host cannot replace final numerical cells or authority"
                            )
                        for x in v.values():
                            no_numeric_override(x)
                    elif isinstance(v, list):
                        for x in v:
                            no_numeric_override(x)

                no_numeric_override(host_output)
            # Code-owned mandatory handler runs on real frozen input; renderer/host cannot replace it.
            if "computed" not in staged:
                raise ValueError(
                    "Trusted calculator was not staged under current admission"
                )
            computed = staged["computed"]
            elapsed = staged["elapsed"]
            if t["kind"] == "DETERMINISTIC" and result["output"] != {
                "calculator": "RUN_MANDATORY"
            }:
                raise ValueError(
                    "Deterministic output must request the registered mandatory calculator"
                )
            self._settle_budget(w, t, elapsed=elapsed, usage=usage)
            for key in ("external_fetches", "bytes"):
                w["usage"][key] += usage.get(key) or 0
                if w["usage"][key] > w["budget"]["max_" + key]:
                    raise ValueError("Actual usage exceeded reserved cycle allowance")
            for key in ("input_tokens", "output_tokens"):
                if usage.get(key) is not None:
                    w["usage"][key] = (w["usage"][key] or 0) + usage[key]
            w["revision"] += 1
            receipt = {
                "schema_version": 1,
                "work_order_id": wid,
                "scope": t["scope"],
                "step_id": t["step_id"],
                "task_id": task_id,
                "dispatch_hash": t["dispatch_hash"],
                "request_ref": w["request_ref"],
                "implementation_hash": self.registry.implementation_hash,
                "input_projection_hash": t["input_projection_hash"],
                "dependency_bindings": bindings,
                "actual_reads": staged["actual_reads"],
                "authority_hash": w["authority_hash"],
                "capability_manifest_hash": t["capability_manifest_hash"],
                "profile_id": t["profile_id"],
                "execution_kind": request["adapter"]
                if t["kind"] == "HOST"
                else "DETERMINISTIC",
                "computed_at": staged["computed_at"],
                "checked_at": self.clock(),
                "accepted_at": self.clock(),
                "acceptance_generation": w["revision"],
                "host_result_ref": quarantine_ref,
                **computed.as_dict(),
            }
            receipt["output"] = self.artifacts.compact(receipt["output"])
            rid = digest(receipt)
            receipt["receipt_id"] = rid
            ref = self.store.put(receipt, limit=128 * 1024)
            c.execute(
                "INSERT INTO receipts VALUES(?,?,?,?,?,?)",
                (rid, wid, t["scope"], t["step_id"], ref, self.clock()),
            )
            c.execute(
                "INSERT INTO current_receipts VALUES(?,?,?,?) ON CONFLICT(work_order,scope,step_id) DO UPDATE SET receipt_id=excluded.receipt_id",
                (wid, t["scope"], t["step_id"], rid),
            )
            t["status"] = "ACCEPTED"
            t["receipt_id"] = rid
            c.execute(
                "UPDATE tasks SET metadata=? WHERE id=?",
                (canonical(t).decode(), task_id),
            )
            if t["step_id"] == "P06":
                w["current_package_ref"] = ref
                w["status"] = "ACTIVE"
            elif computed.outcome in {"INCOMPLETE", "FAILED"}:
                w["status"] = "INCOMPLETE_EVIDENCE"
            else:
                w["status"] = "ACTIVE"
            self._save(c, w)
            return self.store.event(
                c,
                event_id,
                payload,
                {
                    "status": "ACCEPTED",
                    "receipt_id": rid,
                    "outcome": computed.outcome,
                    "revision": w["revision"],
                },
                wid,
                self.clock(),
            )

    def control(self, work_order, action, *, expected_revision, event_id):
        if action not in {"pause", "cancel", "resume"}:
            raise ValueError("Unknown control action")
        payload = digest(
            {
                "command": action,
                "work_order": work_order,
                "expected_revision": expected_revision,
            }
        )
        with self.store.connection() as c:
            old = self.store.duplicate(c, event_id, payload)
            if old is not None:
                return old
            w, request = self._work(c, work_order)
            if w["revision"] != expected_revision:
                raise ValueError("Work-order CAS mismatch")
            if action == "cancel":
                w["status"] = "CANCELLED"
                w["cancellation_epoch"] += 1
                w["current_package_ref"] = None
            elif action == "pause":
                w["status"] = "PAUSED_USER"
                w["cancellation_epoch"] += 1
            else:
                if w["status"] == "CANCELLED":
                    raise ValueError("Cancellation is terminal; new authority required")
                if instant(self.clock()) >= instant(request["deadline_at"]):
                    raise ValueError("Work-order lifetime elapsed")
                w["status"] = "ACTIVE"
                w["stop_reason"] = None
            w["revision"] += 1
            self._save(c, w)
            return self.store.event(c, event_id, payload, w, work_order, self.clock())

    def retry(
        self,
        task_id,
        *,
        reason_code,
        event_id,
        owner_stopped=False,
        expected_revision=None,
    ):
        if reason_code not in {
            "TRANSPORT_FAILURE",
            "MALFORMED_OUTPUT",
            "TECHNICAL_REPAIR",
            "OWNER_RECONCILED_STOPPED",
            "CAPABILITY_RESTORED",
        }:
            raise ValueError("Retry reason must be admitted")
        payload = digest(
            {
                "command": "retry",
                "task_id": task_id,
                "reason_code": reason_code,
                "owner_stopped": owner_stopped,
                "expected_revision": expected_revision,
            }
        )
        with self.store.connection() as c:
            old = self.store.duplicate(c, event_id, payload)
            if old is not None:
                return old
            row = c.execute(
                "SELECT metadata FROM tasks WHERE id=?", (task_id,)
            ).fetchone()
            if row is None:
                raise ValueError("Unknown task")
            t = json.loads(row[0])
            w, request = self._work(c, t["work_order_id"])
            if expected_revision is not None and expected_revision != w["revision"]:
                raise ValueError("Work-order CAS mismatch")
            if not self._admit(w, request):
                raise ValueError("Retry admission closed")
            if t["status"] == "ACCEPTED":
                raise ValueError(
                    "Accepted task cannot be retried without a versioned correction"
                )
            if (
                t["status"] in {"CLAIMED", "RUNNING", "WAITING_HOST"}
                and not owner_stopped
            ):
                raise ValueError(
                    "Unknown owner must be reconciled; lease expiry is not termination"
                )
            if t["status"] in {"CLAIMED", "RUNNING", "WAITING_HOST"}:
                self._settle_budget(w, t)
            repair_key = t.get("repair_key", t["node"])
            count = w["repairs"].get(repair_key, 0)
            if count >= w["budget"]["max_repairs_per_input"]:
                raise ValueError("Shared same-input repair ceiling exhausted")
            w["repairs"][repair_key] = count + 1
            t["status"] = "INTERRUPTED"
            t["lease_generation"] += 1
            t["reconciled_stopped"] = owner_stopped
            c.execute(
                "UPDATE tasks SET metadata=? WHERE id=?",
                (canonical(t).decode(), task_id),
            )
            w["revision"] += 1
            w["status"] = "ACTIVE"
            self._save(c, w)
            return self.store.event(
                c,
                event_id,
                payload,
                {
                    "status": "RETRY_ADMITTED",
                    "revision": w["revision"],
                    "attempt_generation": count + 1,
                },
                w["work_order_id"],
                self.clock(),
            )

    def correct(self, work_order, patch, *, expected_revision, event_id):
        """Apply bounded input correction; code computes actual descendants, never AI stakes."""
        exact_keys(
            patch,
            {"scope", "changes", "reason", "evidence_refs"},
            {"scope", "changes", "reason", "evidence_refs"},
        )
        if not patch["reason"] or not patch["evidence_refs"]:
            raise ValueError("Correction requires evidence and rationale")
        if not isinstance(patch["changes"], dict):
            raise ValueError("Changes must be a typed input patch")
        forbidden = {
            "stakes",
            "coins",
            "p_bullseye",
            "p_partial_only",
            "p_miss",
            "confidence_value",
            "policy",
            "authority_ref",
        }
        if forbidden & set(patch["changes"]):
            raise ValueError(
                "Correction cannot replace final cells or preference/authority"
            )
        payload = digest(
            {
                "command": "correct",
                "work_order": work_order,
                "patch": patch,
                "expected_revision": expected_revision,
            }
        )
        with self.store.connection() as c:
            old = self.store.duplicate(c, event_id, payload)
            if old is not None:
                return old
            w, request = self._work(c, work_order)
            if expected_revision != w["revision"]:
                raise ValueError("Work-order CAS mismatch")
            if w["status"] == "CANCELLED":
                raise ValueError(
                    "Cancelled authority cannot be renewed by a correction"
                )
            scope = patch["scope"]
            updated = deepcopy(request)
            keys = set(patch["changes"])
            if scope in request["question_ids"]:
                q = next(q for q in updated["questions"] if q["question_id"] == scope)
                allowed = {
                    "target",
                    "payoff",
                    "confidence",
                    "model",
                    "law",
                    "answers",
                    "source_ids",
                    "release_uses",
                    "claims",
                    "dataset",
                    "rows",
                    "parameter_basis",
                    "selection",
                    "independent_fields",
                    "sections",
                    "captured_fields",
                    "limitations",
                    "anchor",
                    "target_hash",
                    "data_hash",
                    "payoff_hash",
                    "recipe_hash",
                    "analysis_hash",
                    "source_parser",
                    "capture_binding",
                    "scenario_tree",
                    "scenario_outcome_space",
                    "scenario_parameter_basis",
                    "void_probability",
                    "void_parameter_basis",
                    "publication_status_recipe",
                }
                if keys - allowed:
                    raise ValueError("Unadmitted question input correction")
                q.update(patch["changes"])
                seeds = set()
                if keys & {
                    "target",
                    "target_hash",
                    "captured_fields",
                    "sections",
                    "independent_fields",
                    "capture_binding",
                }:
                    seeds.add(f"{scope}:A02")
                if keys & {"payoff", "payoff_hash"}:
                    seeds.update(f"{scope}:{x}" for x in ("B01", "B02", "B03"))
                if "confidence" in keys:
                    seeds.add(f"{scope}:L06")
                if "answers" in keys:
                    seeds.add(f"{scope}:L01")
                if keys & {
                    "source_ids",
                    "release_uses",
                    "claims",
                    "rows",
                    "dataset",
                    "data_hash",
                    "anchor",
                }:
                    seeds.add(f"{scope}:D02")
                if keys & {
                    "model",
                    "law",
                    "parameter_basis",
                    "selection",
                    "recipe_hash",
                    "scenario_tree",
                    "scenario_outcome_space",
                    "scenario_parameter_basis",
                    "void_probability",
                    "void_parameter_basis",
                    "publication_status_recipe",
                }:
                    seeds.update(f"{scope}:{x}" for x in ("H01", "H02", "H03", "H04"))
                if "analysis_hash" in keys:
                    seeds.add(f"{scope}:P04")
            elif scope in request.get("sources", {}):
                if keys - {
                    "raw",
                    "status",
                    "published_at",
                    "available_at",
                    "vintage_evidence",
                    "snapshot_hash",
                    "checked_at",
                    "error",
                    "acquisition_receipt_ref",
                    "raw_ref",
                }:
                    raise ValueError("Unadmitted source correction")
                updated["sources"][scope].update(patch["changes"])
                seeds = {f"{scope}:E02"}
            elif scope == "ROUND" and keys == {"mechanics"}:
                updated["mechanics"] = patch["changes"]["mechanics"]
                seeds = {"ROUND:B04"}
            else:
                raise ValueError("Correction outside configured scope")
            current = self._current(c, work_order)
            affected = set(seeds)
            changed = True
            while changed:
                changed = False
                for node in self.registry.nodes(request):
                    # A readiness projection is rechecked after its producer, without eagerly refitting science.
                    deps = self.registry.dependencies(node, request)
                    if node not in affected and any(
                        k in affected and p != "SCIENTIFIC_READINESS"
                        for k, p in deps.items()
                    ):
                        affected.add(node)
                        changed = True
            for node in affected:
                sc, st = node.rsplit(":", 1)
                c.execute(
                    "DELETE FROM current_receipts WHERE work_order=? AND scope=? AND step_id=?",
                    (work_order, sc, st),
                )
            ref = self.store.put(updated)
            w["request_ref"] = ref
            w["revision"] += 1
            w["status"] = "ACTIVE"
            w["current_package_ref"] = None
            c.execute(
                "UPDATE work_orders SET request_ref=? WHERE id=?", (ref, work_order)
            )
            self._save(c, w)
            return self.store.event(
                c,
                event_id,
                payload,
                {
                    "status": "CORRECTION_ACCEPTED",
                    "revision": w["revision"],
                    "invalidated": sorted(affected),
                    "input_ref": ref,
                },
                work_order,
                self.clock(),
            )

    def export(self, work_order, output):
        """Always export every configured status; a partial packet never implies completion."""
        output = scoped_path(self.store.workspace, Path(output).absolute())
        with self.store.connection(write=False) as c:
            w, request = self._work(c, work_order)
            current = self._current(c, work_order)
            compatible = bool(
                w["current_package_ref"] and self._valid("ROUND:P06", request, current)
            )
            if compatible:
                r = self.store.get(w["current_package_ref"])
                packet = self.artifacts.resolve(r["output"])
            else:
                rows = []
                for qid in request["question_ids"]:
                    r = current.get(f"{qid}:P04")
                    rows.append(
                        self.artifacts.resolve(r["output"])
                        if r and self._valid(f"{qid}:P04", request, current)
                        else {
                            "question_id": qid,
                            "answer": None,
                            "confidence": None,
                            "coins": None,
                            "status": "INCOMPLETE",
                            "reason": w.get("stop_reason")
                            or "No current reproduced calculation",
                        }
                    )
                packet = {
                    "schema_version": 1,
                    "work_order_id": work_order,
                    "rows": rows,
                    "portfolio": None,
                    "status": w["status"],
                    "entry_status": "PROPOSED_NOT_ENTERED",
                }
            envelope = {
                "schema_version": 1,
                "adapter": request["adapter"],
                "work_order_id": work_order,
                "status": w["status"]
                if compatible or not w["current_package_ref"]
                else "STALE_IMPLEMENTATION_OR_INPUTS",
                "packet": packet,
                "accepted_package_ref": w["current_package_ref"]
                if compatible
                else None,
                "historical_package_ref": None
                if compatible
                else w["current_package_ref"],
                "usage": w["usage"],
                "delivered_at": self.clock(),
                "entry_status": "PROPOSED_NOT_ENTERED",
                "limitations": [
                    "Software/replay correctness does not establish predictive calibration or live host readiness."
                ],
            }
        from .chronology import classify_export

        envelope["chronology"] = classify_export(
            packet,
            current,
            request,
            exported_at=envelope["delivered_at"],
            compatible=compatible,
        )
        from .render import render_proposal_markdown

        envelope["readable_markdown"] = render_proposal_markdown(envelope)
        raw = canonical(envelope)
        output.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        # Hash-identical exports are idempotent. A changed packet uses an explicit new path.
        if output.exists():
            previous = json.loads(output.read_text())
            compare = dict(previous)
            compare.pop("delivered_at", None)
            if "chronology" in compare:
                compare["chronology"] = {
                    k: v
                    for k, v in compare["chronology"].items()
                    if k not in {"exported_at", "exported_after_lock"}
                }
            other = dict(envelope)
            other.pop("delivered_at", None)
            if "chronology" in other:
                other["chronology"] = {
                    k: v
                    for k, v in other["chronology"].items()
                    if k not in {"exported_at", "exported_after_lock"}
                }
            if compare != other:
                raise ValueError(
                    "Export path already contains a different immutable package"
                )
            return previous
        fd = __import__("os").open(
            output,
            __import__("os").O_WRONLY
            | __import__("os").O_CREAT
            | __import__("os").O_EXCL,
            0o600,
        )
        with __import__("os").fdopen(fd, "wb") as f:
            f.write(raw)
            f.flush()
            __import__("os").fsync(f.fileno())
        return envelope

    def reserve_external(
        self, work_order, source_id, *, max_bytes=256 * 1024, event_id, final=False
    ):
        """Reserve one actual fetch attempt and worst-case bytes before external I/O."""
        if type(max_bytes) is not int or not 0 < max_bytes <= 256 * 1024:
            raise ValueError("External payload ceiling outside source policy")
        payload = digest(
            {
                "command": "reserve_external",
                "work_order": work_order,
                "source_id": source_id,
                "max_bytes": max_bytes,
                "final": final,
            }
        )
        with self.store.connection() as c:
            old = self.store.duplicate(c, event_id, payload)
            if old is not None:
                return old
            w, request = self._work(c, work_order)
            if source_id not in request.get("sources", {}):
                raise ValueError("Source outside current admitted plan")
            if not self._admit(w, request, final=final):
                raise ValueError("Cycle admission closed")
            fraction = 1 if final else 0.8
            if (
                w["usage"]["external_fetches"] + w["reserved"]["external_fetches"] + 1
                > w["budget"]["max_external_fetches"] * fraction
            ):
                raise ValueError("External fetch cycle/final-reserve ceiling exhausted")
            if (
                w["usage"]["bytes"] + w["reserved"]["bytes"] + max_bytes
                > w["budget"]["max_bytes"] * fraction
            ):
                raise ValueError("External byte cycle/final-reserve ceiling exhausted")
            rid = "fetch-" + digest([work_order, source_id, event_id])[:24]
            reservation = {
                "reservation_id": rid,
                "source_id": source_id,
                "max_bytes": max_bytes,
                "status": "RESERVED",
                "final": final,
                "reserved_at": self.clock(),
            }
            w["external_reservations"][rid] = reservation
            w["reserved"]["external_fetches"] += 1
            w["reserved"]["bytes"] += max_bytes
            w["revision"] += 1
            self._save(c, w)
            return self.store.event(
                c, event_id, payload, reservation, work_order, self.clock()
            )

    def finish_external(self, reservation_id, *, actual_bytes, success, event_id):
        """Failures consume their observed attempt; success is not inferred from no delta."""
        if (
            type(actual_bytes) is not int
            or actual_bytes < 0
            or type(success) is not bool
        ):
            raise ValueError("Invalid observed fetch usage")
        payload = digest(
            {
                "command": "finish_external",
                "reservation_id": reservation_id,
                "actual_bytes": actual_bytes,
                "success": success,
            }
        )
        with self.store.connection() as c:
            old = self.store.duplicate(c, event_id, payload)
            if old is not None:
                return old
            found = None
            for row in c.execute("SELECT id,metadata,request_ref FROM work_orders"):
                candidate = json.loads(row["metadata"])
                if reservation_id in candidate.get("external_reservations", {}):
                    found = candidate
                    break
            if found is None:
                raise ValueError("Unknown external reservation")
            w = found
            r = w["external_reservations"][reservation_id]
            if r["status"] != "RESERVED":
                raise ValueError("External reservation already reconciled")
            w["reserved"]["external_fetches"] -= 1
            w["reserved"]["bytes"] -= r["max_bytes"]
            w["usage"]["external_fetches"] += 1
            w["usage"]["bytes"] += actual_bytes
            r.update(
                status="COMPLETE" if success else "FAILED",
                actual_bytes=actual_bytes,
                completed_at=self.clock(),
            )
            if actual_bytes > r["max_bytes"]:
                w.setdefault("budget_overruns", []).append(
                    {
                        "reservation_id": reservation_id,
                        "reserved_bytes": r["max_bytes"],
                        "actual_bytes": actual_bytes,
                    }
                )
                if w["status"] not in TERMINAL:
                    w["status"] = "BUDGET_EXHAUSTED"
                    w["stop_reason"] = "Collector exceeded reserved source byte ceiling"
            w["revision"] += 1
            self._save(c, w)
            return self.store.event(
                c, event_id, payload, r, w["work_order_id"], self.clock()
            )

    def abandon_unstarted(
        self, task_id, *, event_id, reason="INPUT_REFRESH_BEFORE_LAUNCH"
    ):
        """Release a code-owned reservation that provably never obtained an owner."""
        payload = digest(
            {"command": "abandon_unstarted", "task_id": task_id, "reason": reason}
        )
        with self.store.connection() as c:
            old = self.store.duplicate(c, event_id, payload)
            if old is not None:
                return old
            row = c.execute(
                "SELECT metadata FROM tasks WHERE id=?", (task_id,)
            ).fetchone()
            if row is None:
                raise ValueError("Unknown task")
            t = json.loads(row[0])
            w, _ = self._work(c, t["work_order_id"])
            if (
                t["status"] not in {"RESERVED", "WAITING_HOST"}
                or t["claim_owner"] is not None
            ):
                raise ValueError(
                    "Task ownership is uncertain; explicit reconciliation required"
                )
            w["reserved"]["compute_seconds"] -= t.get("compute_reservation_seconds", 0)
            if t["kind"] == "HOST":
                w["reserved"]["host_requests"] -= 1
            t["status"] = "INTERRUPTED"
            t["interruption_reason"] = reason
            t["reservation_reconciled"] = True
            c.execute(
                "UPDATE tasks SET metadata=? WHERE id=?",
                (canonical(t).decode(), task_id),
            )
            w["revision"] += 1
            self._save(c, w)
            return self.store.event(
                c,
                event_id,
                payload,
                {"status": "UNSTARTED_RESERVATION_RELEASED", "revision": w["revision"]},
                w["work_order_id"],
                self.clock(),
            )

    def attach_final_coverage(
        self, work_order, coverage_refs, allocation_hash, *, event_id
    ):
        """Attach a code-produced scan occurrence, without moving numerical parents."""
        payload = digest(
            {
                "command": "attach_final_coverage",
                "work_order": work_order,
                "coverage_refs": coverage_refs,
                "allocation_hash": allocation_hash,
            }
        )
        with self.store.connection() as c:
            old = self.store.duplicate(c, event_id, payload)
            if old is not None:
                return old
            w, request = self._work(c, work_order)
            current = self._current(c, work_order)
            portfolio = current.get("ROUND:N06")
            if w["status"] in TERMINAL:
                raise ValueError(
                    "Terminal work order cannot accept a fresh coverage occurrence"
                )
            if (
                not portfolio
                or not self._valid("ROUND:N06", request, current)
                or portfolio["output"].get("allocation_hash") != allocation_hash
            ):
                raise ValueError("Coverage occurrence has obsolete allocation parents")
            if set(coverage_refs) != set(request["question_ids"]):
                raise ValueError("Final coverage question membership mismatch")
            for qid, reference in coverage_refs.items():
                value = self.store.get(reference, limit=128 * 1024)
                if (
                    value.get("allocation_hash") != allocation_hash
                    or value.get("question_id") != qid
                    or value.get("work_order_id") != work_order
                ):
                    raise ValueError("Final coverage reference scope mismatch")
            w["final_coverage"] = {
                "allocation_hash": allocation_hash,
                "coverage_refs": coverage_refs,
            }
            w["revision"] += 1
            self._save(c, w)
            return self.store.event(
                c,
                event_id,
                payload,
                {"status": "COVERAGE_OCCURRENCE_ATTACHED", "revision": w["revision"]},
                work_order,
                self.clock(),
            )

    def reconcile_stopped(self, task_id, *, host_ref, evidence_refs, event_id):
        """Settle a proven-stopped owner after cancellation, without resuming work."""
        if not evidence_refs:
            raise ValueError("Actual stopped-owner evidence required")
        payload = digest(
            {
                "command": "reconcile_stopped",
                "task_id": task_id,
                "host_ref": host_ref,
                "evidence_refs": evidence_refs,
            }
        )
        with self.store.connection() as c:
            old = self.store.duplicate(c, event_id, payload)
            if old is not None:
                return old
            row = c.execute(
                "SELECT metadata FROM tasks WHERE id=?", (task_id,)
            ).fetchone()
            if row is None:
                raise ValueError("Unknown task")
            t = json.loads(row[0])
            w, _ = self._work(c, t["work_order_id"])
            if t["claim_owner"] != host_ref or t["status"] not in {
                "CLAIMED",
                "RUNNING",
                "INTERRUPTED",
            }:
                raise ValueError("Stopped owner identity/state mismatch")
            self._settle_budget(w, t)
            t["status"] = "INTERRUPTED"
            t["stopped_owner_evidence_refs"] = list(evidence_refs)
            t["lease_generation"] += 1
            c.execute(
                "UPDATE tasks SET metadata=? WHERE id=?",
                (canonical(t).decode(), task_id),
            )
            w["revision"] += 1
            self._save(c, w)
            return self.store.event(
                c,
                event_id,
                payload,
                {
                    "status": "STOPPED_OWNER_SETTLED",
                    "work_order_status": w["status"],
                    "revision": w["revision"],
                },
                w["work_order_id"],
                self.clock(),
            )
