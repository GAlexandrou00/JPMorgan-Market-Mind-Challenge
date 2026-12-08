"""Shared intake/evidence/delta/outcome handlers for the stable A–R registry.

Each receipt records the actual check and an honest outcome. Missing primary
inputs are never converted into a successful no-news check or a model law.
"""

from __future__ import annotations
from collections import Counter
from datetime import datetime
from decimal import Decimal
import hashlib
import json
from pathlib import Path
from zoneinfo import ZoneInfo
from .contracts import (
    HandlerContext,
    HandlerResult,
    digest,
    canonical,
    instant,
    semantic_target,
    semantic_target_hash,
)


def result(
    output, *, complete=True, conditional=False, evidence="JUDGMENTAL", reason=None
):
    if reason:
        output = {"reason_code": reason, **output}
    return HandlerResult(
        "INCOMPLETE" if not complete else "CONDITIONAL" if conditional else "ACCEPTED",
        output,
        evidence,
    )


def _target(c):
    return c.question.get("target", {})


def _target_hash(c):
    try:
        return semantic_target_hash(_target(c))
    except (ValueError, TypeError):
        return digest(_target(c))


def _sources(c):
    return [
        (sid, c.request.get("sources", {}).get(sid, {}))
        for sid in c.question.get("source_ids", [])
    ]


def _field(target, *keys):
    return next((target[k] for k in keys if target.get(k) is not None), None)


def _na(reason, **output):
    return HandlerResult("NOT_APPLICABLE", {"reason_code": reason, **output})


def intake(c):
    q = c.question
    t = _target(c)
    step = c.step_id
    if step == "A01":
        if (
            t.get("round_id") != c.request["round_id"]
            or t.get("question_id") != q["question_id"]
        ):
            return result(
                {
                    "question_id": q["question_id"],
                    "round_id": c.request["round_id"],
                    "scientific_blockers": ["TARGET_IDENTITY_MISMATCH"],
                },
                complete=False,
                reason="TARGET_IDENTITY_MISMATCH",
            )
        return result(
            {
                "round_id": c.request["round_id"],
                "question_id": q["question_id"],
                "definition_hash": _target_hash(c),
                "capture_hash": digest(q.get("capture", q.get("captured_fields", t))),
            }
        )
    if step == "A02":
        wording = q.get("wording") or t.get("exact_wording") or t.get("wording")
        refs = q.get("wording_evidence_refs", q.get("source_ids", []))
        return result(
            {
                "original_wording": wording,
                "original_hash": digest(wording),
                "evidence_refs": refs,
                "normalized_is_auxiliary": True,
            },
            complete=bool(wording),
            reason=None if wording else "ORIGINAL_WORDING_MISSING",
        )
    if step == "A03":
        sections = q.get("sections", {})
        required = ("background", "resolution", "bands", "stake", "confidence")
        statuses = {
            k: sections.get(k, {}).get("status", "INACCESSIBLE")
            if isinstance(sections.get(k), dict)
            else sections.get(k, "INACCESSIBLE")
            for k in required
        }
        return result(
            {
                "panel_statuses": statuses,
                "missing": [
                    k
                    for k, v in statuses.items()
                    if v not in {"CAPTURED", "NOT_PRESENT"}
                ],
            },
            conditional=any(
                v not in {"CAPTURED", "NOT_PRESENT"} for v in statuses.values()
            ),
        )
    if step == "A04":
        resolver = _field(t, "resolver_selector", "resolver")
        return result(
            {
                "resolver": resolver,
                "target_hash": _target_hash(c),
                "match": "EXACT" if resolver else "UNKNOWN",
            },
            complete=bool(resolver),
            reason=None if resolver else "RESOLVER_MISSING",
        )
    if step == "A05":
        rule = t.get("revision_policy", "UNKNOWN")
        return result(
            {
                "revision_policy": rule,
                "target_hash": _target_hash(c),
                "evidence_refs": q.get("source_ids", []),
            },
            conditional=rule == "UNKNOWN",
        )
    if step == "A06":
        from .intake import verify_capture

        checked = verify_capture(q, c.request.get("sources", {}))
        checked.update(
            target_hash=_target_hash(c), payoff_hash=digest(q.get("payoff", {}))
        )
        return result(
            checked,
            complete=not checked["critical_conflicts"],
            conditional=checked["extraction_status"] != "VERIFIED",
            reason="CRITICAL_EXTRACTION_CONFLICT"
            if checked["critical_conflicts"]
            else None,
        )
    raise ValueError(step)


