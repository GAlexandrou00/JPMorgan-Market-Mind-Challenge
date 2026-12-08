"""Receipt-bound proposal calculations, confidence and packet reconciliation.

Extends canonical scoring/candidate functions; never writes official decisions.
"""

from __future__ import annotations
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP, localcontext
import re

from ..models import PayoutDefinition, decimal, timestamp
from ..scoring import distribution_band_probabilities, displayed_payouts
from .candidate_analysis import candidate_metrics
from .distributions import DiscreteDistribution
from .law_store import content_hash, validate_complete_law

D = Decimal
EVENTS = ("bullseye", "partial_only", "miss", "void")


def captured_confidence_event(prompt, payout=None, physical_unit=None):
    """Recognize only anchored supported elicitation forms; ambiguity stays null.

    This validates an extracted AST against its captured text. It is not an
    inferred official scoring formula or a generic NLP permission mechanism.
    """
    if not isinstance(prompt, str):
        return "AMBIGUOUS"
    text = " ".join(prompt.casefold().split())
    partial = bool(re.search(r"\bpartial (?:interval|band)\b", text))
    bull = bool(re.search(r"\bbullseye (?:interval|band)\b", text))
    if partial and not bull:
        return "PARTIAL_OR_BETTER"
    if bull and not partial:
        return "BULLSEYE"
    if payout:
        matched = re.search(
            r"\bwithin\s*(?:±|\+/-)\s*(\d+(?:\.\d+)?)\s*(%|percentage points?|basis points?)?",
            text,
        )
        if matched:
            tolerance = decimal(matched.group(1))
            suffix = matched.group(2)
            unit = str(physical_unit or "").casefold().replace("_", " ")
            if (
                suffix
                and "basis point" in suffix
                and unit not in {"bps", "bp", "basis points", "basis point"}
            ):
                return "AMBIGUOUS"
            if (
                suffix
                and suffix in {"%", "percentage point", "percentage points"}
                and unit
                not in {
                    "%",
                    "percent",
                    "percentage",
                    "percentage point",
                    "percentage points",
                    "pp",
                    "rate percent",
                }
            ):
                return "AMBIGUOUS"
            if tolerance == decimal(payout["partial_tolerance"]):
                return "PARTIAL_OR_BETTER"
            if tolerance == decimal(payout["bullseye_tolerance"]):
                return "BULLSEYE"
    return "AMBIGUOUS"


def resolve_law(recipe):
    validate_complete_law(recipe)
    if recipe.get("type") == "discrete":
        with localcontext() as ctx:
            ctx.prec = max(
                60,
                max(-decimal(n["weight"]).as_tuple().exponent for n in recipe["nodes"])
                + 20,
            )
            weights = [decimal(n["weight"]) for n in recipe["nodes"]]
            pivot = max(range(len(weights)), key=weights.__getitem__)
            weights[pivot] += D(1) - sum(weights)
            return DiscreteDistribution(
                tuple(decimal(n["value"]) for n in recipe["nodes"]), tuple(weights)
            )
    if recipe.get("type") == "registered_recipe" or recipe.get("kind"):
        from .model_families import law_from_recipe

        return law_from_recipe(recipe)
    # Historical uniform-mixture scoring is reused through round_package.score_law.
    return recipe


def _probabilities(law, answer, payout):
    if isinstance(law, dict):
        from .round_package import score_law

        return tuple(
            score_law(law, answer, payout)["probabilities"][k] for k in EVENTS[:3]
        )
    return distribution_band_probabilities(law, answer, payout)


