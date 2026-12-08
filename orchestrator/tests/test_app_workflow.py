"""Local lifecycle, persistent retry, human gates and scoped implementation review."""

import asyncio
from pathlib import Path
from uuid import uuid4
import pytest
from marketmind_orchestrator.config import Settings
from marketmind_orchestrator.runtime.application import Application
from marketmind_orchestrator.runtime.store import LocalStore, session_id
from marketmind_orchestrator.runtime.runs import execute
from marketmind_orchestrator.auth.credentials import MemoryCredentialStore
from marketmind_orchestrator.auth.oauth import OAuthService
from marketmind_orchestrator.auth.plan_usage import classify
from marketmind_orchestrator.agents.common import AgentRole as Role
from marketmind_orchestrator.agents.outputs import (
    RoundTriageOutput,
    QuestionBrief,
    ImplementationHandoffOutput,
    AllocationOutput,
)
from marketmind_orchestrator.workflow.states import (
    QuestionWorkflowState as Q,
    RoundWorkflowState as R,
)
from marketmind_orchestrator.runtime import review, allocation
from marketmind_orchestrator.orchestrator.actions import ActionKind as K
from marketmind_orchestrator.model_implementation.codex_cli import CodexCLI
from marketmind_orchestrator.model_implementation.schemas import (
    ImplementationValidationPlan,
    ValidationCommand,
)

ROOT = Path(__file__).resolve().parents[1]


class FakeRuntime:
    def __init__(self):
        self.calls = []
        self.fail = None
        self.handoff_ready = True
        self.paths = ()
        self.stale = None

    async def models(self):
        return [{"slug": "fixture-model", "visibility": "list"}]

    async def run(
        self,
        role,
        *,
        number,
        target=None,
        payload,
        history=(),
        discussion=False,
        emit=None,
        session=None,
    ):
        self.calls.append(
            dict(
                role=role,
                number=number,
                target=target,
                payload=payload,
                history=history,
                discussion=discussion,
            )
        )
        if emit:
            await emit({"type": "delta", "text": "visible partial"})
        if self.fail:
            raise self.fail
        if self.stale:
            self.stale()
        if discussion:
            output = "Completed research answer"
        elif role == Role.ROUND_DIRECTOR:
            output = RoundTriageOutput(
                round_number=number,
                question_briefs=[
                    QuestionBrief(
                        question_id=q,
                        title=q,
                        exact_target_summary="Official synthetic target",
                        provisional_methodology_class="HYBRID",
                        urgency="MEDIUM",
                        historical_data_feasibility="UNKNOWN",
                    )
                    for q in payload["round_context"]["question_ids"]
                ],
            ).model_dump(mode="json")
        elif role == Role.IMPLEMENTATION_HANDOFF:
            output = ImplementationHandoffOutput(
                round_number=number,
                question_id=target,
                readiness="READY" if self.handoff_ready else "NOT_READY",
                implementation_spec="Implement approved research evidence"
                if self.handoff_ready
                else None,
                blockers=[] if self.handoff_ready else ["Missing a key source"],
                proposed_paths=self.paths,
            ).model_dump(mode="json")
        else:
            output = AllocationOutput(
                round_number=number,
                readiness="FINAL_ALLOCATION_READY",
                recommended_allocation=[
                    dict(
                        question_id=q,
                        proposed_stake=500,
                        reasoning="Approved synthetic evidence",
                    )
                    for q in payload["round_context"]["question_ids"]
                ],
            ).model_dump(mode="json")
        return dict(
            output=output,
            items=[
                {
                    "role": "assistant",
                    "content": output
                    if isinstance(output, str)
                    else "Structured output",
                }
            ],
            skills={"fixture": "sha256:fixture"},
            usage={"total_tokens": 1},
        )