def mechanics(c):
    from marketmind.forecasting.contracts import (
        RoundMechanics,
        canonical as contract_value,
        payoff_contract_from_question,
        round_mechanics_from_mapping,
    )

    step = c.step_id
    if step in {"B04", "B05", "B06"}:
        m = c.request.get("mechanics", {})
        if step == "B04":
            domains = []
            errors = []
            for q in c.request["questions"]:
                lo = q.get("minimum_stake", m.get("stake_minimum"))
                hi = q.get("maximum_stake", m.get("stake_maximum"))
                quantum = q.get("stake_quantum", m.get("stake_quantum"))
                commitment = q.get("commitment", q.get("fixed_stake"))
                optional = q.get("optional")
                try:
                    if optional is not None and type(optional) is not bool:
                        raise ValueError("Optional participation must be boolean")
                    typed = RoundMechanics(
                        m.get("bankroll"),
                        m.get("cash_retained"),
                        m.get("full_deployment"),
                        lo,
                        hi,
                        quantum,
                        commitments={}
                        if commitment is None
                        else {q["question_id"]: commitment},
                    )
                    if any(v is None for v in (lo, hi, quantum)):
                        raise ValueError("Legal stake bounds/quantum unavailable")
                    if (
                        commitment is not None
                        and not typed.stake_minimum
                        <= typed.commitments[q["question_id"]]
                        <= typed.stake_maximum
                    ):
                        raise ValueError("Commitment outside stake bounds")
                    domains.append(
                        {
                            "question_id": q["question_id"],
                            "minimum": str(typed.stake_minimum),
                            "maximum": str(typed.stake_maximum),
                            "quantum": str(typed.stake_quantum),
                            "optional": optional,
                            "commitment": commitment,
                        }
                    )
                except (ValueError, TypeError) as exc:
                    errors.append({"question_id": q["question_id"], "error": str(exc)})
            return result(
                {
                    "stake_domains": domains,
                    "errors": errors,
                    "quantum_status": "PLANNING_CONVENTION",
                },
                complete=not errors,
                conditional=any(d["optional"] is None for d in domains),
            )
        if step == "B05":
            missing = [
                k
                for k in ("bankroll", "cash_retained", "full_deployment")
                if k not in m
            ]
            try:
                typed = round_mechanics_from_mapping(
                    m,
                    official_lock=c.request.get("official_lock"),
                    questions=c.request["questions"],
                )
            except (ValueError, TypeError) as exc:
                return result(
                    {"unknowns": missing, "error": str(exc)},
                    complete=False,
                    reason="INVALID_ROUND_MECHANICS",
                )
            return result(
                {
                    "round_mechanics": m,
                    "typed_round_mechanics": contract_value(typed),
                    "mechanics_hash": digest(m),
                    "unknowns": missing,
                    "configured_question_ids": c.request["question_ids"],
                },
                complete=not missing,
                conditional=typed.status != "VERIFIED",
                reason="GLOBAL_MECHANICS_UNKNOWN" if missing else None,
            )
        return result(
            {
                "objective": "EXPECTED_COIN_PROFIT",
                "policy_id": "P0_SHADOW_V1",
                "policy": c.request.get("policy", {}),
                "mechanics_hash": digest(m),
                "adoption_status": "PROPOSED_SHADOW_NOT_LIVE_POLICY",
            },
            complete=bool(m),
        )
    p = c.question.get("payoff", {})
    if step == "B01":
        b = p.get("bullseye_tolerance")
        part = p.get("partial_tolerance")
        try:
            typed = payoff_contract_from_question(c.question)
        except (ValueError, TypeError, KeyError) as exc:
            return result(
                {"error": str(exc), "payoff_hash": digest(p)},
                complete=False,
                reason="INVALID_PAYOFF_CONTRACT",
            )
        return result(
            {
                "payoff_hash": digest(p),
                "bullseye": b,
                "partial": part,
                "tier_order": ["BULLSEYE", "PARTIAL_ONLY", "MISS", "VOID"],
                "typed_payoff_contract": contract_value(typed),
            },
            conditional=typed.status != "VERIFIED",
        )
    if step == "B02":
        semantics = p.get("payout_semantics", "UNKNOWN")
        return result(
            {
                "payoff_hash": digest(p),
                "semantics": semantics,
                "evidence": p.get("semantics_confirmation_source"),
                "round_accounting": c.request.get("mechanics", {}).get("cash_retained"),
            },
            conditional=semantics not in {"gross", "profit"},
        )
    if step == "B03":
        scaling = p.get("scaling_rule")
        confirmed = p.get("scaling_confirmed") is True
        return result(
            {
                "reference_stake": p.get("reference_stake"),
                "scaling_rule": scaling,
                "confirmed": confirmed,
                "evidence": p.get("scaling_confirmation_source"),
                "bonus": "UNKNOWN",
            },
            conditional=not confirmed,
        )
    raise ValueError(step)