def confidence_proposal(probabilities, captured, *, law_hash, answer, scoring_hash):
    """Exact elicited event, with explicit void denominator and proposed quantum."""
    allowed = {
        "prompt",
        "event",
        "denominator",
        "void_probability",
        "quantum",
        "minimum",
        "maximum",
        "quantum_status",
        "prompt_evidence_ref",
        "event_evidence_ref",
        "official_role_status",
        "conditional_interpretation",
    }
    if set(captured) - allowed:
        raise ValueError("Unknown confidence fields")
    probs = {key: decimal(probabilities.get(key, "0")) for key in EVENTS}
    if any(p < 0 or p > 1 for p in probs.values()) or abs(sum(probs.values()) - 1) > D(
        "1e-12"
    ):
        raise ValueError("Invalid confidence probability partition")
    result = dict(
        policy_id="official_elicited_event_percent_v1",
        version=1,
        captured_prompt=captured.get("prompt"),
        prompt_evidence_ref=captured.get("prompt_evidence_ref"),
        elicited_event_AST=captured.get("event", "AMBIGUOUS"),
        law_hash=law_hash,
        answer=str(answer),
        scoring_hash=scoring_hash,
        denominator=captured.get("denominator", "UNKNOWN"),
        value=None,
        unrounded_probability=None,
        official_role_status=captured.get("official_role_status", "UNKNOWN"),
        conditional=False,
        reason=None,
    )
    event = result["elicited_event_AST"]
    if not result["captured_prompt"] or not captured.get("prompt_evidence_ref"):
        result["reason"] = "MISSING_CAPTURED_CONFIDENCE_PROMPT"
        return result
    if event not in {"BULLSEYE", "PARTIAL_OR_BETTER"} or not captured.get(
        "event_evidence_ref"
    ):
        result["reason"] = "AMBIGUOUS_ELICITED_EVENT"
        return result
    # A parsed event is accepted only with its evidence binding; no keyword inference.
    probability = probs["bullseye"] + (
        probs["partial_only"] if event == "PARTIAL_OR_BETTER" else 0
    )
    denominator = result["denominator"]
    if denominator == "VALID_RESOLUTION":
        valid = 1 - probs["void"]
        if valid <= 0:
            result["reason"] = "NO_VALID_RESOLUTION_MASS"
            return result
        probability /= valid
    elif denominator != "UNCONDITIONAL":
        result["reason"] = "UNKNOWN_VOID_DENOMINATOR"
        return result
    if (
        captured.get("void_probability") is None
        or decimal(captured["void_probability"]) != probs["void"]
    ):
        result["reason"] = "UNKNOWN_OR_INCONSISTENT_VOID_PROBABILITY"
        return result
    quantum = decimal(captured.get("quantum", "1"))
    lo, hi = (
        decimal(captured.get("minimum", "0")),
        decimal(captured.get("maximum", "100")),
    )
    if quantum <= 0 or not 0 <= lo <= hi <= 100:
        raise ValueError("Invalid confidence slider domain")
    proposed = captured.get("quantum_status", "PROPOSED") != "EVIDENCED"
    value = (100 * probability / quantum).quantize(
        D(1), rounding=ROUND_HALF_UP
    ) * quantum
    if value < lo or value > hi:
        result["reason"] = "MODELED_EVENT_OUTSIDE_SLIDER_DOMAIN"
        return result
    result.update(
        value=str(value),
        unrounded_probability=str(probability),
        quantum=str(quantum),
        rounding="ROUND_HALF_UP",
        quantum_status="PROPOSED" if proposed else "EVIDENCED",
        conditional=proposed or bool(captured.get("conditional_interpretation")),
        conditional_interpretation=captured.get("conditional_interpretation"),
    )
    return result