@pytest.fixture
def app_rig(forecast_repo, tmp_path, fake_codex, monkeypatch):
    from marketmind_orchestrator.model_implementation.jobs import ImplementationJobStore
    from marketmind_orchestrator.model_implementation.executor import (
        CodexImplementationExecutor,
    )
    from marketmind_orchestrator.workflow import WorkflowService
    from marketmind_orchestrator.orchestrator.runner import CoreOrchestrator

    settings = Settings(
        state_db=tmp_path / "state/workflow.sqlite3",
        forecasting_repo=forecast_repo.root,
        app_root=ROOT,
    )
    store = LocalStore(tmp_path / "state/app")
    oauth = OAuthService(store, credentials=MemoryCredentialStore())
    runtime = FakeRuntime()
    path = "data/round_01/research/q01_cpi.qmd"
    cli = CodexCLI(
        str(fake_codex(writes={path: "# Implemented CPI\n"})), timeout_seconds=5
    )
    executor = CodexImplementationExecutor(
        CoreOrchestrator(WorkflowService(settings)),
        forecast_repo,
        ImplementationJobStore(tmp_path / "state/jobs"),
        cli=cli,
    )
    app = Application(
        settings,
        repository=forecast_repo,
        store=store,
        oauth=oauth,
        runtime=runtime,
        executor=executor,
    )

    def validation(*args, **kwargs):
        import sys

        return ImplementationValidationPlan(
            commands=(
                ValidationCommand(
                    argv=(sys.executable, "-c", 'print("validated isolated source")')
                ),
            ),
            required_artifact_paths=kwargs.get("required_artifact_paths", ()),
        )

    monkeypatch.setattr(review, "marketmind_validation_plan", validation)
    return app


async def settle(app):
    for _ in range(12):
        live = [t for t in app.tasks.values() if not t.done()]
        if not live:
            return
        await asyncio.gather(*live)
    raise AssertionError("Dispatcher did not settle")


async def activate(app):
    app.initialize(1)
    await app.dispatch(1, start_triage=True)
    await settle(app)
    assert app.workflow.get_round(1).state == R.QUESTIONS_ACTIVE


async def research_and_approve(app, qid="Q01"):
    run = app.chat(1, qid, "Investigate the evidence", event_id=str(uuid4()))
    await execute(app, run["id"])
    preview = app.review_research(1, qid)
    await app.approve_research(
        1,
        qid,
        token=preview["version"],
        revision=preview["revision"],
        event_id=str(uuid4()),
    )
    await settle(app)
    return preview


def test_initialize_and_triage_deduplicate(app_rig):
    app = app_rig

    async def scenario():
        app.initialize(1)
        app.initialize(1)
        assert app.workflow.get_round(1).required_question_ids == ("Q01", "Q02")
        await asyncio.gather(
            app.dispatch(1, start_triage=True), app.dispatch(1, start_triage=True)
        )
        await settle(app)
        assert len(app.runtime.calls) == 1
        assert app.workflow.get_round(1).state == R.QUESTIONS_ACTIVE
        assert app.store.history(session_id(1, "control")) == []

    asyncio.run(scenario())


def test_question_limit_restart_retry_preserves_one_user_turn(app_rig):
    app = app_rig

    async def scenario():
        await activate(app)
        app.runtime.fail = classify("subscription_sharing_usage_limit_exceeded")
        run = app.chat(1, "Q01", "Why consensus?", event_id="one-message")
        revision = app.workflow.get_question(1, "Q01").revision
        await execute(app, run["id"])
        assert app.store.run(run["id"])["status"] == "PAUSED_USAGE_LIMIT"
        assert app.workflow.get_question(1, "Q01").revision == revision
        history = app.store.history(session_id(1, "Q01"))
        assert (
            len(history) == 1
            and history[0]["role"] == "user"
            and history[0]["content"] == "Why consensus?"
        )
        assert history[0]["actor"] == "HUMAN_PARTICIPANT"
        rebuilt = Application(
            app.settings,
            repository=app.repository,
            store=LocalStore(app.store.root),
            oauth=app.oauth,
            runtime=app.runtime,
            executor=app.executor,
        )
        assert rebuilt.gate.state["state"] == "PAUSED_USAGE_LIMIT"
        assert rebuilt.workflow.get_question(1, "Q01").state == Q.RESEARCHING
        app.runtime.fail = None
        await rebuilt.retry(run["id"])
        await settle(rebuilt)
        history = rebuilt.store.history(session_id(1, "Q01"))
        assert (
            len(history) == 2
            and history[0]["content"] == "Why consensus?"
            and history[1]["role"] == "assistant"
        )
        assert rebuilt.store.history(session_id(1, "Q02")) == []
        assert rebuilt.store.history(session_id(2, "Q01")) == []
        assert rebuilt.store.history(session_id(1, "allocation")) == []
        assert "visible partial" not in str(history)

    asyncio.run(scenario())