def semantics(c):
    t = _target(c)
    step = c.step_id
    if step == "C01":
        expression = _field(t, "expression_AST", "expression")
        return result(
            {
                "target_hash": _target_hash(c),
                "expression": expression,
                "target_type": t.get("target_type") or (expression or {}).get("op")
                if isinstance(expression, dict)
                else expression,
            },
            complete=expression is not None,
        )
    if step == "C02":
        unit = _field(t, "physical_unit", "unit")
        return result(
            {
                "physical_unit": unit,
                "scale": t.get("scale", "1"),
                "sign": t.get("sign", "AS_DEFINED"),
                "denominator": t.get("denominator_definition"),
            },
            complete=unit is not None,
        )
    if step == "C03":
        return result(
            {
                "physical_support": t.get("physical_support"),
                "reporting_rule": t.get("reporting_rule"),
                "answer_domain_is_separate": True,
                "target_hash": _target_hash(c),
            },
            complete=t.get("reporting_rule") is not None,
        )
    if step == "C04":
        expression = _field(t, "expression_AST", "expression")
        from marketmind.forecasting.contracts import validate_expression

        try:
            validate_expression(expression)
        except (ValueError, TypeError) as exc:
            return result(
                {"expression": expression, "error": str(exc)},
                complete=False,
                reason="UNREGISTERED_OR_DIMENSIONALLY_INVALID_TARGET_TRANSFORM",
            )
        return result(
            {
                "expression": expression,
                "transform_registry": "TARGET_TRANSFORMS_V1",
                "target_hash": _target_hash(c),
            }
        )
    if step == "C05":
        calendar = t.get("calendar", {})
        zone = calendar.get("timezone", t.get("timezone", "UTC"))
        ZoneInfo(zone)
        cutoff = _field(t, "information_cutoff", "cutoff") or c.request["cutoff"]
        instant(cutoff)
        extraction = c.parent("A06")
        blockers = (
            ["CRITICAL_EXTRACTION_CONFLICT"]
            if extraction.get("critical_conflicts")
            or extraction.get("scientific_blockers")
            else []
        )
        return result(
            {
                "scientific_blockers": blockers,
                "target_hash": _target_hash(c),
                "calendar": calendar,
                "timezone": zone,
                "cutoff": cutoff,
                "official_lock": c.request.get("official_lock", {"status": "UNKNOWN"}),
                "session_count": calendar.get("session_count"),
            },
            conditional=not calendar,
        )
    if step == "C06":
        required = {
            "expression": _field(t, "expression_AST", "expression"),
            "unit": _field(t, "physical_unit", "unit"),
            "resolver": _field(t, "resolver_selector", "resolver"),
            "reporting": t.get("reporting_rule"),
            "cutoff": _field(t, "information_cutoff", "cutoff") or c.request["cutoff"],
        }
        blockers = [k for k, v in required.items() if v is None]
        if (
            t.get("round_id") != c.request["round_id"]
            or t.get("question_id") != c.question["question_id"]
        ):
            blockers.append("TARGET_IDENTITY_MISMATCH")
        for parent in c.parents.values():
            blockers.extend(parent.get("output", {}).get("scientific_blockers", []))
        try:
            typed = semantic_target(t)
            if typed.reporting_rule.status != "VERIFIED":
                blockers.append("REPORTING_RULE_UNVERIFIED")
            if (
                typed.expression_AST.get("op") in {"ratio", "share"}
                and not typed.denominator_definition
            ):
                blockers.append("DENOMINATOR_UNDEFINED")
        except (ValueError, TypeError) as exc:
            blockers.append("INVALID_TARGET_CONTRACT:" + str(exc))
        for r in c.parents.values():
            if r["step_id"] == "A06" and r["output"].get("critical_conflicts"):
                blockers.append("EXTRACTION_CONFLICT")
        return result(
            {
                "target_hash": _target_hash(c),
                "scientific_target_hash": _target_hash(c),
                "scientific_definition_status": "VERIFIED"
                if not blockers
                else "UNKNOWN",
                "reporting_status": "VERIFIED"
                if required["reporting"] is not None
                else "UNKNOWN",
                "calendar_status": "VERIFIED" if t.get("calendar") else "CONDITIONAL",
                "availability_status": "KNOWN" if required["cutoff"] else "UNKNOWN",
                "scientific_blockers": blockers,
                "scientific_readiness": not blockers,
                "decision_readiness": bool(c.question.get("payoff")),
                "payoff_hash": digest(c.question.get("payoff", {})),
            },
            complete=not blockers,
        )
    raise ValueError(step)


def research_plan(c):
    q = c.question
    step = c.step_id
    if step == "D01":
        return result(
            {
                "target_hash": _target_hash(c),
                "family": q.get("model", {}).get("family"),
                "reference_class": q.get(
                    "reference_class",
                    {"definition": "same target, source, horizon and reporting regime"},
                ),
                "predeclared": True,
            }
        )
    if step == "D02":
        return result(
            {
                "required_source_ids": q.get("source_ids", []),
                "target_hash": _target_hash(c),
                "resolver": _field(_target(c), "resolver_selector", "resolver"),
                "mandatory_source_policy": "RESOLVER_FIRST",
            },
            complete=bool(q.get("source_ids")),
            reason=None if q.get("source_ids") else "NO_PRIMARY_SOURCE_PLAN",
        )
    if step == "D03":
        return result(
            {
                "external_signals": q.get("external_forecasts", []),
                "skill_claim": "UNKNOWN_UNLESS_ELIGIBLE_MATCHED_HISTORY",
                "risk_neutral_is_physical": False,
            }
        )
    if step == "D04":
        return result(
            {
                "critical_events": q.get("critical_events", []),
                "drivers": q.get("drivers", []),
                "channels_required": True,
                "target_hash": _target_hash(c),
            }
        )
    if step == "D05":
        return result(
            {
                "mandatory_first": q.get("source_ids", []),
                "discretionary": q.get("discretionary_sources", []),
                "payoff_priority_excluded": True,
            }
        )
    if step == "D06":
        return result(
            {
                "budget_policy": "standard_round_v1",
                "cycle_ledger_authority": "COORDINATOR",
                "deadline_at": c.request["deadline_at"],
                "no_reset_on_restart": True,
            }
        )
    raise ValueError(step)