def calculate_proposal_question(question):
    """Exact legal grid search after scientific freeze; all values calculator-owned."""
    law_recipe = question["law"]
    law = resolve_law(law_recipe)
    payout = PayoutDefinition.from_mapping(question["payoff"])
    places = question.get("decimal_places", 2)
    if type(places) is not int or not 0 <= places <= 12:
        raise ValueError("Invalid answer precision")
    quantum = D(1).scaleb(-places)
    answers = tuple(decimal(a) for a in question["answers"])
    if (
        not answers
        or len(set(answers)) != len(answers)
        or any(a != a.quantize(quantum) for a in answers)
    ):
        raise ValueError("Invalid/duplicate candidate answers")
    domain = question.get("answer_domain")
    exhaustive = False
    if domain:
        lo, hi, step = (decimal(domain[k]) for k in ("minimum", "maximum", "quantum"))
        if step <= 0 or lo > hi or (hi - lo) % step:
            raise ValueError("Invalid legal answer grid")
        if any(a < lo or a > hi or (a - lo) % step for a in answers):
            raise ValueError("Candidate outside legal domain")
        exhaustive = len(answers) == int((hi - lo) / step) + 1
    from .publication import compile_publication_branch, predictive_package_hash

    publication = compile_publication_branch(
        question.get("void_probability"),
        question.get("void_parameter_basis"),
        question["target_hash"],
        question.get("publication_status_recipe"),
        question.get("target", {}).get("information_cutoff"),
    )
    void_known = publication["void_probability"] is not None
    # Unknown unconditional mass is an explicit valid-resolution planning case.
    # Zero here is the mass inside that conditional outcome space, never a claim
    # that unconditional void probability is known to be zero.
    void = decimal(publication["void_probability"]) if void_known else D(0)
    if void and question.get("void_gross_return") is None:
        raise ValueError("Void accounting requires explicit conditional/evidenced case")
    rewards = displayed_payouts(payout, payout.reference_stake)
    rows = []
    for answer in sorted(answers):
        # Existing finite candidate calculator is the canonical path for exact PMFs.
        if isinstance(law, DiscreteDistribution):
            old = candidate_metrics(law, answer, payout, decimal_places=places)
            conditional = (old.bullseye, old.partial_only, old.miss)
        else:
            conditional = _probabilities(law, answer, payout)
        probabilities = tuple(decimal(str(p)) * (1 - void) for p in conditional) + (
            void,
        )
        if any(p < 0 or p > 1 for p in probabilities) or abs(
            sum(probabilities) - 1
        ) > D("1e-12"):
            raise ValueError("Invalid exclusive event mass")
        displayed = sum(p * r for p, r in zip(probabilities, rewards))
        gross_rewards = rewards
        if payout.payout_semantics == "profit":
            gross_rewards = (
                rewards[0] + payout.reference_stake,
                rewards[1] + payout.reference_stake,
                rewards[2],
            )
        gross = (
            None
            if payout.payout_semantics == "unknown"
            else sum(p * r for p, r in zip(probabilities, gross_rewards))
            + void
            * decimal(question.get("void_gross_return", "0"))
            * payout.reference_stake
        )
        rows.append(
            dict(
                answer=str(answer),
                probabilities={k: str(p) for k, p in zip(EVENTS, probabilities)},
                expected_displayed_payout=str(displayed),
                expected_gross=None if gross is None else str(gross),
                expected_net=None
                if gross is None
                else str(gross - payout.reference_stake),
            )
        )
    # Gross unknown: displayed comparison is explicitly conditional, never verified coin EV.
    objective = (
        "expected_gross"
        if rows[0]["expected_gross"] is not None
        else "expected_displayed_payout"
    )
    ordered = sorted(rows, key=lambda r: (-decimal(r[objective]), decimal(r["answer"])))
    chosen = ordered[0]
    law_hash = predictive_package_hash(law_recipe, publication)
    payoff_hash = content_hash(question["payoff"])
    scoring_hash = content_hash(
        dict(
            law_hash=law_hash,
            payoff_hash=payoff_hash,
            answers=[str(a) for a in sorted(answers)],
            rows=rows,
        )
    )
    confidence_input = dict(question.get("confidence", {}))
    if not void_known:
        confidence_input["void_probability"] = (
            "0" if confidence_input.get("denominator") == "VALID_RESOLUTION" else None
        )
    confidence = confidence_proposal(
        chosen["probabilities"],
        confidence_input,
        law_hash=law_hash,
        answer=chosen["answer"],
        scoring_hash=scoring_hash,
    )
    if not void_known and confidence.get("value") is not None:
        confidence.update(
            conditional=True,
            conditional_interpretation="Given valid resolution; unconditional void probability remains unknown",
        )
    elicited = captured_confidence_event(
        question.get("confidence", {}).get("prompt"),
        question["payoff"],
        question.get("target", {}).get("physical_unit"),
    )
    declared = question.get("confidence", {}).get("event", "AMBIGUOUS")
    if elicited != "AMBIGUOUS" and declared != elicited:
        raise ValueError(
            "Official captured confidence prompt contradicts elicited event AST"
        )
    if elicited == "AMBIGUOUS" and declared != "AMBIGUOUS":
        # Unrecognized prose requires an independently supported AST extension.
        # Existing adapters do not silently manufacture that interpretation.
        confidence.update(
            value=None, unrounded_probability=None, reason="AMBIGUOUS_ELICITED_EVENT"
        )
    gap = (
        decimal(chosen[objective]) - decimal(ordered[1][objective])
        if len(ordered) > 1
        else None
    )
    max_stake = decimal(question.get("maximum_stake", "2500"))
    coins_gap = None if gap is None else gap * max_stake / payout.reference_stake
    analysis_hash = content_hash(
        {
            "scoring_hash": scoring_hash,
            "confidence": confidence,
            "publication_branch": publication,
        }
    )
    result = dict(
        schema_version=1,
        question_id=question["question_id"],
        target_hash=question["target_hash"],
        unit=question.get("target", {}).get("physical_unit", question.get("unit")),
        decimal_places=places,
        data_cutoff=question.get("target", {}).get("information_cutoff"),
        evidence_class=question.get(
            "evidence_class",
            question.get("model", {}).get(
                "evidence_class",
                "SPARSE_PROVISIONAL" if question.get("model") else "JUDGMENTAL",
            ),
        ),
        data_hash=question["data_hash"],
        law_hash=law_hash,
        recipe_hash=question.get("recipe_hash", law_hash),
        analysis_hash=analysis_hash,
        payoff_hash=payoff_hash,
        status="CONDITIONAL"
        if not void_known or gross is None or confidence["conditional"]
        else "REVIEWED_CALCULATION",
        publication_branch=publication,
        probability_denominator="UNCONDITIONAL"
        if void_known
        else "GIVEN_VALID_RESOLUTION",
        answer=chosen["answer"],
        probabilities=chosen["probabilities"],
        confidence=confidence,
        expected_gross=chosen["expected_gross"],
        expected_net=chosen["expected_net"],
        reference_stake=str(payout.reference_stake),
        candidate_rows=rows,
        searched_domain={
            "answers": [str(a) for a in sorted(answers)],
            "exhaustive_legal_grid": exhaustive,
            "claim": "LEGAL_GRID_ARGMAX" if exhaustive else "BEST_AMONG_EVALUATED",
        },
        next_answer_improvement_at_maximum_stake=None
        if coins_gap is None
        else str(coins_gap),
        review_materiality="LOW_DECISION_MATERIALITY"
        if coins_gap is not None and coins_gap <= 1
        else "REVIEW",
        materiality_convention="one_expected_coin_at_maximum_stake_v1",
        stake=None,
        stake_status="PENDING_PORTFOLIO",
        entry_status="PROPOSED_NOT_ENTERED",
    )
    result["calculation_hash"] = content_hash(result)
    return result