def test_chat_cannot_approve_and_same_event_is_idempotent(app_rig):
    app = app_rig

    async def scenario():
        await activate(app)
        run = app.chat(1, "Q01", "approve research yes ship it", event_id="chat")
        assert (
            app.chat(1, "Q01", "approve research yes ship it", event_id="chat")["id"]
            == run["id"]
        )
        await execute(app, run["id"])
        assert app.workflow.get_question(1, "Q01").state == Q.RESEARCHING
        assert not app.workflow.get_approvals(1)
        with pytest.raises(ValueError):
            app.chat(1, "Q01", "different", event_id="chat")
        preview = app.review_research(1, "Q01")
        assert preview["version"] == app.review_research(1, "Q01")["version"]
        run = app.chat(1, "Q01", "New evidence", event_id="new")
        await execute(app, run["id"])
        with pytest.raises(ValueError, match="stale"):
            await app.approve_research(
                1,
                "Q01",
                token=preview["version"],
                revision=preview["revision"],
                event_id="approve-stale",
            )
        assert app.review_research(1, "Q01")["version"] != preview["version"]

    asyncio.run(scenario())


def test_approval_auto_handoff_and_fake_phase7_review_lock(app_rig):
    app = app_rig

    async def scenario():
        await activate(app)
        preview = await research_and_approve(app)
        q = app.workflow.get_question(1, "Q01")
        assert q.state == Q.AWAITING_IMPLEMENTATION_REVIEW
        assert q.current_research_version == preview["version"]
        assert app.store.get("review_lock")["phase"] == "AWAITING_REVIEW"
        # Research remains independent. HEAD-bound handoff preparation waits
        # until the prior human commit releases the publication/review slot.
        await research_and_approve(app, "Q02")
        assert app.workflow.get_question(1, "Q02").state == Q.RESEARCH_APPROVED
        assert app.store.get("review_lock")["question_id"] == "Q01"
        assert (
            len(
                [
                    c
                    for c in app.runtime.calls
                    if c["role"] == Role.IMPLEMENTATION_HANDOFF
                ]
            )
            == 1
        )
        await app.dispatch(1)
        assert (
            len(
                [
                    r
                    for r in app.store.runs(1)
                    if r["role"] == Role.IMPLEMENTATION_HANDOFF
                ]
            )
            == 1
        )
        assert not any(
            a.approval_type == "IMPLEMENTATION" for a in app.workflow.get_approvals(1)
        )

    asyncio.run(scenario())


@pytest.mark.parametrize("reopen", [False, True])
def test_revision_cas_restore_and_correct_workflow(app_rig, reopen):
    app = app_rig

    async def scenario():
        await activate(app)
        original = app.repository.read_text("data/round_01/research/q01_cpi.qmd")
        await research_and_approve(app)
        q = app.workflow.get_question(1, "Q01")
        # Block automatic next implementation to inspect restored state.
        original_dispatch = app.dispatch

        async def no_dispatch(*args, **kwargs):
            pass

        app.dispatch = no_dispatch
        await review.reject_implementation(
            app,
            1,
            "Q01",
            revision=q.revision,
            token=q.current_implementation_version,
            reason="Review found a technical problem",
            event_id="revision",
            reopen=reopen,
        )
        assert (
            app.repository.read_text("data/round_01/research/q01_cpi.qmd") == original
        )
        assert (
            app.repository.snapshot().is_clean and app.store.get("review_lock") is None
        )
        assert app.workflow.get_question(1, "Q01").state == (
            Q.RESEARCHING if reopen else Q.READY_FOR_IMPLEMENTATION
        )

    asyncio.run(scenario())