def acquisition(c):
    step = c.step_id
    if step in {"E02", "E04", "E06"}:
        source = c.request.get("sources", {}).get(c.scope, {})
        raw = source.get("raw")
        status = source.get("status", "MISSING")
        if step == "E02":
            raw_bytes = (
                raw.encode()
                if isinstance(raw, str)
                else canonical(raw)
                if raw is not None
                else b""
            )
            complete = (
                status in {"SUCCESS", "UNCHANGED"}
                and raw is not None
                and len(raw_bytes) <= 256 * 1024
            )
            if (
                status == "UNCHANGED"
                and source.get("snapshot_hash") != hashlib.sha256(raw_bytes).hexdigest()
            ):
                complete = False
            return result(
                {
                    "source_id": c.scope,
                    "acquisition_status": status,
                    "snapshot_hash": hashlib.sha256(raw_bytes).hexdigest()
                    if raw is not None
                    else None,
                    "raw": raw,
                    "raw_bytes": len(raw_bytes),
                    "checked_at": source.get("checked_at", c.accepted_at),
                    "acquisition_kind": c.request["adapter"],
                    "error": source.get("error"),
                },
                complete=complete,
                reason=None if complete else "SOURCE_ACQUISITION_INCOMPLETE",
            )
        if step == "E04":
            prior = c.parent("E02")
            return result(
                {
                    "source_id": c.scope,
                    "raw": prior.get("raw"),
                    "snapshot_hash": prior.get("snapshot_hash"),
                    "published_at": source.get("published_at"),
                    "available_at": source.get("available_at"),
                    "accessed_at": source.get("checked_at", c.accepted_at),
                    "vintage_evidence": source.get("vintage_evidence", "UNKNOWN"),
                    "availability_status": "KNOWN"
                    if source.get("available_at")
                    else "UNKNOWN",
                },
                complete=prior.get("raw") is not None,
            )
        return result(
            {
                "source_id": c.scope,
                "snapshot_hash": c.parent("E04").get("snapshot_hash"),
                "referencing_questions": [
                    q["question_id"]
                    for q in c.request["questions"]
                    if c.scope in q.get("source_ids", [])
                ],
                "independent_signal_count": 1,
                "collection_count": 1,
            }
        )
    q = c.question
    if step == "E01":
        return result(
            {
                "source_adapters": {
                    sid: s.get("adapter", "LOCAL_JSON") for sid, s in _sources(c)
                },
                "allowed": ["LOCAL_JSON", "JSON", "CSV", "TEXT", "RSS"],
                "unsupported": [
                    sid
                    for sid, s in _sources(c)
                    if s.get("adapter", "LOCAL_JSON")
                    not in {"LOCAL_JSON", "JSON", "CSV", "TEXT", "RSS"}
                ],
            }
        )
    if step == "E03":
        extracts = []
        errors = []
        for sid, s in _sources(c):
            raw = c.parent("E04", sid).get("raw")
            if isinstance(raw, str):
                try:
                    raw = json.loads(raw, parse_float=str)
                except json.JSONDecodeError:
                    pass
            selector = q.get("source_selectors", {}).get(sid, []) or [
                "questions",
                q["question_id"],
            ]
            value = raw
            try:
                for part in selector:
                    value = value[part]
            except (KeyError, TypeError, IndexError):
                errors.append(sid)
                continue
            parser = q.get("source_parser")
            parse_receipt = None
            if parser:
                from marketmind.forecasting.document_targets import (
                    count_document_term,
                    count_physical_pdf_pages,
                )

                if (
                    set(parser) - {"kind", "rule", "source_id"}
                    or parser.get("source_id", sid) != sid
                ):
                    raise ValueError("Unscoped/unknown source parser contract")
                if parser["kind"] == "TEXT_COUNT":
                    sections = value if isinstance(value, dict) else {"body": value}
                    parse_receipt = count_document_term(
                        sections,
                        parser["rule"],
                        source_sha256=c.parent("E04", sid)["snapshot_hash"],
                    )
                elif parser["kind"] == "PDF_PAGE_COUNT":
                    if (
                        not isinstance(value, dict)
                        or set(value) != {"encoding", "body"}
                        or value["encoding"] != "hex"
                    ):
                        raise ValueError("Original bounded PDF body required")
                    body = bytes.fromhex(value["body"])
                    parse_receipt = count_physical_pdf_pages(
                        body, source_sha256=hashlib.sha256(body).hexdigest()
                    )
                else:
                    raise ValueError("Unregistered exact target parser")
                value = {
                    "target_hash": _target_hash(c),
                    "value": str(parse_receipt["count"]),
                    "parser_receipt": parse_receipt,
                }
            extracts.append(
                {
                    "source_id": sid,
                    "snapshot_hash": c.parent("E04", sid)["snapshot_hash"],
                    "selector": selector,
                    "value": value,
                    "selector_version": 1,
                    "parser_receipt": parse_receipt,
                }
            )
        return result(
            {
                "parsed_observations": extracts,
                "errors": errors,
                "target_hash": _target_hash(c),
            },
            complete=not errors and bool(extracts),
            reason="SELECTOR_OR_SOURCE_MISSING" if errors or not extracts else None,
        )
    if step == "E05":
        parsed = c.parent("E03")
        checks = []
        for sid, _ in _sources(c):
            source = c.parent("E02", sid)
            checks.append(
                {
                    "source_id": sid,
                    "status": source["acquisition_status"],
                    "snapshot_hash": source.get("snapshot_hash"),
                    "checked_at": source["checked_at"],
                    "parse_ok": sid not in parsed["errors"],
                }
            )
        from marketmind.forecasting.contracts import (
            SourceCheck,
            SourceCoverage,
            canonical as contract_value,
        )

        started = min([x["checked_at"] for x in checks], default=c.accepted_at)
        try:
            typed = SourceCoverage(
                digest(q.get("source_ids", [])),
                tuple(q.get("source_ids", [])),
                tuple(
                    SourceCheck(
                        x["source_id"],
                        x["status"]
                        if x["status"] in {"SUCCESS", "UNCHANGED"}
                        else "FAILURE",
                        x["checked_at"],
                        x["snapshot_hash"],
                    )
                    for x in checks
                ),
                started,
                c.accepted_at,
                c.request["cutoff"],
                {"all_required_parsers": all(x["parse_ok"] for x in checks)},
            )
        except (ValueError, TypeError) as exc:
            return result(
                {
                    "source_checks": checks,
                    "error": str(exc),
                    "completeness": "INCOMPLETE",
                },
                complete=False,
                reason="INVALID_SOURCE_COVERAGE",
            )
        return result(
            {
                "source_checks": checks,
                "coverage_contract": contract_value(typed),
                "completeness": "COMPLETE" if typed.complete else "INCOMPLETE",
                "scan_started_at": started,
                "scan_completed_at": c.accepted_at,
            },
            complete=typed.complete,
        )
    raise ValueError(step)


