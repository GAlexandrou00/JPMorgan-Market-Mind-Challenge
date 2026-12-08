"""Durable streamed attempts. No partial answer is committed as conversation."""

import asyncio
from dataclasses import asdict
from pydantic import TypeAdapter
from marketmind_orchestrator.auth.plan_usage import PlanFailure, FailureKind
from marketmind_orchestrator.agents.outputs import (
    RoundTriageOutput,
    ImplementationHandoffOutput,
    AllocationOutput,
    AllocationReadiness,
)
from marketmind_orchestrator.orchestrator.actions import (
    AgentExecutionRequest,
    OrchestrationAction,
    ActionKind as K,
)
from marketmind_orchestrator.orchestrator.errors import OrchestrationError
from marketmind_orchestrator.workflow.errors import WorkflowError
from marketmind_orchestrator.forecast_repository.errors import ForecastRepositoryError
from marketmind_orchestrator.forecast_repository.schemas import RepositoryArtifactRef
from .store import session_id, now
from .sessions import AttemptSession


START = {
    K.RUN_ROUND_TRIAGE: ("start_round_triage", K.WAIT_FOR_TRIAGE_RESULT),
    K.RUN_IMPLEMENTATION_HANDOFF: ("start_handoff", K.WAIT_FOR_HANDOFF_RESULT),
    K.RUN_ALLOCATION_ANALYSIS: ("start_allocation", K.WAIT_FOR_ALLOCATION_RESULT),
}


def evidence_refs(value):
    """Collect immutable repository references from the exact run context."""
    if isinstance(value, dict):
        if {"relative_path", "content_sha256", "exists"} <= value.keys():
            yield RepositoryArtifactRef.model_validate(value)
        else:
            for child in value.values():
                yield from evidence_refs(child)
    elif isinstance(value, (list, tuple)):
        for child in value:
            yield from evidence_refs(child)


def prepare(app, run, payload):
    if "execution_request" in payload:
        request = TypeAdapter(AgentExecutionRequest).validate_python(
            payload["execution_request"]
        )
        current = app.core.build_execution_request(request.action)
        if current != request:
            raise ValueError("Run references changed")
        return request
    action = TypeAdapter(OrchestrationAction).validate_python(payload["action"])
    method, wait = START[action.action_kind]
    event_id = "agent:" + run["id"] + ":start"
    events = app.workflow.get_events(action.round_number)
    if any(event.event_id == event_id for event in events):
        match = next(
            (
                a
                for a in app.core.get_plan(action.round_number).actions
                if a.action_kind == wait
                and a.question_id == action.question_id
                and a.workflow_revision == action.workflow_revision + 1
            ),
            None,
        )
        if match is None:
            raise ValueError("Interrupted dispatch is stale")
        request = app.core.build_execution_request(match)
    else:
        request = getattr(app.core, method)(action, event_id=event_id)
    payload["execution_request"] = asdict(request)
    # Baseline fingerprint identifies reserved inputs; this checkpoint stores
    # the resulting public Core reference without modifying the reservation.
    app.store.artifact(run["id"], "request.json", payload)
    return request