def test_revision_preserves_external_changes(app_rig):
    app = app_rig

    async def scenario():
        await activate(app)
        await research_and_approve(app)
        q = app.workflow.get_question(1, "Q01")
        path = app.repository.root / "data/round_01/research/q01_cpi.qmd"
        path.write_text("External newer change")
        with pytest.raises(ValueError, match="changed"):
            await review.reject_implementation(
                app,
                1,
                "Q01",
                revision=q.revision,
                token=q.current_implementation_version,
                reason="revision",
                event_id="revision",
            )
        assert (
            path.read_text() == "External newer change"
            and app.workflow.get_question(1, "Q01").state
            == Q.AWAITING_IMPLEMENTATION_REVIEW
        )

    asyncio.run(scenario())


def test_handoff_not_ready_reopens_without_codex(app_rig):
    app = app_rig
    app.runtime.handoff_ready = False

    async def scenario():
        await activate(app)
        await research_and_approve(app)
        assert app.workflow.get_question(1, "Q01").state == Q.RESEARCHING
        assert app.store.get("review_lock") is None
        assert app.repository.snapshot().is_clean

    asyncio.run(scenario())


def test_shared_scope_requires_human_permission(app_rig):
    app = app_rig
    app.runtime.paths = ("data/round_01/research/q01_cpi.qmd", "docs/methodology.md")

    async def scenario():
        await activate(app)
        await research_and_approve(app)
        q = app.workflow.get_question(1, "Q01")
        assert q.state == Q.READY_FOR_IMPLEMENTATION
        action = next(
            a
            for a in app.core.get_plan(1).actions
            if a.action_kind == K.RUN_IMPLEMENTATION and a.question_id == "Q01"
        )
        token, handoff, context, paths, safe = review.scope_proposal(app, action)
        assert not safe and app.store.get("review_lock") is None
        assert review.scope_status(app, action) == dict(
            requires_authorization=True, additional_paths=["docs/methodology.md"]
        )
        with pytest.raises(ValueError):
            review.authorize_scope(app, action, ["*"])
        with pytest.raises(ValueError, match="HEAD is stale"):
            review.authorize_scope(
                app, action, paths, expected_head="outdated-preview-head"
            )
        assert app.store.get("scope:" + action.action_id) is None
        review.authorize_scope(
            app, action, paths, expected_head=context.snapshot.head_sha
        )
        assert not review.scope_status(app, action)["requires_authorization"]
        await app.dispatch(1)
        await settle(app)
        assert (
            app.workflow.get_question(1, "Q01").state
            == Q.AWAITING_IMPLEMENTATION_REVIEW
        )

    asyncio.run(scenario())