def quality(c):
    q = c.question
    step = c.step_id
    if step == "F01":
        parsed = c.parent("E03")
        matches = []
        for row in parsed["parsed_observations"]:
            value = row["value"]
            embedded = value.get("target_hash") if isinstance(value, dict) else None
            matches.append(
                {
                    "source_id": row["source_id"],
                    "match": "EXACT"
                    if embedded == _target_hash(c)
                    else "MISMATCH"
                    if embedded
                    else "PROXY",
                    "target_hash": embedded,
                }
            )
        return result(
            {"target_matches": matches, "target_hash": _target_hash(c)},
            complete=not any(x["match"] == "MISMATCH" for x in matches),
            conditional=any(x["match"] == "PROXY" for x in matches),
        )
    if step == "F02":
        clocks = []
        for sid, s in _sources(c):
            clocks.append(
                {
                    "source_id": sid,
                    "published_at": s.get("published_at"),
                    "available_at": s.get("available_at"),
                    "accessed_at": s.get("checked_at"),
                    "target_period": s.get("target_period"),
                    "freshness": "UNKNOWN"
                    if not s.get("available_at")
                    else "AVAILABLE_BY_CUTOFF"
                    if instant(s["available_at"]) <= instant(c.request["cutoff"])
                    else "LATE",
                }
            )
        return result(
            {"source_clocks": clocks},
            complete=not any(x["freshness"] == "LATE" for x in clocks),
            conditional=any(x["freshness"] == "UNKNOWN" for x in clocks),
        )
    if step == "F03":
        groups = {}
        for sid, s in _sources(c):
            groups.setdefault(s.get("signal_id", sid), []).append(sid)
        return result(
            {
                "underlying_signal_groups": groups,
                "unique_signal_count": len(groups),
                "extraction_checks_do_not_add_signals": True,
            }
        )
    if step == "F04":
        conflicts = q.get("contradictions", [])
        return result(
            {
                "contradictions": conflicts,
                "critical_conflicts": [
                    x for x in conflicts if x.get("severity") == "CRITICAL"
                ],
            },
            complete=not any(x.get("severity") == "CRITICAL" for x in conflicts),
        )
    if step == "F05":
        rows = q.get("external_forecasts", [])
        known = [
            r
            for r in rows
            if r.get("available_at")
            and r.get("vintage_evidence") == "VERIFIED_ORIGINAL"
        ]
        return result(
            {
                "forecast_count": len(rows),
                "eligible_original_count": len(known),
                "vintage_counts": dict(
                    Counter(r.get("vintage_evidence", "UNKNOWN") for r in rows)
                ),
                "skill_status": "NO_ELIGIBLE_SKILL_FIT"
                if not known
                else "REQUIRES_CHRONOLOGICAL_EVALUATION",
            },
            evidence="CURRENT_VINTAGE_PROXY" if rows else "SPARSE_PROVISIONAL",
        )
    if step == "F06":
        from marketmind.forecasting.proposal import validate_release_uses

        releases = q.get("release_uses", [])
        claims = q.get("claims", [])
        if isinstance(claims, dict):
            claims = [dict(v, claim_id=k) for k, v in claims.items()]
        cutoff = instant(c.request["cutoff"])
        model_rows = q.get("model", {}).get("row_ids")
        input_refs = {
            r["row_id"]: r["claim_refs"]
            for r in q.get("dataset", {}).get("rows", q.get("rows", []))
            if r.get("row_id")
            and r.get("claim_refs")
            and r.get("available_at")
            and instant(r["available_at"]) <= cutoff
            and (
                not r.get("target_available_at")
                or instant(r["target_available_at"]) <= cutoff
            )
            and (model_rows is None or r["row_id"] in model_rows)
        }
        inputs = q.get("model", {}).get("inputs", {})
        # Feature/branch names count only when the corresponding numerical input
        # or complete scenario branch is actually present in this version.
        if (
            inputs.get("center_features") is not None
            and inputs.get("current_features") is not None
        ):
            for feature in q.get("model", {}).get("features", []):
                input_refs[feature] = (
                    q.get("model", {}).get("input_claim_refs", {}).get(feature, [])
                )

        def branch_refs(node):
            if not isinstance(node, dict):
                return
            if node.get("node_id") and (node.get("children") or node.get("law")):
                input_refs[node["node_id"]] = node.get("claim_refs", [])
            for child in node.get("children", []):
                branch_refs(child)

        branch_refs(q.get("scenario_tree"))
        try:
            release_result = validate_release_uses(
                releases,
                claims,
                c.request["cutoff"],
                input_refs,
                _target_hash(c),
                assessed_by=c.accepted_at,
            )
            if release_result is None:
                release_result = {"status": "COMPLETE"}
            complete = release_result.get("status") not in {
                "INCOMPLETE",
                "FAILED",
            } and release_result.get("complete", True)
        except (ValueError, KeyError) as exc:
            release_result = {"error": str(exc)}
            complete = False
        due = [
            e
            for e in q.get("critical_events", [])
            if e.get("materiality", "CRITICAL") == "CRITICAL"
            and instant(e["due_at"]) <= instant(c.request["cutoff"])
        ]
        seen = {
            x.get("event_id")
            for x in releases
            if x.get("disposition")
            in {"USED_INPUT", "USED_SCENARIO", "ASSESSED_NO_CHANGE"}
        }
        missing = [e["event_id"] for e in due if e["event_id"] not in seen]
        return result(
            {
                "claims": claims,
                "release_use_assessment": release_result,
                "unassessed_critical_events": missing,
                "source_claim_edges_required": True,
            },
            complete=complete and not missing,
        )
    raise ValueError(step)


