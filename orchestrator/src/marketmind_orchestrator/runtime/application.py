"""Application services. Workflow/Core own all process and approval decisions."""

import asyncio
from dataclasses import asdict
import fcntl
from pathlib import Path
from uuid import uuid4
from marketmind_orchestrator.auth.oauth import OAuthService
from marketmind_orchestrator.auth.plan_usage import PlanUsageGate
from marketmind_orchestrator.forecast_repository import GitForecastRepository
from marketmind_orchestrator.orchestrator.runner import CoreOrchestrator
from marketmind_orchestrator.workflow.service import WorkflowService
from marketmind_orchestrator.workflow.states import QuestionWorkflowState as Q
from marketmind_orchestrator.agents.common import AgentRole as Role
from .store import LocalStore, session_id, now
from .agents import AgentRuntime
from .snapshots import research_snapshot, resolve_research


class Application:
    def __init__(
        self,
        settings,
        *,
        repository=None,
        store=None,
        oauth=None,
        runtime=None,
        executor=None,
    ):
        self.settings = settings
        self.repository = repository or GitForecastRepository.from_settings(settings)
        root = settings.state_db.parent / "app"
        if root.resolve().is_relative_to(self.repository.root) or (
            settings.session_db
            and settings.session_db.resolve().is_relative_to(self.repository.root)
        ):
            raise ValueError("Application state must be outside forecasting repository")
        self.store = store or LocalStore(root, session_db=settings.session_db)
        self.store.default_model = settings.agent_model
        self.workflow = WorkflowService(settings)
        self.core = CoreOrchestrator(self.workflow)
        self.skills_root = settings.app_root / "skills"
        self.oauth = oauth or OAuthService(self.store)
        self.gate = PlanUsageGate(self.store)
        self.runtime = runtime or AgentRuntime(
            self.oauth,
            self.repository,
            self.skills_root,
            model=settings.agent_model,
            gate=self.gate,
        )
        if executor is None:
            from marketmind_orchestrator.model_implementation.executor import (
                CodexImplementationExecutor,
            )

            executor = CodexImplementationExecutor.from_settings(
                self.core, self.repository, settings
            )
            executor.cli.require_chatgpt_plan = True
        self.executor = executor
        self.executor.research_snapshot_resolver = lambda token, number, qid: (
            resolve_research(self, token, number, qid)
        )
        self.tasks = {}
        self.cycle_task = None
        self.dispatch_lock = asyncio.Lock()
        self.control_lock = asyncio.Lock()
        self.lease = None
        from marketmind_orchestrator.monitoring.storage import MonitoringStore
        from marketmind_orchestrator.monitoring.service import MonitoringService

        monitoring_root = (
            settings.monitoring_root or settings.state_db.parent / "monitoring"
        )
        if monitoring_root.resolve().is_relative_to(self.repository.root):
            raise ValueError("Monitoring state must be outside forecasting repository")
        self.monitoring = MonitoringService(
            self.repository,
            MonitoringStore(monitoring_root),
            self.runtime,
            self.gate,
            app=self,
        )

    def acquire(self):
        # One app worker per installation also serializes rotating OAuth tokens
        # across processes. Never run uvicorn workers/reload against this state.
        path = self.store.root / "app.lock"
        if path.is_symlink():
            raise ValueError("Invalid app lease path")
        self.lease = path.open("a+")
        path.chmod(0o600)
        try:
            fcntl.flock(self.lease.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            self.lease.close()
            self.lease = None
            raise RuntimeError(
                "MarketMind is already running with this state directory"
            ) from None
        self.store.recover()
        from .supervisor import recover

        recover(self)
        self.recover_accepted_results()
        # Interrupted publication is left for explicit inspection/recovery.
        # Never run Core WAIT actions automatically on startup.

    def recover_accepted_results(self):
        """Rebuild local pointers only for results already accepted by Workflow.

        This closes the crash window between the Workflow transaction and the
        local artifact index. It never advances a stage or calls a model.
        """
        for number in self.store.get("rounds") or []:
            snapshot = self.workflow.get_snapshot(number)
            round_record = snapshot.round_workflow
            for key, token in (
                (f"triage:{number}", round_record.triage_version),
                (f"allocation:{number}", round_record.allocation_version),
            ):
                if token and "-snapshot-v1:" in token:
                    self.store.load_snapshot(token)
                    self.store.put(key, token)
            events = {event.event_id for event in self.workflow.get_events(number)}
            artifacts = self.store.snapshot_versions(number)
            for run in self.store.runs(number):
                if (
                    run["session_id"]
                    or "agent:" + run["id"] + ":complete" not in events
                ):
                    continue
                request = self.store.request(run["id"]).get("execution_request")
                matches = [
                    entry
                    for entry in artifacts
                    if entry["kind"] in {"triage", "handoff", "allocation"}
                    and self.store.load_snapshot(entry["version"]).get("request")
                    == request
                ]
                if not matches:
                    raise ValueError(
                        "Accepted result artifact is missing; inspection required"
                    )
                entry = matches[-1]
                if entry["kind"] == "handoff":
                    question = self.workflow.get_question(number, run["target"])
                    if (
                        question.current_research_version
                        == request["action"]["research_version"]
                    ):
                        self.store.put(
                            f"handoff:{number}:{run['target']}", entry["version"]
                        )
                if run["status"] != "COMPLETED":
                    self.store.finish(
                        run["id"], "COMPLETED", output_version=entry["version"]
                    )

    async def close(self):
        if self.cycle_task:
            self.cycle_task.cancel()
            await asyncio.gather(self.cycle_task, return_exceptions=True)
        if self.monitoring.task:
            self.monitoring.task.cancel()
            await asyncio.gather(self.monitoring.task, return_exceptions=True)
        for task in list(self.tasks.values()):
            task.cancel()
        if self.tasks:
            await asyncio.gather(*self.tasks.values(), return_exceptions=True)
        if self.lease:
            self.lease.close()
            self.lease = None
        if hasattr(self.oauth.http, "aclose"):
            await self.oauth.http.aclose()

    def initialize(self, number):
        context = self.repository.get_round_context(number, allow_dirty=True)
        record = self.workflow.create_round(
            number, context.question_ids, event_id=f"app:initialize:{number}"
        )
        self.store.register(number, "control", Role.ROUND_DIRECTOR)
        self.store.register(number, "allocation", Role.ALLOCATION)
        for qid in context.question_ids:
            self.store.register(number, qid, Role.QUESTION_RESEARCH)
        rounds = self.store.get("rounds") or []
        self.store.put("rounds", sorted(set(rounds + [number])))
        return record

    def repository_version(self):
        from .version import application_version

        return application_version(self.settings.app_root)

    def context(self, number, target):
        if target.startswith("Q"):
            context = self.repository.get_question_context(
                number, target, allow_dirty=True
            )
            triage = self.store.get(f"triage:{number}")
            briefs = (
                self.store.load_snapshot(triage)["output"]["question_briefs"]
                if triage
                else []
            )
            brief = next((b for b in briefs if b["question_id"] == target), None)
            return dict(
                tool_context=context.model_dump(mode="json"),
                question_brief=brief,
                workflow=next(
                    (
                        q.model_dump(mode="json")
                        for q in self.workflow.get_snapshot(number).questions
                        if q.question_id == target
                    ),
                    None,
                ),
            )
        context = self.repository.get_round_context(number, allow_dirty=True)
        result = dict(
            round_context=context.model_dump(mode="json"),
            workflow=self.workflow.get_snapshot(number).model_dump(mode="json"),
        )
        if target == "allocation":
            result["questions"] = [
                self.repository.get_question_context(
                    number, q, allow_dirty=True
                ).model_dump(mode="json")
                for q in context.question_ids
            ]
            proposal = self.store.get(f"allocation:{number}")
            if proposal:
                result["previous_proposal"] = self.store.load_snapshot(proposal)
        return result

    def chat(self, number, target, message, *, event_id):
        if not isinstance(message, str) or not message.strip() or len(message) > 30_000:
            raise ValueError("Message must contain 1–30,000 characters")
        if target.startswith("Q"):
            q = self.workflow.get_question(number, target)
            if q.state == Q.NOT_STARTED:
                self.workflow.start_research(
                    number,
                    target,
                    event_id=event_id + ":research",
                    expected_revision=q.revision,
                )
            role = Role.QUESTION_RESEARCH
        elif target == "allocation":
            if not self.store.get(f"allocation:{number}"):
                raise ValueError(
                    "Allocation is locked until a structured proposal exists"
                )
            role = Role.ALLOCATION
        elif target == "control":
            role = Role.ROUND_DIRECTOR
        else:
            raise ValueError("Unknown conversation")
        sid = session_id(number, target)
        for existing in self.store.runs(number):
            if existing["action_id"] == "chat:" + event_id:
                request = self.store.request(existing["id"])
                if request["message"] != message or existing["session_id"] != sid:
                    raise ValueError("Conflicting chat action reuse")
                return existing
        payload = dict(message=message, context=self.context(number, target))
        run = self.store.reserve(
            action_id="chat:" + event_id,
            sid=sid,
            role=role,
            number=number,
            target=target,
            payload=payload,
        )
        self.store.append(
            sid,
            run["id"] + ":user",
            {
                "role": "user",
                "actor": "HUMAN_PARTICIPANT",
                "content": message,
                "provenance": {
                    "run_id": run["id"],
                    "created_at": run["created_at"],
                    "input_hash": run["fingerprint"],
                },
            },
        )
        return run

    def initial_research(self, number, qid):
        """Explicit initial pass; stable identity survives refresh and restart."""
        identity = f"initial-research:{number}:{qid}"
        for run in self.store.runs(number):
            if run["action_id"] == "chat:" + identity:
                return run
        q = self.workflow.get_question(number, qid)
        if q.state not in {Q.NOT_STARTED, Q.RESEARCHING}:
            raise ValueError(
                "Initial research requires completed triage and open research"
            )
        if self.store.history(session_id(number, qid)):
            raise ValueError(
                "Research discussion already exists; continue the discussion"
            )
        return self.chat(number, qid, INITIAL_RESEARCH_PROMPT, event_id=identity)

    def review_research(self, number, qid):
        q = self.workflow.get_question(number, qid)
        if q.state not in {Q.RESEARCHING, Q.AWAITING_RESEARCH_APPROVAL}:
            raise ValueError("Research must be open before reviewing a new snapshot")
        pending = [
            r
            for r in self.store.runs(number)
            if r["session_id"] == session_id(number, qid)
            and r["status"] != "COMPLETED"
            and r["status"] != "STALE_REJECTED"
        ]
        if pending:
            raise ValueError(
                "Finish or dismiss unanswered turns before approving research"
            )
        token = research_snapshot(self, number, qid)
        return dict(
            version=token, revision=q.revision, snapshot=self.store.load_snapshot(token)
        )

    async def approve_research(self, number, qid, *, token, revision, event_id):
        async with self.control_lock:
            q = self.workflow.get_question(number, qid)
            if q.revision != revision or research_snapshot(self, number, qid) != token:
                raise ValueError(
                    "Research preview is stale. Review the current snapshot."
                )
            if q.state == Q.RESEARCHING:
                q = self.workflow.mark_research_ready(
                    number,
                    qid,
                    token,
                    event_id=event_id + ":ready",
                    expected_revision=q.revision,
                )
            self.workflow.approve_research(
                number,
                qid,
                token,
                event_id=event_id + ":approve",
                expected_revision=q.revision,
            )
        await self.dispatch(number)

    async def dispatch(self, number, *, start_triage=False):
        from .dispatcher import dispatch

        return await dispatch(self, number, start_triage=start_triage)

    def launch(self, run_id, *, retry=False):
        from .runs import execute

        if run_id not in self.tasks or self.tasks[run_id].done():
            task = asyncio.create_task(execute(self, run_id, retry=retry))
            self.tasks[run_id] = task
            task.add_done_callback(
                lambda t: t.exception() if not t.cancelled() else None
            )

    async def retry(self, run_id):
        run = self.store.run(run_id)
        if run["status"] not in {
            "PENDING",
            "PAUSED_USAGE_LIMIT",
            "PAUSED_TEMPORARY",
            "INTERRUPTED",
            "FAILED",
        }:
            raise ValueError("Run is not retryable")
        self.gate.allow_manual_probe()
        self.launch(run_id, retry=True)

    def dismiss(self, run_id):
        run = self.store.run(run_id)
        if run["status"] in {"COMPLETED", "RUNNING"}:
            raise ValueError("Run cannot be dismissed")
        self.store.finish(run_id, "STALE_REJECTED")


INITIAL_RESEARCH_PROMPT = """Perform the initial full deep research pass for this question using its exact official definition, triage brief and canonical research skills. Research current primary sources and record publication/access dates and vintages. Separate facts, assumptions and judgments; establish base rates, assess external/professional forecasts and reliability, and market-implied evidence where relevant (distinguish pricing from physical probabilities). Evaluate model opportunities against credible simple baselines, arguments higher/lower, uncertainty, scenarios, catalysts and exact contest bands. For every question, including Q09, provide a substantive provisional forecast and distribution, including bullseye/partial/miss probabilities where supported, evidence weighting, limitations and next research needs. Do not invent missing mechanics or evidence. Election forecasts must use neutral evidence, explicit assumptions and uncertainty; do not engage in political advocacy or persuasion. Q09 does not require participant-authored numerical input. This is research discussion only: do not approve anything, write official forecasts/stakes, launch implementation or submit. Human research, implementation and allocation approvals remain required."""