def validate_calculation_vector(rows):
    """N03 vector excludes stakes and acceptance/transaction generations."""
    if not rows or len({r["question_id"] for r in rows}) != len(rows):
        raise ValueError("Missing/duplicate configured questions")
    fields = (
        "question_id",
        "status",
        "target_hash",
        "data_hash",
        "law_hash",
        "recipe_hash",
        "analysis_hash",
        "payoff_hash",
    )
    vector = []
    for row in sorted(rows, key=lambda r: r["question_id"]):
        if row.get("stake") is not None or row.get("stake_status") not in {
            None,
            "PENDING_PORTFOLIO",
        }:
            raise ValueError("Question vector must be stake-free")
        if row.get("probabilities"):
            if row.get("calculation_hash") != content_hash(
                {k: v for k, v in row.items() if k != "calculation_hash"}
            ):
                raise ValueError("Calculation content hash mismatch")
            probs = [decimal(row["probabilities"][e]) for e in EVENTS]
            if any(p < 0 or p > 1 for p in probs) or abs(sum(probs) - 1) > D("1e-12"):
                raise ValueError("Invalid question event partition")
        vector.append({field: row.get(field) for field in fields})
    return dict(
        schema_version=1,
        kind="QuestionCalculationVector",
        questions=vector,
        vector_hash=content_hash(vector),
    )