def vintage(c):
    q = c.question
    step = c.step_id
    dataset = q.get("dataset", {})
    rows = dataset.get("rows", q.get("rows", []))
    if step == "G01":
        return result(
            {
                "origins": dataset.get("origins", []),
                "information_cutoff": c.request["cutoff"],
                "horizon": _target(c).get("calendar", {}).get("session_count"),
                "availability_is_independent_of_target_time": True,
            }
        )
    if step == "G02":
        selected = []
        excluded = []
        for i, r in enumerate(rows):
            rid = r.get("row_id", str(i))
            available = r.get("available_at")
            if available and instant(available) > instant(c.request["cutoff"]):
                excluded.append({"row_id": rid, "reason": "POST_CUTOFF"})
            else:
                selected.append(r)
        return result(
            {
                "eligible_rows": selected,
                "excluded": excluded,
                "unknown_availability_count": sum(
                    not r.get("available_at") for r in selected
                ),
                "vintage_counts": dict(
                    Counter(r.get("vintage_evidence", "UNKNOWN") for r in selected)
                ),
            },
            conditional=any(not r.get("available_at") for r in selected),
            evidence="CURRENT_VINTAGE_PROXY"
            if any(r.get("vintage_evidence") != "VERIFIED_ORIGINAL" for r in selected)
            else "REALTIME_EVALUATED",
        )
    if step == "G03":
        rows = c.parent("G02")["eligible_rows"]
        bad = []
        for r in rows:
            for f in r.get("features", []):
                if not f.get("available_at") or instant(f["available_at"]) > instant(
                    r.get("origin", c.request["cutoff"])
                ):
                    bad.append(r.get("row_id"))
        return result(
            {
                "rows": rows,
                "unavailable_feature_rows": bad,
                "join": "AS_OF_EACH_ORIGIN",
            },
            complete=not bad,
        )
    if step == "G04":
        rows = c.parent("G03")["rows"]
        ids = [r.get("row_id") for r in rows]
        duplicates = [k for k, v in Counter(ids).items() if k is not None and v > 1]
        return result(
            {
                "rows": rows,
                "duplicate_row_ids": duplicates,
                "outliers_removed": [],
                "transform_fit_scope": "TRAINING_ONLY",
            },
            complete=not duplicates,
        )
    if step == "G05":
        from marketmind.forecasting.datasets import transform_target_rows

        try:
            transformed, receipt = transform_target_rows(
                c.parent("G04")["rows"], _target(c), adapter=dataset.get("adapter")
            )
        except (ValueError, KeyError, TypeError) as exc:
            return result(
                {"error": str(exc), "rows": [], "target_hash": _target_hash(c)},
                complete=False,
                reason="TARGET_DATA_TRANSFORM_FAILED",
            )
        return result(
            {
                "rows": list(transformed),
                "target_hash": _target_hash(c),
                "expression": _field(_target(c), "expression_AST", "expression"),
                "transform_receipt": receipt,
            },
            conditional=bool(receipt["precomputed_rows"]),
        )
    if step == "G06":
        rows = c.parent("G05")["rows"]
        counts = Counter(r.get("vintage_evidence", "UNKNOWN") for r in rows)
        originals = bool(rows) and all(
            r.get("available_at") and r.get("vintage_evidence") == "VERIFIED_ORIGINAL"
            for r in rows
        )
        evidence = (
            "SPARSE_PROVISIONAL"
            if originals
            else "CURRENT_VINTAGE_PROXY"
            if rows
            else "SPARSE_PROVISIONAL"
        )
        return result(
            {
                "dataset_hash": digest(rows),
                "target_hash": _target_hash(c),
                "rows": rows,
                "row_ids": [r.get("row_id") for r in rows],
                "vintage_counts": dict(counts),
                "raw_n": len(rows),
                "timing_eligibility": "ORIGINAL_VINTAGE_ELIGIBLE_UNEVALUATED"
                if originals
                else "PROXY_OR_UNKNOWN_TIMING",
                "predictive_evaluation_executed": False,
                "evidence_class": evidence,
                "model_input_source_refs": q.get("source_ids", []),
                "cutoff": c.request["cutoff"],
                "manifest_hash": digest({"rows": rows, "target": _target_hash(c)}),
            },
            evidence=evidence,
        )
    raise ValueError(step)


