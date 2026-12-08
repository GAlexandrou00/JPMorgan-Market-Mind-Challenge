"""Allowlisted role contexts and scoped reads. Raw paths/chats are never tools."""

from __future__ import annotations
from copy import deepcopy
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re

SCIENTIFIC_FIELDS = frozenset(
    {
        "competition_id",
        "round_id",
        "question_id",
        "definition_version",
        "variable_id",
        "expression_AST",
        "resolver_selector",
        "physical_unit",
        "unit",
        "scale",
        "sign",
        "components",
        "denominator_definition",
        "observation_period",
        "session",
        "publication_clock",
        "revision_policy",
        "physical_support",
        "reporting_rule",
        "information_cutoff",
        "target_hash",
        "reporting_hash",
        "calendar",
        "availability_status",
    }
)
SCIENCE_TOP = frozenset(
    {
        "target",
        "cutoff",
        "claims",
        "observations",
        "external_forecasts",
        "dataset_manifest",
        "model_cards",
        "fits",
        "laws",
        "validation",
        "parameter_basis",
        "release_uses",
        "source_refs",
        "scientific_blockers",
        "eligibility",
        "code_receipts",
    }
)
NO_BLIND = frozenset(
    {
        "payoff",
        "payout",
        "bands",
        "stakes",
        "stake",
        "answer",
        "answers",
        "confidence",
        "coins",
        "candidate_rows",
        "objective",
        "portfolio",
        "raw",
        "raw_text",
        "text",
        "wording",
        "chat",
        "history",
        "qmd",
        "full_page",
    }
)


