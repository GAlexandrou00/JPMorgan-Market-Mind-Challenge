"""FastAPI localhost UI; CSRF/origin checks guard every consequential action."""

import asyncio
from contextlib import asynccontextmanager
from dataclasses import asdict
import json
from pathlib import Path
import secrets
from urllib.parse import urlparse
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import (
    HTMLResponse,
    JSONResponse,
    RedirectResponse,
    StreamingResponse,
)
from fastapi.staticfiles import StaticFiles
from jinja2 import Environment, FileSystemLoader, select_autoescape
from pydantic import TypeAdapter
from marketmind_orchestrator.model_implementation.artifacts import redact
from marketmind_orchestrator.errors import MarketMindError
from marketmind_orchestrator.orchestrator.actions import (
    OrchestrationAction,
    ActionKind as K,
)
from marketmind_orchestrator.auth.plan_usage import PlanFailure
from marketmind_orchestrator.runtime import (
    allocation,
    review,
    supervisor,
    cycle,
    completion,
)
from marketmind_orchestrator.runtime.routing import defaults, efforts
from marketmind_orchestrator.runtime.store import session_id
from marketmind_orchestrator.workflow.states import QuestionWorkflowState as Q

CREDIT_WARNING = (
    "This app does not use an OpenAI API key or configure API billing. "
    "To ensure no ChatGPT credits are used after included usage is exhausted, "
    "keep app credit usage disabled in ChatGPT Settings → Usage."
)
USAGE_URL = "https://chatgpt.com/#settings/Usage"