def test_impl_approval_commits_and_all_ready_auto_allocates(app_rig):
    app = app_rig

    async def scenario():
        await activate(app)
        await research_and_approve(app)
        q = app.workflow.get_question(1, "Q01")
        await review.approve_implementation(
            app,
            1,
            "Q01",
            revision=q.revision,
            token=q.current_implementation_version,
            event_id="approve-impl",
        )
        assert app.workflow.get_question(1, "Q01").state == Q.READY_FOR_ALLOCATION
        assert app.repository.snapshot().is_clean
        # Exercise the second question's fan-in through public workflow commands.
        w = app.workflow
        w.start_research(1, "Q02", event_id="q2:r")
        w.mark_research_ready(1, "Q02", "r2", event_id="q2:ready")
        w.approve_research(1, "Q02", "r2", event_id="q2:approve")
        w.start_handoff(1, "Q02", event_id="q2:h")
        w.mark_handoff_ready(1, "Q02", event_id="q2:hr")
        w.start_implementation(1, "Q02", event_id="q2:i")
        w.complete_implementation(1, "Q02", "i2", event_id="q2:ic")
        w.approve_implementation(1, "Q02", "i2", event_id="q2:ia")
        await app.dispatch(1)
        await settle(app)
        assert w.get_round(1).state == R.AWAITING_ALLOCATION_APPROVAL
        p = allocation.proposal(app, 1)
        assert p
        r = w.get_round(1)
        external = app.repository.root / "README.md"
        baseline = external.read_text()
        external.write_text(baseline + "\nExternal update after proposal\n")
        from marketmind_orchestrator.forecast_repository.errors import (
            RepositoryConflictError,
        )

        with pytest.raises(RepositoryConflictError, match="dirty"):
            allocation.approve(
                app,
                1,
                token=p["version"],
                revision=r.revision,
                event_id="allocation:stale",
            )
        assert w.get_round(1).state == R.AWAITING_ALLOCATION_APPROVAL
        external.write_text(baseline)
        allocation.approve(
            app,
            1,
            token=p["version"],
            revision=r.revision,
            event_id="allocation:approved",
        )
        assert w.get_round(1).state == R.ALLOCATION_APPROVED
        chat = app.chat(1, "allocation", "Why these stakes?", event_id="allocchat")
        await execute(app, chat["id"])
        assert allocation.proposal(app, 1) == p
        r = w.get_round(1)
        await allocation.revise(
            app,
            1,
            revision=r.revision,
            reason="Review downside case",
            event_id="allocation:revise",
        )
        await settle(app)
        assert allocation.proposal(app, 1)["version"] != p["version"]
        assert app.store.load_snapshot(p["version"])

    asyncio.run(scenario())


@pytest.mark.parametrize("stage", ["triage", "handoff"])
def test_structured_limit_restart_requires_explicit_retry(app_rig, stage):
    app = app_rig

    async def scenario():
        if stage == "triage":
            app.initialize(1)
            app.runtime.fail = classify("subscription_sharing_usage_limit_exceeded")
            await app.dispatch(1, start_triage=True)
            await settle(app)
            expected = R.TRIAGE_IN_PROGRESS
            assert app.workflow.get_round(1).state == expected
        else:
            await activate(app)
            run = app.chat(1, "Q01", "Research evidence", event_id="r")
            await execute(app, run["id"])
            p = app.review_research(1, "Q01")
            app.runtime.fail = classify("subscription_sharing_usage_limit_exceeded")
            await app.approve_research(
                1, "Q01", token=p["version"], revision=p["revision"], event_id="approve"
            )
            await settle(app)
            assert app.workflow.get_question(1, "Q01").state == Q.HANDOFF_IN_PROGRESS
            assert app.store.get("review_lock") is None
        run = next(
            r
            for r in reversed(app.store.runs(1))
            if r["status"] == "PAUSED_USAGE_LIMIT"
        )
        rebuilt = Application(
            app.settings,
            repository=app.repository,
            store=LocalStore(app.store.root),
            oauth=app.oauth,
            runtime=app.runtime,
            executor=app.executor,
        )
        before = len(app.runtime.calls)
        await rebuilt.dispatch(1, start_triage=True)
        assert len(app.runtime.calls) == before
        app.runtime.fail = None
        await rebuilt.retry(run["id"])
        await settle(rebuilt)
        assert rebuilt.store.run(run["id"])["status"] == "COMPLETED"
        assert (
            len(
                [r for r in rebuilt.store.runs(1) if r["action_id"] == run["action_id"]]
            )
            == 1
        )

    asyncio.run(scenario())