def assemble_packet(rows, portfolio, coverage, *, accepted_at):
    vector = validate_calculation_vector(rows)
    if (
        portfolio is not None
        and portfolio.get("question_vector_hash") != vector["vector_hash"]
    ):
        raise ValueError("Stale mixed question/portfolio vector")
    if portfolio is not None:
        if (
            timestamp(coverage["scan_started_at"]) < timestamp(portfolio["created_at"])
            or coverage.get("allocation_hash") != portfolio["allocation_hash"]
        ):
            raise ValueError("Final scan must follow and bind current allocation")
    result_rows = []
    for row in rows:
        copy = dict(row)
        if portfolio is not None and row["question_id"] in portfolio["stakes"]:
            copy.update(
                stake=portfolio["stakes"][row["question_id"]], stake_status="PROPOSED"
            )
        result_rows.append(copy)
    missing = [
        r["question_id"]
        for r in rows
        if r.get("answer") is None or not r.get("probabilities")
    ]
    readiness = "INCOMPLETE"
    if coverage.get("complete") and portfolio:
        readiness = (
            "CONDITIONAL_ON_RESTRICTED_OPPORTUNITIES"
            if missing
            else "REVIEWED_CONDITIONAL"
        )
    if portfolio:
        calculation_status = portfolio.get(
            "calculation_status",
            portfolio.get("allocation", {}).get("selected", {}).get("status"),
        )
        if calculation_status == "NUMERICAL_PRECISION_UNRESOLVED":
            readiness = "INCOMPLETE_NUMERICAL_PRECISION"
        elif calculation_status not in {"VERIFIED_NUMERICAL", "APPROXIMATE_WITH_BOUND"}:
            readiness = "INCOMPLETE_NUMERICAL"
    packet = dict(
        schema_version=1,
        kind="CurrentPackageVector",
        question_vector=vector,
        portfolio=portfolio,
        questions=result_rows,
        coverage=coverage,
        delivered_at=accepted_at,
        entry_status="PROPOSED_NOT_ENTERED",
        approval_ref=None,
        readiness=readiness,
        missing_opportunities=missing,
    )
    packet["package_hash"] = content_hash(packet)
    return packet


