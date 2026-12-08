"""Refresh invalid cycle-owned requests without accepting their failed outputs."""

from datetime import datetime, timezone, timedelta
from .store import now, session_id
from . import supervisor as S
from .routing import routing
from marketmind_orchestrator.agents.common import AgentRole as Role


def cooldown(state, key, reason):
    counts = dict(state.get("recovery_counts", {}))
    counts[key] = counts.get(key, 0) + 1
    delay = (
        20 * 60
        if key.startswith(("repair:", "retry:", "codex:")) or counts[key] % 3 == 0
        else 30
    )
    return state | dict(
        phase="PAUSED_TEMPORARY",
        recovery_counts=counts,
        next_retry_at=(
            datetime.now(timezone.utc) + timedelta(seconds=delay)
        ).isoformat(),
        reason=reason,
    )


def refresh(app, number, state, run):
    from .cycle import save

    previous = state.get("superseded_runs", {})
    if run["id"] in previous:
        return state
    payload = app.store.request(run["id"])
    kind = payload.get("kind")
    action = state["id"] + ":refresh:" + run["id"]
    existing = next(
        (r for r in app.store.runs(number) if r["action_id"] == action), None
    )
    replacement = existing
    if not existing and kind == "supervisor-follow-up":
        frozen = S.capture(app, number)
        token = app.store.snapshot(
            "cycle-research-input",
            number,
            None,
            dict(state=frozen, created_at=now(), cycle_id=state["id"]),
        )
        replacement = app.store.reserve(
            action_id=action,
            sid=session_id(number, run["target"]),
            role=Role.QUESTION_RESEARCH,
            number=number,
            target=run["target"],
            payload=payload
            | dict(
                snapshot_id=token,
                supervisor_run_id=state["id"],
                instruction_id=action,
                context=app.context(number, run["target"]),
                history=app.store.history(session_id(number, run["target"])),
                question_baseline=S.guard(app, frozen, question_id=run["target"]),
                _routing=routing(app.store, Role.QUESTION_RESEARCH),
            ),
        )
    elif not existing and kind == "cycle-technical-review":
        attempts = dict(state.get("technical_review_attempts", {}))
        attempts[run["target"]] = attempts.get(run["target"], 0) + 1
        state = state | {"technical_review_attempts": attempts}
    elif not existing and "execution_request" in payload:
        # The workflow remains in its started WAIT stage after invalid output.
        request = payload["execution_request"]
        target = run["target"]
        old_kind = request["action"]["action_kind"]
        wait = next(
            (
                a
                for a in app.core.get_plan(number).actions
                if a.question_id == target and a.action_kind.value == old_kind
            ),
            None,
        )
        if wait:
            from dataclasses import asdict

            replacement = app.store.reserve(
                action_id=action,
                role=run["role"],
                number=number,
                target=target,
                payload=dict(
                    execution_request=asdict(app.core.build_execution_request(wait)),
                    _routing=routing(app.store, run["role"]),
                ),
            )
    # Supervisors are recreated by the next tick from a fresh whole-round input.
    state = state | {
        "superseded_runs": previous
        | {run["id"]: replacement["id"] if replacement else None},
        "owned_runs": list(
            dict.fromkeys(
                state["owned_runs"] + ([replacement["id"]] if replacement else [])
            )
        ),
        "consumed_review": run["id"],
    }
    state = cooldown(
        state,
        "invalid:" + str(run["role"]) + ":" + str(run["target"]),
        "Automatically refreshing invalid or changed inputs; rejected evidence is retained and grants no approval.",
    )
    save(app, number, state)
    return state


def finish_package_approval(app, number, state, permission):
    """Resume only the original protected click, never approve changed research."""
    from .snapshots import research_snapshot
    from marketmind_orchestrator.workflow.states import (
        QuestionWorkflowState as Q,
        ApprovalType,
        ApprovalStatus,
    )

    event = state.get("implementation_event_id")
    if (
        not event
        or permission.get("actor") != "HUMAN_PARTICIPANT"
        or permission.get("event_id") != event
        or permission.get("package_version") != state.get("package_version")
        or app.store.get("review_lock")
    ):
        return False
    approvals = app.workflow.get_approvals(number)
    missing = [
        (qid, token)
        for qid, token in permission["research_versions"].items()
        if not any(
            a.question_id == qid
            and a.approval_type == ApprovalType.RESEARCH
            and a.status == ApprovalStatus.ACTIVE
            and a.actor == "HUMAN_PARTICIPANT"
            and a.subject_version == token
            for a in approvals
        )
    ]
    for qid, token in missing:
        q = app.workflow.get_question(number, qid)
        if (
            q.state not in {Q.RESEARCHING, Q.AWAITING_RESEARCH_APPROVAL}
            or research_snapshot(app, number, qid) != token
        ):
            return False
        if (
            q.state == Q.AWAITING_RESEARCH_APPROVAL
            and q.current_research_version != token
        ):
            return False
    for qid, token in missing:
        q = app.workflow.get_question(number, qid)
        if q.state == Q.RESEARCHING:
            q = app.workflow.mark_research_ready(
                number,
                qid,
                token,
                event_id=event + ":ready:" + qid,
                expected_revision=q.revision,
            )
        app.workflow.approve_research(
            number,
            qid,
            token,
            event_id=event + ":approve:" + qid,
            expected_revision=q.revision,
        )
    return True