def test_crash_run_recovery_and_single_app_lease(app_rig):
    app = app_rig
    run = app.store.reserve(
        sid="round:01:q01",
        role=Role.QUESTION_RESEARCH,
        number=1,
        target="Q01",
        payload={"message": "Unanswered turn"},
    )
    app.store.claim(run["id"])
    app.acquire()
    assert app.store.run(run["id"])["status"] == "INTERRUPTED"
    second = Application(
        app.settings,
        repository=app.repository,
        store=LocalStore(app.store.root),
        oauth=app.oauth,
        runtime=app.runtime,
        executor=app.executor,
    )
    with pytest.raises(RuntimeError, match="already running"):
        second.acquire()
    asyncio.run(app.close())


def test_uncommitted_context_change_rejects_structured_result(app_rig):
    app = app_rig
    original_head = app.repository.snapshot().head_sha

    def change():
        path = app.repository.root / "data/round_01/questions.yaml"
        path.write_text(path.read_text() + "\n# external change during analysis\n")

    app.runtime.stale = change

    async def scenario():
        app.initialize(1)
        await app.dispatch(1, start_triage=True)
        await settle(app)
        assert app.store.runs(1)[0]["status"] == "STALE_REJECTED"
        assert app.workflow.get_round(1).triage_version is None
        assert app.repository.snapshot().head_sha == original_head

    asyncio.run(scenario())


def test_restart_rebuilds_accepted_result_pointer_without_inference(app_rig):
    app = app_rig
    asyncio.run(activate(app))
    run = app.store.runs(1)[0]
    token = run["output_version"]
    calls = len(app.runtime.calls)
    app.store.put("triage:1", None)
    app.store.finish(run["id"], "RUNNING")
    rebuilt = Application(
        app.settings,
        repository=app.repository,
        store=LocalStore(app.store.root),
        oauth=app.oauth,
        runtime=app.runtime,
        executor=app.executor,
    )
    rebuilt.acquire()
    try:
        assert rebuilt.store.get("triage:1") == token
        assert rebuilt.store.run(run["id"])["status"] == "COMPLETED"
        assert len(app.runtime.calls) == calls
    finally:
        asyncio.run(rebuilt.close())


def test_handoff_receives_exact_human_approval_and_workflow_intent(app_rig):
    app = app_rig
    intent = (
        "Synthetic workflow smoke only: append a note to the Q01 QMD; "
        "preserve placeholders; existing test tests/test_synthetic.py. "
        "No substantive forecasting or official numerical writes."
    )

    async def scenario():
        await activate(app)
        run = app.chat(1, "Q01", intent, event_id="synthetic-intent")
        await execute(app, run["id"])
        preview = app.review_research(1, "Q01")
        await app.approve_research(
            1,
            "Q01",
            token=preview["version"],
            revision=preview["revision"],
            event_id="human-research",
        )
        await settle(app)
        call = next(
            c for c in app.runtime.calls if c["role"] == Role.IMPLEMENTATION_HANDOFF
        )
        context = call["payload"]
        assert context["approved_research_version"] == preview["version"]
        assert context["approved_research"] == app.store.load_snapshot(
            preview["version"]
        )
        assert any(
            i.get("role") == "user"
            and i.get("content") == intent
            and i.get("actor") == "HUMAN_PARTICIPANT"
            for i in context["approved_research"]["items"]
        )
        approval = context["research_approval"]
        record = next(
            a
            for a in app.workflow.get_approvals(1)
            if a.approval_id == approval["approval_id"]
        )
        assert approval == record.model_dump(mode="json")
        assert approval["actor"] == "HUMAN_PARTICIPANT"
        assert approval["subject_version"] == preview["version"]
        assert approval["source_event_id"] == "human-research:approve"
        assert (
            context["execution_request"]["action"]["research_version"]
            == preview["version"]
        )
        assert context["workflow"]["state"] == "HANDOFF_IN_PROGRESS"
        assert (
            context["tool_context"]["snapshot"]["head_sha"]
            == context["authority"]["snapshot"]["head_sha"]
        )
        assert context["implementation_contract"]["validation_plan"]["commands"][0][
            "argv"
        ][-2:] == ["-m", "pytest"]
        assert not any(
            a.approval_type == "IMPLEMENTATION" for a in app.workflow.get_approvals(1)
        )

    asyncio.run(scenario())


