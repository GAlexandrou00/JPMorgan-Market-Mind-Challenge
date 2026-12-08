"""Execute eligible Core actions, deduplicated by their canonical IDs."""

from dataclasses import asdict
from marketmind_orchestrator.orchestrator.actions import ActionKind as K
from marketmind_orchestrator.auth.plan_usage import PlanFailure
from marketmind_orchestrator.workflow.states import QuestionWorkflowState as Q


async def dispatch(app, number, *, start_triage=False):
    async with app.dispatch_lock:
        plan = app.core.get_plan(number)
        for action in plan.actions:
            if action.action_kind == K.RUN_IMPLEMENTATION:
                from .review import launch_implementation

                await launch_implementation(app, action)
                continue
            if action.action_kind not in {
                K.RUN_ROUND_TRIAGE,
                K.RUN_IMPLEMENTATION_HANDOFF,
                K.RUN_ALLOCATION_ANALYSIS,
            }:
                continue
            if action.action_kind == K.RUN_ROUND_TRIAGE and not start_triage:
                continue
            if action.action_kind == K.RUN_IMPLEMENTATION_HANDOFF:
                # Capture a handoff's HEAD only when its publication slot is
                # available. A prior human commit must not strand queued work
                # with an immutable handoff referring to the old HEAD.
                if app.store.get("review_lock"):
                    continue
                if any(
                    q.question_id != action.question_id
                    and q.state
                    in {
                        Q.HANDOFF_IN_PROGRESS,
                        Q.READY_FOR_IMPLEMENTATION,
                        Q.IMPLEMENTATION_IN_PROGRESS,
                        Q.AWAITING_IMPLEMENTATION_REVIEW,
                    }
                    for q in app.workflow.get_snapshot(number).questions
                ):
                    continue
                if any(
                    r["role"] == str(action.agent_role)
                    and r["status"] in {"PENDING", "RUNNING"}
                    for r in app.store.runs(number)
                ):
                    continue
            try:
                app.gate.check()
            except PlanFailure:
                continue
            existing = next(
                (
                    r
                    for r in app.store.runs(number)
                    if r["action_id"] == action.action_id
                ),
                None,
            )
            if existing:
                continue  # Explicit Retry is required for paused/interrupted runs.
            payload = dict(action=asdict(action))
            run = app.store.reserve(
                action_id=action.action_id,
                role=action.agent_role,
                number=number,
                target=action.question_id,
                payload=payload,
            )
            app.launch(run["id"])
    return app.core.get_plan(number)