def create_app(service, *, manage_lifecycle=True):
    csrf = secrets.token_urlsafe(32)
    origin = f"http://127.0.0.1:{service.settings.app_port}"
    templates = Environment(
        loader=FileSystemLoader(service.settings.app_root / "ui/templates"),
        autoescape=select_autoescape(),
    )

    @asynccontextmanager
    async def lifespan(app):
        if manage_lifecycle:
            service.acquire()
        try:
            if manage_lifecycle:
                service.monitoring.task = asyncio.create_task(
                    service.monitoring.daemon()
                )
                service.cycle_task = asyncio.create_task(cycle.daemon(service))
            yield
        finally:
            if manage_lifecycle:
                await service.close()

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.service = service
    app.mount(
        "/static",
        StaticFiles(directory=service.settings.app_root / "ui/static"),
        name="static",
    )

    @app.middleware("http")
    async def local_security(request, call_next):
        host = request.headers.get("host", "")
        if host not in {
            f"127.0.0.1:{service.settings.app_port}",
            f"localhost:{service.settings.app_port}",
        }:
            return JSONResponse({"detail": "Loopback host required"}, status_code=403)
        supplied_origin = request.headers.get("origin")
        if supplied_origin and supplied_origin not in {
            origin,
            origin.replace("127.0.0.1", "localhost"),
        }:
            return JSONResponse({"detail": "External origin rejected"}, status_code=403)
        if request.method not in {"GET", "HEAD"}:
            cookie, token = (
                request.cookies.get("marketmind_local", ""),
                request.headers.get("x-csrf-token", ""),
            )
            if not secrets.compare_digest(cookie, csrf) or not secrets.compare_digest(
                token, csrf
            ):
                return JSONResponse(
                    {"detail": "CSRF validation failed"}, status_code=403
                )
        elif request.url.path.startswith("/api/") and not secrets.compare_digest(
            request.cookies.get("marketmind_local", ""), csrf
        ):
            return JSONResponse(
                {"detail": "Open the local application first"}, status_code=403
            )
        response = await call_next(request)
        response.headers.update(
            {
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
                "Referrer-Policy": "no-referrer",
                "X-Frame-Options": "DENY",
                "Content-Security-Policy": "default-src 'self'; script-src 'self'; style-src 'self'; style-src-attr 'unsafe-inline'; font-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
            }
        )
        return response

    @app.exception_handler(MarketMindError)
    @app.exception_handler(ValueError)
    async def value_error(request, error):
        return JSONResponse({"detail": redact(str(error))[:600]}, status_code=409)

    @app.exception_handler(PlanFailure)
    async def plan_error(request, error):
        service.gate.fail(error)
        return JSONResponse({"detail": str(error.kind)}, status_code=409)

    @app.exception_handler(Exception)
    async def safe_error(request, error):
        return JSONResponse(
            {
                "detail": "Operation failed. Saved work is preserved; inspect state before retrying."
            },
            status_code=409,
        )

    @app.get("/", response_class=HTMLResponse)
    @app.get("/round/{number}/{target}", response_class=HTMLResponse)
    async def page(
        request: Request, number: int | None = None, target: str = "control"
    ):
        html = templates.get_template("app.html").render(
            csrf=csrf, warning=CREDIT_WARNING, usage_url=USAGE_URL
        )
        response = HTMLResponse(html)
        response.set_cookie("marketmind_local", csrf, httponly=True, samesite="strict")
        return response

    @app.get("/health")
    async def health():
        return {"application": "marketmind-orchestrator", "ready": True}

    @app.post("/api/round/{number}/{qid}/research/start")
    async def initial_research(number: int, qid: str):
        run = service.initial_research(number, qid)
        # Retry/interrupted attempts require the existing explicit Retry control.
        if run["status"] == "PENDING":
            service.launch(run["id"])
        return run

    @app.get("/api/state")
    async def state():
        repository = service.repository.snapshot()
        available, blocked = [], []
        total = service.repository.read_document("config/competition.yaml").data[
            "rounds"
        ]["total"]
        for number in range(1, total + 1):
            try:
                if service.repository.read_artifact(
                    f"data/round_{number:02d}/questions.yaml"
                ).exists:
                    available.append(number)
            except Exception:
                blocked.append(f"Round {number} could not be inspected")
        rounds = service.store.get("rounds") or []
        account = service.oauth.account
        return dict(
            repository=repository.model_dump(mode="json"),
            available_rounds=available,
            rounds=rounds,
            account={k: account.get(k) for k in ("email", "connected", "scopes")}
            if account
            else None,
            usage=service.gate.state,
            review_lock=service.store.get("review_lock"),
            blocks=blocked,
            model=service.store.get("selected_model") or service.settings.agent_model,
            supervisor_model=service.store.get("supervisor_model"),
            research_effort=service.store.get("research_effort"),
            supervisor_effort=service.store.get("supervisor_effort"),
            warning=CREDIT_WARNING,
        )

    @app.get("/api/round/{number}")
    async def round_state(number: int):
        from marketmind_orchestrator.monitoring.service import ingest_updates

        await ingest_updates(service, service.monitoring)
        snapshot = service.workflow.get_snapshot(number)
        triage = service.store.get(f"triage:{number}")
        plan = service.core.get_plan(number)
        scopes = {}
        for action in plan.actions:
            if action.action_kind == K.RUN_IMPLEMENTATION:
                try:
                    scopes[action.question_id] = review.scope_status(service, action)
                except Exception as error:
                    scopes[action.question_id] = {
                        "error": redact(str(error))[:600]
                        if isinstance(error, (ValueError, MarketMindError))
                        else "Implementation setup needs inspection"
                    }
        return dict(
            completion=completion.get(service, number),
            cycle=cycle.get(service, number),
            supervisor=await asyncio.to_thread(supervisor.dashboard, service, number),
            implementation_scopes=scopes,
            triage_output=service.store.load_snapshot(triage)["output"]
            if triage
            else None,
            workflow=snapshot.model_dump(mode="json"),
            plan=asdict(plan),
            runs=service.store.runs(number),
            implementations=[
                r.model_dump(mode="json") for r in service.executor.jobs.records(number)
            ],
            triage=service.store.get(f"triage:{number}"),
            allocation=allocation.proposal(service, number),
        )

    @app.get("/api/round/{number}/{target}/history")
    async def history(number: int, target: str):
        if target not in (
            "control",
            "allocation",
            *service.workflow.get_round(number).required_question_ids,
        ):
            raise ValueError("Unknown conversation")
        return dict(
            items=service.store.history(session_id(number, target)),
            context=await asyncio.to_thread(service.context, number, target),
        )

    @app.get("/api/round/{number}/monitoring/status")
    async def monitoring_status(number: int):
        return service.monitoring.summary(number)

    @app.get("/api/round/{number}/monitoring/preview")
    async def monitoring_preview(number: int):
        return service.monitoring.preview(number)

    @app.post("/api/round/{number}/monitoring/{operation}")
    async def monitoring_control(number: int, operation: str, request: Request):
        body = await request.json()
        if body.get("confirmed") is not True:
            raise ValueError("Explicit monitoring confirmation required")
        if operation == "enable":
            service.monitoring.activate(number, body["config_version"])
            return {"enabled": True}
        if operation == "pause":
            service.monitoring.pause(number)
            return {"enabled": False}
        if operation == "sync":
            service.monitoring.sync()
            from marketmind_orchestrator.monitoring.service import ingest_updates

            await ingest_updates(service, service.monitoring)
            return {"synchronized": True}
        if operation == "retry":
            return {"reviewed": await service.monitoring.retry_ai(number)}
        if operation in {"now", "reconcile"}:
            jobs = service.monitoring.manual(
                number,
                body.get("question_id"),
                event_id=body["event_id"],
                prelock=operation == "reconcile",
            )

            async def run_manual():
                await service.monitoring.tick()

            identity = "monitoring:" + body["event_id"]
            if identity not in service.tasks or service.tasks[identity].done():
                task = asyncio.create_task(run_manual())
                service.tasks[identity] = task
                task.add_done_callback(
                    lambda t: t.exception() if not t.cancelled() else None
                )
            return {"jobs": jobs}
        raise ValueError("Unknown monitoring control")

    @app.post("/api/auth/start")
    async def auth_start(request: Request):
        body = await request.json()
        try:
            url = await service.oauth.begin(
                origin + "/auth/callback",
                enable_plan=bool(body.get("enable_plan")),
                new_account=bool(body.get("new_account")),
            )
        except Exception:
            raise HTTPException(
                409,
                "ChatGPT sign-in could not start. Check network and secure Keychain availability.",
            ) from None
        return {"url": url}

    @app.get("/auth/callback")
    async def auth_callback(request: Request):
        try:
            if any(
                len(request.query_params.getlist(k)) != 1 for k in request.query_params
            ):
                raise ValueError("Duplicate callback parameters")
            await service.oauth.callback(dict(request.query_params))
        except Exception:
            return HTMLResponse(
                '<p>ChatGPT sign-in was not completed. Return to MarketMind and try again.</p><a href="/">Return to MarketMind</a>',
                status_code=400,
            )
        return RedirectResponse("/", status_code=303)

    @app.post("/api/auth/sign-out")
    async def sign_out():
        for key, task in service.tasks.items():
            if not key.startswith("implementation:") and not task.done():
                task.cancel()
        await service.oauth.sign_out()
        return {
            "message": "Signed out locally. Work is saved. Remote revocation was not requested."
        }

    @app.get("/api/models")
    async def models():
        catalog = await service.runtime.models()
        defaults(service.store, catalog)
        return {
            "models": catalog,
            "selected_model": service.store.get("selected_model"),
            "supervisor_model": service.store.get("supervisor_model"),
        }

    @app.post("/api/model")
    async def model(request: Request):
        body = await request.json()
        catalog = await service.runtime.models()
        if body["model"] not in {m["slug"] for m in catalog}:
            raise ValueError("Model is not available to this ChatGPT account")
        role = body.get("role", "research")
        if role not in {"research", "supervisor"}:
            raise ValueError("Unknown model role")
        entry = next(m for m in catalog if m["slug"] == body["model"])
        effort = body.get("effort")
        if effort is not None and effort not in efforts(entry):
            raise ValueError("Reasoning effort is not exposed by this model catalog")
        service.store.put(
            "supervisor_model" if role == "supervisor" else "selected_model",
            body["model"],
        )
        service.store.put(
            "supervisor_effort" if role == "supervisor" else "research_effort", effort
        )
        return {"model": body["model"], "effort": effort, "applies_to": "NEW_RUNS_ONLY"}

    @app.post("/api/round/{number}/orchestrator/start")
    async def orchestrator_start(number: int, request: Request):
        body = await request.json()
        return await cycle.start(service, number, body["event_id"])

    @app.post("/api/round/{number}/orchestrator/implement")
    async def orchestrator_implement(number: int, request: Request):
        body = await request.json()
        if body.get("confirmed") is not True:
            raise ValueError("Implementation phase go-ahead required")
        return await cycle.implement(
            service, number, body["package_version"], body["event_id"]
        )

    @app.post("/api/round/{number}/orchestrator/finalize")
    async def orchestrator_finalize(number: int, request: Request):
        body = await request.json()
        if body.get("confirmed") is not True:
            raise ValueError("Exact final-package approval required")
        async with service.control_lock:
            return cycle.finalize(
                service, number, body["preview_version"], body["event_id"]
            )

    @app.get("/api/round/{number}/orchestrator/package")
    async def orchestrator_package(number: int):
        state = cycle.get(service, number) or {}
        token = (
            state.get("final_package")
            or state.get("submission_preview")
            or state.get("package_version")
        )
        return {
            "version": token,
            "snapshot": service.store.load_snapshot(token) if token else None,
        }

    @app.post("/api/round/{number}/supervisor/review")
    async def supervisor_review(number: int, request: Request):
        body = await request.json()
        return await supervisor.start(service, number, body["event_id"])

    @app.post("/api/round/{number}/supervisor/follow-ups")
    async def supervisor_follow_ups(number: int, request: Request):
        body = await request.json()
        runs = await supervisor.follow_ups(service, number, body["run_id"])
        dashboard = supervisor.dashboard(service, number)
        return {
            "runs": runs,
            "skipped": [
                dict(question_id=q["question_id"], reason=q["follow_up_block_reason"])
                for q in dashboard["questions"]
                if q.get("follow_up_block_reason") and not q.get("execution")
            ],
        }

    @app.get("/api/run/{run_id}/audit")
    async def run_audit(run_id: str):
        run = service.store.run(run_id)
        request = service.store.request(run_id)
        candidates = []
        if request.get("kind") == "supervisor":
            for entry in service.store.snapshot_versions(run["round_number"]):
                if entry["kind"] == "supervisor-candidate":
                    candidate = service.store.load_snapshot(entry["version"])
                    if candidate["run_id"] == run_id:
                        candidates.append(
                            dict(version=entry["version"], snapshot=candidate)
                        )
        return dict(
            candidates=candidates,
            run=run,
            request=request,
            audit=service.store.audit(run_id),
            input_snapshot=service.store.load_snapshot(request["snapshot_id"])
            if request.get("snapshot_id")
            else None,
            output=service.store.load_snapshot(run["output_version"])
            if run["output_version"]
            else None,
        )

    @app.post("/api/round/{number}/initialize")
    async def initialize(number: int):
        return service.initialize(number).model_dump(mode="json")

    @app.post("/api/round/{number}/start")
    async def start(number: int):
        return asdict(await service.dispatch(number, start_triage=True))

    @app.post("/api/round/{number}/{target}/chat")
    async def chat(number: int, target: str, request: Request):
        body = await request.json()
        run = service.chat(number, target, body["message"], event_id=body["event_id"])
        service.launch(run["id"])
        return run

    @app.post("/api/run/{run_id}/retry")
    async def retry(run_id: str):
        await service.retry(run_id)
        return service.store.run(run_id)

    @app.post("/api/run/{run_id}/dismiss")
    async def dismiss(run_id: str):
        service.dismiss(run_id)
        return service.store.run(run_id)

    @app.post("/api/run/{run_id}/cancel")
    async def cancel(run_id: str):
        task = service.tasks.get(run_id)
        if task and not task.done():
            task.cancel()
        return {"status": "interrupt requested"}

    @app.get("/api/run/{run_id}/events")
    async def events(run_id: str):
        service.store.run(run_id)  # Validate ID before constructing a path.

        async def stream():
            cursor, last_attempt = 0, None
            while True:
                attempt = service.store.get("attempt:" + run_id) or 1
                if attempt != last_attempt:
                    cursor, last_attempt = 0, attempt
                path = (
                    service.store.root
                    / "agent_runs"
                    / run_id
                    / f"attempt-{attempt}.json"
                )
                visible = json.loads(path.read_text()) if path.exists() else []
                for event in visible[cursor:]:
                    yield "data: " + json.dumps(event) + "\n\n"
                cursor = len(visible)
                run = service.store.run(run_id)
                if run["status"] not in {"PENDING", "RUNNING"}:
                    yield (
                        "data: "
                        + json.dumps({"type": "status", "status": run["status"]})
                        + "\n\n"
                    )
                    break
                await asyncio.sleep(0.2)

        return StreamingResponse(stream(), media_type="text/event-stream")

    @app.post("/api/round/{number}/{qid}/research/review")
    async def research_review(number: int, qid: str):
        return service.review_research(number, qid)

    @app.post("/api/round/{number}/{qid}/research/approve")
    async def research_approve(number: int, qid: str, request: Request):
        body = await request.json()
        if body.get("confirmed") is not True:
            raise ValueError("Explicit confirmation is required")
        await service.approve_research(
            number,
            qid,
            token=body["version"],
            revision=body["revision"],
            event_id=body["event_id"],
        )
        return {"status": "research approved"}

    @app.post("/api/round/{number}/{qid}/research/reopen")
    async def research_reopen(number: int, qid: str, request: Request):
        body = await request.json()
        q = service.workflow.get_question(number, qid)
        if q.state == Q.AWAITING_IMPLEMENTATION_REVIEW:
            await review.reject_implementation(
                service,
                number,
                qid,
                revision=body["revision"],
                token=body["version"],
                reason=body["reason"],
                event_id=body["event_id"],
                reopen=True,
            )
        else:
            service.workflow.invalidate_research(
                number,
                qid,
                body["reason"],
                event_id=body["event_id"],
                expected_revision=body["revision"],
            )
            await service.dispatch(number)
        return {"status": "research reopened"}

    @app.get("/api/round/{number}/{qid}/scope")
    async def scope(number: int, qid: str):
        action = next(
            a
            for a in service.core.get_plan(number).actions
            if a.action_kind == K.RUN_IMPLEMENTATION and a.question_id == qid
        )
        token, handoff, context, paths, safe = review.scope_proposal(service, action)
        return dict(
            action=asdict(action),
            paths=paths,
            auto_authorizable=safe,
            head=context.snapshot.head_sha,
            **review.scope_status(service, action),
        )

    @app.post("/api/round/{number}/{qid}/scope")
    async def scope_authorize(number: int, qid: str, request: Request):
        body = await request.json()
        if body.get("confirmed") is not True:
            raise ValueError("Explicit scope confirmation required")
        action = TypeAdapter(OrchestrationAction).validate_python(body["action"])
        if (
            action not in service.core.get_plan(number).actions
            or action.question_id != qid
        ):
            raise ValueError("Scope action is stale")
        if not body.get("head"):
            raise ValueError("Scope preview repository HEAD is required")
        review.authorize_scope(
            service, action, body["paths"], expected_head=body["head"]
        )
        await service.dispatch(number)
        return {"status": "scope authorized"}

    @app.post("/api/implementation/recover")
    async def recover_implementation(request: Request):
        body = await request.json()
        if body.get("confirmed") is not True:
            raise ValueError("Explicit recovery confirmation required")
        await review.recover_implementation(service)
        return {"status": "interrupted execution inspected"}

    @app.post("/api/round/{number}/{qid}/implementation/retry")
    async def implementation_retry(number: int, qid: str):
        await review.retry_implementation(service, number, qid)
        return {"status": "implementation retry requested"}

    @app.post("/api/round/{number}/{qid}/implementation/{decision}")
    async def implementation_review(
        number: int, qid: str, decision: str, request: Request
    ):
        body = await request.json()
        if body.get("confirmed") is not True:
            raise ValueError("Explicit implementation review confirmation required")
        args = dict(
            revision=body["revision"], token=body["version"], event_id=body["event_id"]
        )
        if decision == "approve":
            await review.approve_implementation(
                service, number, qid, **args, push=bool(body.get("push"))
            )
        elif decision in {"revision", "reopen"}:
            await review.reject_implementation(
                service,
                number,
                qid,
                **args,
                reason=body["reason"],
                reopen=decision == "reopen",
            )
        else:
            raise ValueError("Unknown implementation decision")
        return {"status": decision}

    @app.post("/api/round/{number}/allocation/{decision}")
    async def allocation_review(number: int, decision: str, request: Request):
        body = await request.json()
        if body.get("confirmed") is not True:
            raise ValueError("Explicit allocation confirmation required")
        if decision == "approve":
            allocation.approve(
                service,
                number,
                token=body["version"],
                revision=body["revision"],
                event_id=body["event_id"],
            )
        elif decision == "revise":
            await allocation.revise(
                service,
                number,
                revision=body["revision"],
                reason=body["reason"],
                event_id=body["event_id"],
            )
        else:
            raise ValueError("Unknown allocation decision")
        return {"status": decision}

    @app.get("/api/round/{number}/submission-sheet")
    async def sheet(number: int):
        from marketmind_orchestrator.monitoring.service import ingest_updates

        await ingest_updates(service, service.monitoring)
        return allocation.submission_sheet(service, number)

    return app