def hash_view(value):
    return hashlib.sha256(
        json.dumps(
            value, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode()
    ).hexdigest()


SCIENTIFIC_NESTED = SCIENTIFIC_FIELDS | frozenset(
    {
        "op",
        "args",
        "name",
        "id",
        "kind",
        "value",
        "values",
        "unit",
        "units",
        "quantum",
        "tie_rule",
        "status",
        "version",
        "rule_id",
        "negative_value_rule",
        "endpoint_bins",
        "minimum",
        "maximum",
        "lower",
        "upper",
        "inclusive",
        "publisher",
        "url",
        "series_id",
        "table_id",
        "row",
        "column",
        "population",
        "geography",
        "perimeter",
        "release",
        "stage",
        "target_period",
        "selectors",
        "required_source_timing",
        "extraction_formula",
        "evidence_refs",
        "row_id",
        "series_id",
        "target_definition_version",
        "period_start",
        "period_end",
        "observed_at",
        "first_available_at",
        "available_at",
        "available_at_status",
        "availability_status",
        "vintage_id",
        "vintage_evidence",
        "source_snapshot_hash",
        "source_hash",
        "reporting_rule_id",
        "forecast_id",
        "forecaster_id",
        "forecast_timestamp",
        "forecast_available_at",
        "forecast_horizon",
        "target_vintage",
        "forecast_value",
        "member_or_aggregate_definition",
        "origin",
        "target_available_at",
        "rows",
        "row_ids",
        "row_hashes",
        "excluded_rows",
        "reason_code",
        "manifest_hash",
        "data_hash",
        "transform_hash",
        "model_id",
        "family",
        "engine",
        "frequency",
        "baseline_definition",
        "response_definition",
        "features",
        "scale_feature",
        "setting",
        "primary_loss",
        "baseline",
        "preregistration_hash",
        "evidence_class",
        "uncertainty_channels",
        "locations",
        "scales",
        "dfs",
        "weights",
        "centers",
        "scale",
        "support",
        "support_mode",
        "transform",
        "recipe",
        "latent",
        "components",
        "rationale",
        "law",
        "law_hash",
        "law_ref",
        "canonical_sha256",
        "stored_sha256",
        "raw_bytes",
        "stored_bytes",
        "codec",
        "format",
        "parameters",
        "posterior",
        "diagnostics",
        "fit_hash",
        "n",
        "raw_n",
        "usable_n",
        "effective_n",
        "independent_blocks",
        "n_eff",
        "s_ref",
        "h",
        "bandwidth",
        "bandwidth_factor",
        "gamma",
        "tau",
        "a0",
        "b0",
        "V0",
        "an",
        "bn",
        "mn",
        "Vn",
        "prior",
        "alpha0",
        "concentration",
        "window",
        "seed",
        "block_length",
        "horizon",
        "current_close",
        "input_hash",
        "code_hash",
        "parameter_id",
        "scope_model_hash",
        "value_or_distribution_ref",
        "role",
        "basis",
        "data_manifest_and_rows",
        "estimator_or_prior_version",
        "fit_origin",
        "uncertainty_method_or_absence",
        "alternatives_refs",
        "integration_location",
        "event_id",
        "due_at",
        "materiality",
        "disposition",
        "claim_refs",
        "affected_feature_or_branch_refs",
        "reviewer_ref",
        "assessed_at",
        "method",
        "primary_loss",
        "loss",
        "losses",
        "case_id",
        "train_ids",
        "inner_ids",
        "outer",
        "predictions",
        "selection_receipt",
        "common_inner_row_ids",
        "common_outer_row_ids",
        "eligibility_exclusions",
        "complexity_order",
        "selected_recipe",
        "metric_summaries",
        "protocol_hash",
        "candidate_family_preregistration",
        "information_origin",
        "selector_version",
        "computed_at",
        "checked_at",
        "environment_hash",
        "scientific_computation_key",
        "eligibility",
        "eligible",
        "central_eligible",
        "reasons",
        "prior_sensitive",
        "support_review_required",
        "central_eligible",
        "tail_support_review",
        "reporting_transform_hash",
    }
)


def _structured(value):
    if (
        isinstance(value, dict)
        and value.get("artifact_type") == "MARKETMIND_IMMUTABLE_PAYLOAD"
    ):
        from .artifacts import ArtifactTransport

        ArtifactTransport.validate_reference(value)
        if value["kind"] == "RAW":
            return {
                "artifact_type": value["artifact_type"],
                "kind": "RAW",
                "content_sha256": value["content_sha256"],
                "withheld": True,
                "reason_code": "RAW_SOURCE_REQUIRES_SCIENTIFIC_PROJECTION",
            }
        # Rebuild preview metadata; an untrusted summary cannot smuggle source
        # prose through an otherwise valid reference envelope.
        safe = {
            k: deepcopy(value[k])
            for k in (
                "artifact_type",
                "schema_version",
                "kind",
                "content_sha256",
                "canonical_bytes",
                "payload_ref",
                "complete_representation",
            )
        }
        safe["summary"] = {
            "kind": value["kind"],
            "canonical_bytes": value["canonical_bytes"],
            "complete_representation": False,
        }
        return safe
    if isinstance(value, dict):
        result = {}
        for key, child in value.items():
            if key not in SCIENTIFIC_NESTED or key.lower() in NO_BLIND:
                continue
            if key == "rationale":
                if (
                    not isinstance(child, str)
                    or len(child.encode()) > 4096
                    or re.search(
                        r"\b(?:bullseye|payout|stakes?|coins?|rewards?|partial.only|bonus|selected answer|confidence slider|competition points|final allocation)\b",
                        child,
                        re.I,
                    )
                ):
                    result[key] = {
                        "status": "WITHHELD",
                        "reason_code": "SCIENTIFIC_PROSE_REQUIRES_ADMITTED_EXCERPT",
                    }
                else:
                    result[key] = child
            else:
                result[key] = _structured(child)
        return result
    if isinstance(value, list):
        return [_structured(v) for v in value]
    return deepcopy(value)


def project_view(profile, payload):
    blind = profile.view_policy in {
        "PREDICTIVE_PAYOUT_BLIND",
        "FROZEN_PREDICTIVE_REVIEW",
    }
    if not isinstance(payload, dict):
        raise ValueError("Typed context required")
    if blind:
        projected = {k: _structured(v) for k, v in payload.items() if k in SCIENCE_TOP}
        projected["target"] = {
            k: _structured(v)
            for k, v in payload.get("target", {}).items()
            if k in SCIENTIFIC_FIELDS
        }
        # Free prose is not certifiably payout-blind. Scientific claims are typed
        # values and exact approved locators; H2 keeps full source text separately.
        projected["claims"] = [
            {
                k: _structured(v)
                for k, v in c.items()
                if k
                in {
                    "claim_id",
                    "kind",
                    "value",
                    "unit",
                    "evidence_refs",
                    "published_at",
                    "available_at",
                    "status",
                    "linked_model_inputs",
                }
            }
            for c in payload.get("claims", [])
        ]
        omitted = sorted(set(payload) - set(projected))
    else:
        allowed = {
            "OFFICIAL_CAPTURE": {
                "target",
                "payoff",
                "captures",
                "mechanics",
                "confidence",
                "section_coverage",
                "critical_fields",
                "scope",
                "cutoff",
            },
            "EVIDENCE": {
                "target",
                "cutoff",
                "claims",
                "source_plan",
                "source_refs",
                "observations",
                "external_forecasts",
                "coverage",
                "release_uses",
            },
            "DECISION_AFTER_LAW_FREEZE": {
                "target",
                "law_ref",
                "law_summary",
                "payoff",
                "answer_domain",
                "confidence",
                "calculations",
                "review",
                "alternatives",
                "cutoff",
            },
            "EXACT_RESEARCH_PACKAGE": {
                "target",
                "recipe",
                "manifest",
                "calculations",
                "review",
                "authority",
                "scope",
                "coverage",
                "decision_ledger",
            },
            "SCOPED_IMPLEMENTATION": {
                "manifest",
                "code_receipts",
                "reproduction",
                "calculations",
                "scope",
                "expected_hashes",
                "failures",
            },
            "PORTFOLIO": {
                "question_vector",
                "mechanics",
                "policy",
                "joint_law",
                "calculations",
                "allocation",
                "alternatives",
                "coverage",
            },
            "SCOPED_DELTA_OR_OUTCOME": {
                "target",
                "old_information",
                "new_evidence",
                "coverage",
                "dependencies",
                "entry",
                "original_law",
                "outcome",
                "cutoff",
            },
        }[profile.view_policy]
        projected = {k: deepcopy(v) for k, v in payload.items() if k in allowed}
        omitted = sorted(set(payload) - allowed)
    critical_omissions = []

    def omissions(value, path=()):
        if isinstance(value, dict):
            if value.get("status") == "WITHHELD":
                critical_omissions.append(".".join(path))
            for key, child in value.items():
                omissions(child, path + (key,))
        elif isinstance(value, list):
            for i, child in enumerate(value):
                omissions(child, path + (str(i),))

    omissions(projected)
    raw = json.dumps(projected, allow_nan=False, separators=(",", ":")).encode()
    if len(raw) > 128 * 1024:
        raise ValueError("Host context hard byte cap exceeded; use bounded refs")
    return {
        "policy": profile.view_policy,
        "policy_version": 1,
        "payload": projected,
        "omitted_fields": omitted,
        "critical_omissions": critical_omissions,
        "view_hash": hash_view(projected),
        "delivered_bytes": len(raw),
    }


@dataclass(frozen=True)
class ScopedViewReader:
    """No arbitrary file/open operation; refs resolve only this emitted view."""

    view: dict

    def read(self, reference):
        if reference != self.view["view_hash"]:
            raise PermissionError("Reference outside attached view")
        return deepcopy(self.view["payload"])


def load_reference(
    skills_root, owner, relative, *, expected_hash=None, max_bytes=32768
):
    root = Path(skills_root)
    if owner not in {
        "marketmind-core",
        "round-triage",
        "question-research",
        "source-quality",
        "forecasting-models",
        "codex-handoff",
        "allocation",
        "monitoring",
    }:
        raise PermissionError("Noncanonical skill owner")
    rel = Path(relative)
    if (
        rel.is_absolute()
        or ".." in rel.parts
        or rel.suffix != ".md"
        or rel.parts[0] != "references"
    ):
        raise PermissionError("Reference must be inside owning references directory")
    path = root / owner / rel
    if any(p.is_symlink() for p in (path, *path.parents)) or not path.is_file():
        raise PermissionError("Missing or symlink reference")
    if path.stat().st_size > max_bytes:
        raise ValueError("Reference byte limit exceeded")
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if expected_hash is not None and digest != expected_hash:
        raise ValueError("Reference hash drift")
    return {
        "owner": owner,
        "reference": str(rel),
        "sha256": digest,
        "bytes": len(raw),
        "text": raw.decode(),
    }