def deltas(c):
    step = c.step_id
    if step == "O05":
        return result(
            {
                "ledger_policy": "ONE_AUTHORIZATION_BOUND_CYCLE",
                "intake_and_repairs_included": True,
                "final_reserve": "0.20",
                "tokens": "UNKNOWN_UNLESS_HOST_SUPPLIED",
            }
        )
    q = c.question
    if step == "O01":
        return result(
            {
                "watchlist": [
                    {"source_id": sid, "read_only": True}
                    for sid in q.get("source_ids", [])
                ],
                "critical_events": q.get("critical_events", []),
                "schedule_status": "DRAFT_NOT_ACTIVATED",
            }
        )
    if step == "O02":
        failures = [
            sid
            for sid, s in _sources(c)
            if s.get("status") not in {"SUCCESS", "UNCHANGED"}
        ]
        return result(
            {
                "source_hashes": {sid: digest(s.get("raw")) for sid, s in _sources(c)},
                "failed_sources": failures,
                "coverage_status": "INCOMPLETE"
                if failures
                else "FROZEN_COVERAGE_CHECKED",
                "no_news_claim": False,
            },
            complete=not failures,
        )
    if step == "O03":
        d = c.parent("O02")
        return result(
            {
                "mandatory_checks_first": True,
                "failed_sources": d["failed_sources"],
                "critical_events": q.get("critical_events", []),
                "discretionary_priority_basis": "STAKE_SCALED_EV_REVERSALS_AND_EVIDENCE_GAPS",
                "materiality": "REQUIRES_CURRENT_ACCEPTED_DELTA",
            },
            complete=not d["failed_sources"],
        )
    if step == "O04":
        return result(
            {
                "invalidation_authority": "COORDINATOR_ACTUAL_DEPENDENCIES",
                "source_hashes": {sid: digest(s.get("raw")) for sid, s in _sources(c)},
                "automatic_official_changes": False,
            }
        )
    if step == "O06":
        corpus = c.request.get("evaluation_corpus")
        return (
            result(
                {
                    "comparison": corpus,
                    "claim": "FROZEN_MECHANICS_ONLY",
                    "prospective_needed": True,
                },
                conditional=True,
            )
            if corpus
            else _na(
                "NO_COST_MATCHED_PROSPECTIVE_CORPUS",
                shadow_plan={
                    "same_cutoff": True,
                    "equal_request_byte_elapsed_budgets": True,
                    "variants": ["DETERMINISTIC", "SELF_REVIEW", "INDEPENDENT_REVIEW"],
                    "future_skill_claim": False,
                },
            )
        )
    raise ValueError(step)


def technical(c):
    if c.step_id == "P03":
        from .compute import CALCULATORS

        return result(
            {
                "registry": {
                    k: {
                        "module": v.module,
                        "version": v.version,
                        "wall_seconds": v.wall_seconds,
                    }
                    for k, v in CALCULATORS.items()
                },
                "attached_compute": "REGISTERED_CODE_OWNED_HANDLER_AND_SCOPED_SUBPROCESS_PORT",
                "arbitrary_commands": False,
                "paid_inference": False,
                "capability_enum_is_not_execution": True,
            }
        )
    if c.step_id == "P05":
        # A distinct occurrence rereads every admitted frozen source after N06.
        # A replay check is not represented as a current live acquisition.
        portfolio = c.parents.get("ROUND:N06")
        scan_started = c.accepted_at
        checks = []
        for sid, s in _sources(c):
            raw = s.get("raw")
            rawbytes = (
                raw.encode()
                if isinstance(raw, str)
                else canonical(raw)
                if raw is not None
                else b""
            )
            checks.append(
                {
                    "source_id": sid,
                    "status": s.get("status", "MISSING"),
                    "snapshot_hash": hashlib.sha256(rawbytes).hexdigest()
                    if raw is not None
                    else None,
                    "actual_check": "HASH_AND_FROZEN_STATUS_REPLAY",
                    "checked_at": scan_started,
                }
            )
        complete = bool(
            portfolio
            and portfolio["outcome"] in {"ACCEPTED", "CONDITIONAL"}
            and portfolio["output"].get("allocation_hash")
        ) and all(
            s["status"] in {"SUCCESS", "UNCHANGED"} and s["snapshot_hash"]
            for s in checks
        )
        live_verified = False
        if c.request["adapter"] == "HOST_ASSISTED":
            from .final_coverage import validate_final_coverage

            evidence = (c.host_output or {}).get("coverage_ref")
            try:
                if not evidence or not portfolio:
                    raise ValueError("Actual final coverage receipt unavailable")
                occurrence = validate_final_coverage(evidence, c, portfolio)
                checks = occurrence["source_checks"]
                scan_started = occurrence["scan_started_at"]
                live_verified = True
            except (ValueError, KeyError, FileNotFoundError):
                complete = False
        from dataclasses import replace

        if quality(replace(c, step_id="F06")).outcome in {"INCOMPLETE", "FAILED"}:
            complete = False
        return result(
            {
                "scan_started_at": scan_started,
                "scan_completed_at": c.accepted_at,
                "allocation_receipt_ref": portfolio["receipt_id"]
                if portfolio
                else None,
                "allocation_created_at": portfolio["accepted_at"]
                if portfolio
                else None,
                "cutoff": c.request["cutoff"],
                "source_checks": checks,
                "coverage_status": "COMPLETE" if complete else "INCOMPLETE",
                "complete": complete,
                "allocation_hash": portfolio["output"].get("allocation_hash")
                if portfolio
                else None,
                "execution_kind": c.request["adapter"],
                "live_freshness_verified": live_verified,
            },
            complete=complete,
            conditional=c.request["adapter"] != "REPLAY",
        )
    raise ValueError(c.step_id)