def validate_release_uses(
    releases,
    claims,
    cutoff,
    actual_model_input_refs=None,
    expected_target_hash=None,
    assessed_by=None,
):
    """Critical release gates require a current source/claim/consumed-input edge.

    The trusted compiler supplies input_ref -> consumed claim IDs after eligibility
    filtering. A matching keyword, raw row or nonempty list is not consumption.
    """
    from .contracts import ReleaseUseReceipt, strict_from_mapping

    if isinstance(claims, list):
        if any(not isinstance(c, dict) or not c.get("claim_id") for c in claims) or len(
            {c["claim_id"] for c in claims}
        ) != len(claims):
            raise ValueError("Unique typed claim identities required")
        claims = {c["claim_id"]: c for c in claims}
    if not isinstance(claims, dict):
        raise ValueError("Typed claim ledger required")
    actual_refs = (
        actual_model_input_refs if isinstance(actual_model_input_refs, dict) else {}
    )
    failed = []
    seen = set()
    for release in releases:
        rec = strict_from_mapping(ReleaseUseReceipt, release)
        if rec.event_id in seen:
            raise ValueError("Duplicate ambiguous release-use event")
        seen.add(rec.event_id)
        if rec.materiality != "CRITICAL" or rec.due_at > timestamp(cutoff):
            continue
        refs = rec.claim_refs
        actual = [(r, claims[r]) for r in refs if r in claims]
        source_ok = bool(actual) and len(actual) == len(refs)
        for _, claim in actual:
            evidence = claim.get("evidence_refs", [])
            matched = any(
                e == rec.acquisition_ref
                or isinstance(e, str)
                and e.startswith(str(rec.acquisition_ref) + ":")
                or isinstance(e, dict)
                and e.get("snapshot_hash") == rec.acquisition_ref
                for e in evidence
            )
            source_ok = source_ok and matched
            available = claim.get("available_at")
            source_ok = (
                source_ok
                and available is not None
                and timestamp(available) <= timestamp(cutoff)
            )
        affected = set(rec.affected_feature_or_branch_refs)
        edge = any(
            ref in affected and claim_id in actual_refs.get(ref, ())
            for claim_id, claim in actual
            for ref in claim.get("linked_model_inputs", ())
        )
        timing = rec.available_at_status == "KNOWN" and (
            assessed_by is None or rec.assessed_at <= timestamp(assessed_by)
        )
        target_ok = bool(rec.target_hash) and (
            expected_target_hash is None or rec.target_hash == expected_target_hash
        )
        no_change = rec.disposition == "ASSESSED_NO_CHANGE" and bool(
            rec.rationale.strip()
        )
        if (
            not target_ok
            or not timing
            or not rec.satisfied(cutoff, assessed_by=assessed_by)
            or not source_ok
            or not (no_change or edge)
        ):
            failed.append(rec.event_id)
    return dict(complete=not failed, unassessed_critical_events=failed)


def validate_summary_claim(claim, rows):
    required = {
        "claim_id",
        "metric_id",
        "dataset_filter_id",
        "candidate_refs",
        "row_refs",
        "comparison_direction",
        "quantifier",
        "tolerance",
    }
    if (
        set(claim) != required
        or not rows
        or set(claim["row_refs"]) != {r["row_id"] for r in rows}
    ):
        raise ValueError("Unverifiable comparative claim")
    tol = decimal(claim["tolerance"])
    if tol < 0 or claim["comparison_direction"] not in {"LOWER", "HIGHER"}:
        raise ValueError("Invalid comparator")
    tests = []
    for row in rows:
        if (
            row["metric_id"] != claim["metric_id"]
            or row["dataset_filter_id"] != claim["dataset_filter_id"]
        ):
            raise ValueError("Mismatched metric/filter")
        a, b = (decimal(row[c]) for c in claim["candidate_refs"])
        tests.append(
            a < b - tol if claim["comparison_direction"] == "LOWER" else a > b + tol
        )
    count = sum(tests)
    actual = "ALL" if count == len(tests) else "NONE" if not count else "MIXED"
    valid = claim["quantifier"] == actual or claim["quantifier"] == "SOME" and count > 0
    if not valid:
        raise ValueError("Comparative prose contradicts bound numerical rows")
    return dict(
        generated_result=actual,
        matching_rows=count,
        total_rows=len(rows),
        evidence_hash=content_hash(rows),
    )


def chronology(
    *, computed_at, checked_at, delivered_at, lock_at, approved_at=None, entered_at=None
):
    values = {k: timestamp(v) if v else None for k, v in locals().copy().items()}
    if (
        values["computed_at"]
        and values["checked_at"]
        and values["checked_at"] < values["computed_at"]
    ):
        raise ValueError("Check precedes computation")
    prelock = (
        None
        if not values["lock_at"]
        or any(values[k] is None for k in ("computed_at", "checked_at", "delivered_at"))
        else all(
            values[k] <= values["lock_at"]
            for k in ("computed_at", "checked_at", "delivered_at")
        )
    )
    return dict(
        pre_lock_verified=prelock,
        approval_known=approved_at is not None,
        entry_known=entered_at is not None,
    )