async def execute(app, run_id, *, retry=False):
    if not app.store.claim(run_id, retry=retry):
        return
    run = app.store.run(run_id)
    payload = app.store.request(run_id)
    events = []
    attempt = (app.store.get("attempt:" + run_id) or 0) + 1
    app.store.put("attempt:" + run_id, attempt)

    async def emit(event):
        # Visible events only. Do not persist raw SDK reasoning events.
        events.append(event)
        app.store.artifact(run_id, f"attempt-{attempt}.json", events)

    request = None
    try:
        app.gate.check()
        if payload.get("kind") == "cycle-technical-review":
            from .cycle import execute_technical_review

            await execute_technical_review(app, run, payload, emit)
        elif payload.get("kind") in {"supervisor", "supervisor-follow-up"}:
            from .supervisor import execute_review, execute_follow_up

            method = (
                execute_review if payload["kind"] == "supervisor" else execute_follow_up
            )
            await method(app, run, payload, emit)
        elif run["session_id"]:
            context = app.context(run["round_number"], run["target"])
            context["_routing"] = payload.get("_routing", {})
            history = app.store.history(run["session_id"])
            result = await app.runtime.run(
                run["role"],
                number=run["round_number"],
                target=run["target"],
                payload=context,
                history=history,
                discussion=True,
                emit=emit,
                session=AttemptSession(app.store, run["session_id"]),
            )
            # Current contexts are provenance, not a second process authority.
            snapshot = app.store.snapshot(
                "turn",
                run["round_number"],
                run["target"],
                result | {"created_at": now()},
            )
            app.store.complete_chat(run_id, result["items"], snapshot)
        else:
            request = prepare(app, run, payload)
            target = run["target"] or (
                "allocation"
                if request.action.action_kind == K.WAIT_FOR_ALLOCATION_RESULT
                else "control"
            )
            context = app.context(run["round_number"], target)
            if request.action.action_kind == K.WAIT_FOR_HANDOFF_RESULT:
                from .handoff import handoff_context

                context = handoff_context(app, request)
            if target == "control":
                context["authority"] = app.repository.get_authority_bundle().model_dump(
                    mode="json"
                )
            if target == "allocation":
                context["discussion_feedback"] = app.store.history(
                    session_id(run["round_number"], "allocation")
                )
            context["_routing"] = payload.get("_routing", {})
            relevant = context.get("tool_context", context.get("round_context"))
            head = relevant["snapshot"]["head_sha"]
            refs = tuple(evidence_refs(context))
            result = await app.runtime.run(
                run["role"],
                number=run["round_number"],
                target=run["target"],
                payload=context,
                emit=emit,
            )
            # Validate relevant artifact bytes before accepting structured output.
            app.repository.validate_artifact_versions(refs, expected_head=head)
            kind = {
                K.WAIT_FOR_TRIAGE_RESULT: "triage",
                K.WAIT_FOR_HANDOFF_RESULT: "handoff",
                K.WAIT_FOR_ALLOCATION_RESULT: "allocation",
            }[request.action.action_kind]
            token = app.store.snapshot(
                kind,
                run["round_number"],
                run["target"],
                dict(
                    output=result["output"],
                    repository_head=head,
                    request=asdict(request),
                    skills=result["skills"],
                    usage=result.get("usage", {}),
                    created_at=now(),
                ),
            )
            if kind == "triage":
                app.core.apply_round_triage_result(
                    request,
                    RoundTriageOutput.model_validate(result["output"]),
                    triage_version=token,
                    event_id="agent:" + run_id + ":complete",
                )
                app.store.put(f"triage:{run['round_number']}", token)
            elif kind == "handoff":
                handoff = ImplementationHandoffOutput.model_validate(result["output"])
                from .cycle import get as cycle_state

                cycle = cycle_state(app, run["round_number"])
                if (
                    cycle
                    and cycle.get("implementation_authorization")
                    and handoff.readiness.value != "READY"
                ):
                    app.store.put(
                        f"cycle-handoff-feedback:{run['round_number']}:{run['target']}",
                        dict(
                            output_version=token,
                            blockers=handoff.blockers,
                            delegation=cycle["implementation_authorization"],
                        ),
                    )
                    raise ValueError(
                        "Delegated handoff is incomplete; retain approved package and refresh technical preparation"
                    )
                app.core.apply_handoff_result(
                    request, handoff, event_id="agent:" + run_id + ":complete"
                )
                app.store.put(f"handoff:{run['round_number']}:{run['target']}", token)
                app.store.append(
                    session_id(run["round_number"], run["target"]),
                    "handoff-stage:" + run_id,
                    {
                        "role": "developer",
                        "actor": "CODEX_HANDOFF_AGENT",
                        "provenance": {
                            "run_id": run_id,
                            "model": payload.get("_routing", {}).get("model"),
                            "effort": payload.get("_routing", {}).get("effort"),
                            "input_hash": run["fingerprint"],
                        },
                        "content": "Approved research has been prepared for implementation. "
                        "The system will continue within the approved files and report the outcome here.",
                    },
                )
            else:
                output = AllocationOutput.model_validate(result["output"])
                final = output.readiness == AllocationReadiness.FINAL_ALLOCATION_READY
                if final:
                    from .allocation import validate_final

                    validate_final(app, run["round_number"], output)
                app.core.apply_allocation_result(
                    request,
                    output,
                    allocation_version=token if final else None,
                    event_id="agent:" + run_id + ":complete" if final else None,
                )
                app.store.put(f"allocation:{run['round_number']}", token)
            app.store.finish(run_id, "COMPLETED", output_version=token)
        await emit({"type": "completed"})
    except PlanFailure as failure:
        app.gate.fail(failure)
        status = (
            "PAUSED_USAGE_LIMIT"
            if failure.kind == FailureKind.USAGE_LIMIT_REACHED
            else "PAUSED_TEMPORARY"
            if failure.kind
            in {
                FailureKind.USAGE_AVAILABILITY_TEMPORARY,
                FailureKind.TRANSIENT_NETWORK_ERROR,
            }
            else "FAILED"
        )
        app.store.finish(
            run_id, status, failure=failure.kind, request_id=failure.request_id
        )
        app.store.artifact(
            run_id,
            "error.json",
            dict(
                kind=str(failure.kind),
                code=failure.code,
                status=failure.status,
                request_id=failure.request_id,
                param=failure.param,
            ),
        )
        await emit({"type": "incomplete", "text": str(failure.kind)})
    except asyncio.CancelledError:
        app.store.finish(run_id, "INTERRUPTED", failure=FailureKind.INTERRUPTED)
        await emit(
            {"type": "incomplete", "text": "Interrupted. Your message is saved."}
        )
        raise
    except (OrchestrationError, WorkflowError, ForecastRepositoryError, ValueError):
        app.store.finish(run_id, "STALE_REJECTED", failure="STALE_OR_INVALID_RESULT")
        await emit(
            {
                "type": "incomplete",
                "text": "Evidence or workflow changed. Review before retrying.",
            }
        )
    except Exception as error:
        # Never persist repr(exception): provider/token errors can contain secrets.
        # Class and code locations are enough to diagnose local failures safely.
        import traceback
        from pathlib import Path

        app.store.artifact(
            run_id,
            "error.json",
            dict(
                kind=str(FailureKind.MODEL_ERROR),
                exception_type=type(error).__name__,
                frames=[
                    dict(file=Path(f.filename).name, line=f.lineno, function=f.name)
                    for f in traceback.extract_tb(error.__traceback__)[-10:]
                ],
            ),
        )
        app.store.finish(run_id, "FAILED", failure=FailureKind.MODEL_ERROR)
        await emit(
            {
                "type": "incomplete",
                "text": "Model operation failed. Work is saved; retry is available.",
            }
        )
    finally:
        app.store.artifact(run_id, f"attempt-{attempt}.json", events)
    if app.store.run(run_id)["status"] == "COMPLETED" and not payload.get(
        "kind", ""
    ).startswith(("supervisor", "cycle-")):
        await app.dispatch(run["round_number"])