def outcomes(c):
    from marketmind.models import PayoutDefinition
    from marketmind.site_observations import (
        validate_outcome_observation,
        validate_entry_observation,
        reconcile_observed_payout,
        pair_original_outcome,
    )

    q = c.question
    step = c.step_id
    obs = q.get("outcome")
    entry = q.get("actual_entry")
    if step == "Q02":
        if not entry:
            return result(
                {"actual_entry": None, "entry_status": "UNKNOWN"}, conditional=True
            )
        capture = validate_entry_observation(entry)
        return result(
            {"actual_entry": capture, "entry_status": capture["entry_status"]},
            conditional=capture["entry_status"] != "VERIFIED_ENTERED",
        )
    if not obs:
        return _na("NO_RESOLVED_OUTCOME_OBSERVATION", question_id=q["question_id"])
    observation = validate_outcome_observation(obs)
    if observation["question_id"] != q["question_id"]:
        raise ValueError("Outcome outside configured question")
    if step == "Q01":
        return result(
            {"observation": observation, "pending_is_miss": False},
            conditional=observation["status"] != "RESOLVED",
        )
    if step == "Q03":
        if not entry:
            return result(
                {
                    "reconciliation": "UNKNOWN",
                    "reason": "No verified actual-entry capture",
                },
                conditional=True,
            )
        reconciliation = reconcile_observed_payout(
            observation, entry, PayoutDefinition.from_mapping(q["payoff"])
        )
        return result(reconciliation, conditional=reconciliation["status"] != "MATCH")
    if step == "Q04":
        if not entry:
            return result(
                {
                    "evaluation_eligible": False,
                    "reason": "Actual entry unavailable",
                    "latest_law_substitution": False,
                },
                conditional=True,
            )
        pair = pair_original_outcome(
            observation, entry, original_snapshot=entry.get("submission_snapshot")
        )
        return result(pair, conditional=not pair["evaluation_eligible"])
    if step == "Q05":
        pair = c.parent("Q04")
        reconciliation = (
            c.parent("Q03")
            if "Q03" in {r["step_id"] for r in c.parents.values()}
            else {}
        )
        diagnostics = {
            "eligible_pair": pair.get("evaluation_eligible", False),
            "sample_count": pair.get("sample_count", 0),
            "proper_loss": pair.get("proper_loss"),
            "single_miss_proves_model_failure": False,
            "universal_calibration_fit": False,
            "defect_categories": [
                "TARGET",
                "SOURCE",
                "VINTAGE",
                "PARAMETER",
                "REGIME",
                "NUMERICAL",
                "ALLOCATION_POLICY",
                "GENUINE_SURPRISE",
            ],
            "verified_process_findings": q.get("outcome_findings", []),
            "payout_contradiction": reconciliation.get("status") == "CONTRADICTION",
        }
        diagnostics["diagnosis"] = (
            "REQUIRES_SOURCE_AND_PROCESS_REVIEW"
            if pair.get("evaluation_eligible")
            else "INSUFFICIENT_PAIRED_EVIDENCE"
        )
        return result(diagnostics, conditional=True)
    if step == "Q06":
        return result(
            {
                "policy_change": "PROPOSED_SHADOW_ONLY",
                "baseline_preserved": True,
                "diagnosis": c.parent("Q05"),
                "prospective_evaluation_required": True,
                "automatic_adoption": False,
                "shadow_protocol": {
                    "freeze_before_outcomes": True,
                    "same_target_vintage_and_horizon": True,
                    "preserve_failed_cases": True,
                    "proper_primary_loss": True,
                    "cost_matched": True,
                },
            },
            conditional=True,
        )
    raise ValueError(step)


def release(c):
    step = c.step_id
    tests = c.request.get("test_evidence", {})
    if step == "R01":
        corpus = tests.get("semantic")
        return result(
            {"semantic_corpus": corpus, "user_reports_need_original_evidence": True},
            conditional=not corpus,
        )
    if step == "R02":
        evidence = tests.get("numerical")
        return result(
            {"numerical_evidence": evidence, "software_is_not_calibration": True},
            conditional=not evidence,
        )
    if step == "R03":
        evidence = tests.get("workflow")
        claims = (
            c.request.get("evaluation_corpus", {}).get("summary_claims", [])
            if isinstance(c.request.get("evaluation_corpus"), dict)
            else []
        )
        from marketmind.forecasting.proposal import validate_summary_claim

        for claim in claims:
            validate_summary_claim(claim["claim"], claim["rows"])
        return result(
            {
                "workflow_evidence": evidence,
                "summary_claims_checked": len(claims),
                "host_operationally_verified": False,
            },
            conditional=not evidence,
        )
    if step == "R04":
        corpus = c.request.get("evaluation_corpus", {}).get("shadow_comparison")
        if not corpus:
            return _na(
                "PROSPECTIVE_SHADOW_NOT_YET_RUN",
                plan={
                    "freeze_before_outcomes": True,
                    "cost_matched": True,
                    "no_retrospective_skill_claim": True,
                },
            )
        from marketmind.calibration import cost_matched_shadow_comparison

        comparison = cost_matched_shadow_comparison(corpus)
        return result({"comparison": comparison}, conditional=True)
    if step == "R05":
        return result(
            {
                "canonical_skills": [
                    "marketmind-core",
                    "round-triage",
                    "question-research",
                    "source-quality",
                    "forecasting-models",
                    "codex-handoff",
                    "allocation",
                    "monitoring",
                ],
                "profile_registry_bound": True,
                "progressive_reference_loading": "BOUNDED_HASHED",
            }
        )
    if step == "R06":
        return result(
            {
                "release_claim": "SOFTWARE_PROPOSAL_PATH_ONLY",
                "calibration": "UNPROVEN",
                "live_operational_readiness": "SEPARATE_CAPABILITY_GATE",
                "deployment_authorized": False,
                "preserve_official_records": True,
            },
            conditional=True,
        )
    raise ValueError(step)


def base_handlers():
    mapping = {}
    for letter, fn in [
        ("A", intake),
        ("B", mechanics),
        ("C", semantics),
        ("D", research_plan),
        ("E", acquisition),
        ("F", quality),
        ("G", vintage),
        ("O", deltas),
        ("Q", outcomes),
        ("R", release),
    ]:
        mapping.update({f"{letter}{n:02}": fn for n in range(1, 7)})
    mapping.update({"P03": technical, "P05": technical})
    return mapping
