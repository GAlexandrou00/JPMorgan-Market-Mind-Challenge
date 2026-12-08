"""Durable readable phase reports, projected from exact immutable evidence.

No model call, approval or forecasting-repository write capability.
"""

from decimal import Decimal
from .store import session_id, now, version


def text(item):
    content = item.get("content", "")
    return (
        content
        if isinstance(content, str)
        else "\n".join(c.get("text", "") for c in content if isinstance(c, dict))
    )


def publish(app, number, state, kind, subject, content, *, run_id=None):
    identity = version(
        "phase-report", dict(cycle=state["id"], kind=kind, subject=subject)
    )
    cached = app.store.get(identity)
    if cached:
        value = app.store.load_snapshot(cached)
    else:
        route = app.store.request(run_id).get("_routing", {}) if run_id else {}
        value = dict(
            cycle_id=state["id"],
            phase=kind,
            subject_version=subject,
            created_at=now(),
            actor="ROUND_DIRECTOR_AGENT",
            content=content,
            provenance=dict(
                run_id=run_id,
                model=route.get("model"),
                effort=route.get("effort"),
                input_hash=subject,
                output_hash=version("report-content", content),
                phase_report=identity,
            ),
        )
        cached = app.store.snapshot("phase-report", number, None, value)
        app.store.put(identity, cached)
    app.store.append(
        session_id(number, "control"),
        identity,
        dict(
            role="assistant",
            actor=value["actor"],
            content=value["content"],
            provenance=value["provenance"]
            | {"phase_report_version": cached, "created_at": value["created_at"]},
        ),
    )
    return cached


def research(app, number, state, package, dashboard):
    parts = [
        "## Research complete — review all "
        + str(len(package["questions"]))
        + " cases",
        "All cases passed the frozen supervisor review. **Implement all 10** means you accept this exact research package and authorize automatic implementation, validation and supervisor QA. No research approval exists until that click.",
        "The following are the saved question-agent conclusions and supervisor checks, with their original uncertainties. Open each question chat for full sources and history.",
    ]
    for q in dashboard["questions"]:
        snapshot = app.store.load_snapshot(package["questions"][q["question_id"]])
        answers = [
            i
            for i in snapshot["items"]
            if i.get("role") == "assistant"
            and i.get("actor") not in {"ASTRA_SUPERVISOR", "SUPERVISOR_AGENT"}
        ]
        parts.extend(
            [
                "### " + q["question_id"],
                text(answers[-1]) if answers else "No visible research answer.",
                "**Supervisor:** " + q["rationale"],
            ]
        )
    return "\n\n".join(parts)


def implementation(app, number):
    parts = [
        "## Implementation complete",
        "Every required question passed automatic validation and an exact frozen supervisor review. Approved question artifacts were committed locally. Allocation analysis and challenge will now continue automatically.",
    ]
    for q in app.workflow.get_snapshot(number).questions:
        parts.append(
            "- "
            + q.question_id
            + ": validated; AI supervisor approval of `"
            + q.current_implementation_version
            + "`."
        )
    return "\n\n".join(parts)


def final(app, number, package, proposal, decision):
    parts = [
        "## Allocation complete — final package for your review",
        "All implementations and the allocation challenge passed. **Approve final package** approves this exact allocation. Submission remains manual.",
        "| Question | Answer | Unit | Coins | Confidence /100 | Bullseye | Partial only | Miss |",
        "|---|---:|---|---:|---:|---:|---:|---:|",
    ]
    for r in package["rows"]:
        cells = [
            r["question_id"],
            r["answer"],
            r["unit"],
            r["stake"],
            r["confidence"] if r["confidence"] is not None else "Not supplied",
            *(
                format(Decimal(r[k]) * 100, "f") + "%"
                for k in ("p_bullseye", "p_partial_only", "p_miss")
            ),
        ]
        parts.append(
            "| "
            + " | ".join(str(v).replace("|", "\\|").replace("\n", " ") for v in cells)
            + " |"
        )
    parts.extend(
        [
            "",
            "**Supervisor challenge:** " + decision["rationale"],
            "**Allocation rationale and risks:**",
        ]
    )
    output = proposal["snapshot"]["output"]
    for row in output["recommended_allocation"]:
        parts.append("- " + row["question_id"] + ": " + row["reasoning"])
    for key in ("risk_map", "stress_tests", "required_actions", "qa_notes"):
        if output.get(key):
            parts.append("**" + key.replace("_", " ").capitalize() + ":**")
            parts.extend("- " + value for value in output[key])
    for portfolio in output.get("candidate_portfolios", []):
        parts.append(
            "**Portfolio comparison — "
            + portfolio["name"]
            + ":** "
            + (
                portfolio.get("expected_value_or_payoff_summary")
                or "Expected payout not supplied."
            )
        )
        parts.extend("- Assumption: " + v for v in portfolio.get("assumptions", []))
    for dossier in output.get("question_dossiers", []):
        risks = dossier.get("model_evidence_risk", []) + dossier.get(
            "shared_failure_modes", []
        )
        if risks:
            parts.append(
                "**"
                + dossier["question_id"]
                + " evidence/shared risks:** "
                + "; ".join(risks)
            )
    for key in ("mechanics",):
        if output.get(key):
            from .store import canonical

            parts.append(
                "**"
                + key.replace("_", " ").capitalize()
                + ":** "
                + canonical(output[key])
            )
    return "\n".join(parts)