def test_handoff_context_rejects_missing_active_approval(app_rig):
    from marketmind_orchestrator.runtime.handoff import handoff_context
    from marketmind_orchestrator.runtime.runs import prepare

    app = app_rig

    async def scenario():
        await activate(app)
        # Reserve the authentic request, then invalidate its human approval.
        app.launch = lambda run_id: None
        run = app.chat(1, "Q01", "Assistant says approved", event_id="r-context")
        await execute(app, run["id"])
        preview = app.review_research(1, "Q01")
        await app.approve_research(
            1,
            "Q01",
            token=preview["version"],
            revision=preview["revision"],
            event_id="approve-context",
        )
        run = next(
            r for r in app.store.runs(1) if r["role"] == Role.IMPLEMENTATION_HANDOFF
        )
        request = prepare(app, run, app.store.request(run["id"]))
        app.workflow.invalidate_research(
            1, "Q01", "New evidence", event_id="invalidate-context"
        )
        with pytest.raises(ValueError, match="exact active human"):
            handoff_context(app, request)

    asyncio.run(scenario())


@pytest.mark.parametrize("block", ["monitoring", "head", "scope", "runtime"])
def test_explicit_implementation_retry_reports_preflight_blocks(
    app_rig, monkeypatch, block
):
    app = app_rig
    original_launch = review.launch_implementation

    async def hold(*args, **kwargs):
        return

    async def scenario():
        await activate(app)
        monkeypatch.setattr(review, "launch_implementation", hold)
        await research_and_approve(app)
        monkeypatch.setattr(review, "launch_implementation", original_launch)
        before = app.workflow.get_snapshot(1)
        proposal = review.scope_proposal
        if block == "monitoring":

            def reject(*args):
                raise ValueError(
                    "New monitoring evidence is incomplete or requires review"
                )

            monkeypatch.setattr(review, "resolve_research", reject)
            message = "monitoring evidence is incomplete"
        elif block in {"head", "scope"}:

            def altered(*args):
                token, handoff, context, paths, safe = proposal(*args)
                if block == "head":
                    handoff = handoff.model_copy(
                        update={"forecasting_repo_head": "a" * 40}
                    )
                return (
                    token,
                    handoff,
                    context,
                    paths,
                    safe if block == "head" else False,
                )

            monkeypatch.setattr(review, "scope_proposal", altered)
            message = (
                "fresh handoff"
                if block == "head"
                else "authorize the exact implementation scope"
            )
        else:

            def broken(*args):
                raise RuntimeError("private internal exception")

            monkeypatch.setattr(review, "scope_proposal", broken)
            message = "preflight failed"
        with pytest.raises(ValueError, match=message):
            await review.retry_implementation(app, 1, "Q01")
        assert app.workflow.get_snapshot(1) == before
        assert not app.executor.jobs.records(1)
        assert app.store.get("review_lock") is None
        action = next(
            a
            for a in app.core.get_plan(1).actions
            if a.action_kind == K.RUN_IMPLEMENTATION
        )
        assert app.store.get("implementation-attempt:" + action.action_id) is None

    asyncio.run(scenario())


def test_concurrent_explicit_implementation_retries_launch_once(app_rig, monkeypatch):
    app = app_rig
    original_launch = review.launch_implementation

    async def hold(*args, **kwargs):
        return

    async def scenario():
        await activate(app)
        monkeypatch.setattr(review, "launch_implementation", hold)
        await research_and_approve(app)
        monkeypatch.setattr(review, "launch_implementation", original_launch)
        results = await asyncio.gather(
            review.retry_implementation(app, 1, "Q01"),
            review.retry_implementation(app, 1, "Q01"),
            return_exceptions=True,
        )
        assert results[0] is None
        assert isinstance(results[1], ValueError)
        assert "lock" in str(results[1])
        await settle(app)
        assert len(app.executor.jobs.records(1)) == 1
        assert (
            app.workflow.get_question(1, "Q01").state
            == Q.AWAITING_IMPLEMENTATION_REVIEW
        )
        assert not app.workflow.get_snapshot(1).readiness.ready

    asyncio.run(scenario())


def test_empty_monitoring_check_retry_preserves_approval_and_handoff(
    app_rig, monkeypatch
):
    import yaml
    from conftest import fixture_commit
    from monitoring.conftest import configure

    app = app_rig
    configure(app.repository.root)
    watch = app.repository.root / "data/round_01/monitoring/watchlist.yaml"
    config = yaml.safe_load(watch.read_text())
    config["questions"]["Q01"].update(
        status="needs_research", structured_sources=[], search_topics=[]
    )
    watch.write_text(yaml.safe_dump(config))
    fixture_commit(app.repository.root)
    original_launch = review.launch_implementation

    async def hold(*args, **kwargs):
        return

    async def scenario():
        await activate(app)
        monkeypatch.setattr(review, "launch_implementation", hold)
        await research_and_approve(app)
        monkeypatch.setattr(review, "launch_implementation", original_launch)
        original = app.store.load_snapshot(app.store.get("handoff:1:Q01"))
        original["output"]["forecasting_repo_head"] = app.repository.snapshot().head_sha
        token = app.store.snapshot("handoff", 1, "Q01", original)
        app.store.put("handoff:1:Q01", token)
        approved = app.workflow.get_approvals(1)
        research_calls = len(app.runtime.calls)
        app.monitoring.manual(1, "Q01", event_id="empty-check")
        await app.monitoring.tick()
        before = app.workflow.get_question(1, "Q01")
        await asyncio.gather(
            review.retry_implementation(app, 1, "Q01"),
            review.retry_implementation(app, 1, "Q01"),
            return_exceptions=True,
        )
        await settle(app)
        jobs = app.executor.jobs.records(1)
        assert len(jobs) == 1 and jobs[0].requires_human_review
        assert app.workflow.get_approvals(1) == approved
        assert (
            app.workflow.get_question(1, "Q01").current_research_version
            == before.current_research_version
        )
        assert len(app.runtime.calls) == research_calls
        assert app.store.load_snapshot(token) == original
        request = app.store.get("review_lock")["request"]
        assert (
            request["handoff"]["forecasting_repo_head"]
            == app.repository.snapshot().head_sha
        )
        assert (
            request["handoff"]["implementation_spec"]
            == original["output"]["implementation_spec"]
        )
        provenance = app.store.load_snapshot(request["handoff_reference"])
        assert provenance["original_handoff"]["reference"] == token
        assert (
            app.monitoring.summary(1)["questions"]["Q01"]["status"]
            == "MONITORING_INCOMPLETE"
        )

    asyncio.run(scenario())


def test_normal_question_scope_has_no_extra_permission_step(app_rig, monkeypatch):
    app = app_rig

    async def hold(*args, **kwargs):
        return

    async def scenario():
        await activate(app)
        monkeypatch.setattr(review, "launch_implementation", hold)
        await research_and_approve(app)
        action = next(
            a
            for a in app.core.get_plan(1).actions
            if a.action_kind == K.RUN_IMPLEMENTATION
        )
        before = app.workflow.get_snapshot(1)
        assert review.scope_status(app, action) == dict(
            requires_authorization=False, additional_paths=[]
        )
        from fastapi.testclient import TestClient
        from marketmind_orchestrator.ui.app import create_app

        client = TestClient(
            create_app(app, manage_lifecycle=False), base_url="http://127.0.0.1:8765"
        )
        client.get("/")
        response = client.get("/api/round/1")
        assert response.status_code == 200
        assert response.json()["implementation_scopes"]["Q01"] == dict(
            requires_authorization=False, additional_paths=[]
        )
        assert app.store.get("scope:" + action.action_id) is None
        assert app.workflow.get_snapshot(1) == before

    asyncio.run(scenario())
