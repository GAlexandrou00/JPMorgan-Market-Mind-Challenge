"""Three user clicks; actual isolated execution, synthetic answers only."""

import asyncio
import json
from datetime import datetime, timezone, timedelta
import pytest
from test_phase_cycle import state
from test_supervisor import rig, review, protected
from test_app_workflow import app_rig, FakeRuntime, activate, settle
from e2e.support import expand_round
from conftest import fixture_commit
from marketmind_orchestrator.runtime import cycle as C, supervisor as S
from marketmind_orchestrator.runtime.store import LocalStore, session_id
from marketmind_orchestrator.runtime.routing import SUPERVISOR
from marketmind_orchestrator.runtime.runs import execute
from marketmind_orchestrator.model_implementation.codex_cli import CodexCLI


@pytest.mark.parametrize(
    "status",
    [
        "PARTICIPANT_INPUT_REQUIRED",
        "WAIT_FOR_CATALYST",
        "POLITICAL_BOUNDARY",
        "DATA_ERROR",
        "SUPERVISOR_INCOMPLETE",
    ],
)
def test_delegated_requests_become_agent_work_without_human_message(rig, status):
    app = rig
    app.runtime.output = lambda out: (
        out
        | {
            "questions": [
                q | dict(status=status, follow_up=None)
                if q["question_id"] == "Q02"
                else q
                for q in out["questions"]
            ]
        }
    )

    async def scenario():
        run = await review(app)
        before = protected(app)
        saved = state(app, owned_runs=[run["id"]])
        jobs = await S.follow_ups(
            app, 1, run["id"], discussion_only=True, cycle_id=saved["id"]
        )
        again = await S.follow_ups(
            app, 1, run["id"], discussion_only=True, cycle_id=saved["id"]
        )
        assert [j["id"] for j in jobs] == [j["id"] for j in again] and len(jobs) == 1
        request = app.store.request(jobs[0]["id"])
        assert (
            "Do not ask the participant" in request["instruction"]
            and "never approve" in request["instruction"]
        )
        await execute(app, jobs[0]["id"])
        assert (
            app.store.history(session_id(1, "Q02"))[-1]["actor"]
            == "QUESTION_RESEARCH_AGENT"
        )
        assert not app.workflow.get_approvals(1) and before == protected(app)

    asyncio.run(scenario())


def test_stale_review_refreshes_automatically_and_preserves_rejection(rig):
    app = rig

    async def scenario():
        run = await S.start(app, 1, "invalid")
        app.runtime.output = lambda out: out | dict(snapshot_id="invalid-target")
        await execute(app, run["id"])
        assert app.store.run(run["id"])["status"] == "STALE_REJECTED"
        state(app, owned_runs=[run["id"]])
        await C.tick(app, 1)
        saved = C.get(app, 1)
        assert (
            saved["phase"] == "PAUSED_TEMPORARY"
            and run["id"] in saved["superseded_runs"]
        )
        app.runtime.output = None
        app.store.put(
            "triage:1", app.store.snapshot("triage", 1, None, dict(output={}))
        )
        C.save(app, 1, saved | dict(next_retry_at=None))
        await C.tick(app, 1)
        assert len(app.store.runs(1)) == 2
        assert app.store.run(run["id"])["status"] == "STALE_REJECTED"
        assert not app.workflow.get_approvals(1)

    asyncio.run(scenario())


class PhaseRuntime(FakeRuntime):
    def __init__(self):
        super().__init__()
        self.research_reviews = 0
        self.qa = {}
        self.allocation_reviews = 0
        self.allocations = 0

    async def models(self):
        return [{"slug": "gpt-6.1-sol"}, {"slug": "gpt-6-astra"}]

    async def run(self, role, **kwargs):
        if role == SUPERVISOR:
            snap = kwargs["payload"]["supervisor_snapshot"]
            if "state" in snap:
                self.research_reviews += 1
                return dict(
                    output=dict(
                        schema_version=1,
                        snapshot_id=snap["snapshot_id"],
                        questions=[
                            dict(
                                question_id=q,
                                status=(
                                    "PARTICIPANT_INPUT_REQUIRED"
                                    if q in {"Q07", "Q09"}
                                    else "DATA_ERROR"
                                )
                                if self.research_reviews == 1
                                and q in {"Q07", "Q08", "Q09"}
                                else "READY_FOR_HUMAN_REVIEW",
                                rationale="Synthetic cutoff, primary data and uncertainty checked",
                                follow_up=None,
                            )
                            for q in snap["state"]["required_question_ids"]
                        ],
                    ),
                    items=[],
                    skills={},
                )
            q = snap["question_id"]
            self.qa[q] = self.qa.get(q, 0) + 1
            verdict = (
                "INCOMPLETE"
                if q == "Q01" and self.qa[q] == 1
                else "REVISE"
                if q == "allocation" and self.qa[q] == 1
                else "PASS"
            )
            return dict(
                output=dict(
                    snapshot_id=snap["snapshot_id"],
                    question_id=q,
                    verdict=verdict,
                    rationale="Synthetic exact evidence inspection",
                    revision_instruction="Reproduce candidate calculation and add uncertainty evidence"
                    if verdict != "PASS"
                    else None,
                )
            )
        result = await super().run(role, **kwargs)
        from marketmind_orchestrator.agents.common import AgentRole as Role

        if role == Role.ALLOCATION and not kwargs.get("discussion"):
            self.allocations += 1
            if self.allocations == 1:
                result["output"]["readiness"] = "PROVISIONAL_WAITING_FOR_CATALYST"
                result["output"]["recommended_allocation"] = None
        return result


def configure(app, fake_codex, *, reuse=False):
    import yaml

    if not reuse:
        expand_round(app.repository.root, 1, 10)
    path = app.repository.root / "data/round_01/questions.yaml"
    value = yaml.safe_load(path.read_text())
    if not reuse:
        for q in value["questions"]:
            q["unit"] = "percent"
        path.write_text(yaml.safe_dump(value))
        fixture_commit(app.repository.root)
    app.runtime = PhaseRuntime()
    app.store.put("selected_model", "gpt-6.1-sol")
    app.store.put("supervisor_model", "gpt-6.1-sol")
    exe = fake_codex()
    # The shared fake uses a shell shim so interpreter paths containing spaces
    # remain valid. Customize the Python payload, rather than the shim.
    payload = exe.parent / ("codex-payload-" + exe.name + ".py")
    script_path = payload if payload.is_file() else exe
    script = script_path.read_text()
    insertion = """
import re
paths=json.loads(prompt.split('Write only these exact authorized paths: ',1)[1].split('.\\n',1)[0])
candidate=next(p for p in paths if p.endswith('submission_candidate.json'))
qid=candidate.split('/')[-2]
research=re.search(r'research_version=([^, ]+)',prompt).group(1)
value=dict(schema_version=1,question_id=qid,research_version=research,answer='1.2',unit='percent',confidence='50',p_bullseye='0.2',p_partial_only='0.3',p_miss='0.5',evidence_notes='Executed synthetic fixture')
cfg['writes']={p:(json.dumps(value) if p==candidate else '# '+qid+' implemented synthetic evidence\\n') for p in paths}
"""
    script = script.replace(
        "if cfg['scoped_writes']:", insertion + "\nif cfg['scoped_writes']:"
    )
    script_path.write_text(script)
    app.executor.cli = CodexCLI(str(exe), timeout_seconds=10)
    return app


async def until(app, phase):
    for _ in range(150):
        await C.tick(app, 1)
        await settle(app)
        saved = C.get(app, 1)
        if saved["phase"] == phase:
            return saved
        assert saved["phase"] != "ATTENTION_REQUIRED", saved
        # Synthetic clock advancement exercises saved cooldown/resume, no wall-clock waiting.
        if saved.get("next_retry_at"):
            C.save(app, 1, saved | dict(next_retry_at=None))
    raise AssertionError(C.get(app, 1))


def test_three_clicks_all_ten_with_input_data_code_and_allocation_repairs(
    app_rig, fake_codex
):
    app = configure(app_rig, fake_codex)

    async def scenario():
        app.initialize(1)
        before = {
            p: app.repository.read_artifact(p).content_sha256
            for p in [
                "data/round_01/forecasts.csv",
                "data/round_01/results.csv",
                "data/round_01/revisions.jsonl",
            ]
        }
        await C.start(app, 1, "research-phase-click")
        research = await until(app, "READY_FOR_IMPLEMENTATION_REVIEW")
        assert not app.workflow.get_approvals(1)
        reports = app.store.history(session_id(1, "control"))
        assert "Research complete" in reports[-1]["content"]
        assert all(
            q in reports[-1]["content"]
            for q in app.workflow.get_round(1).required_question_ids
        )
        snapshot = LocalStore(app.store.root).get(C.KEY + "1")
        assert snapshot["research_report"] == research["research_report"]
        await C.implement(app, 1, research["package_version"], "implement-phase-click")
        final = await until(app, "READY_FOR_FINAL_REVIEW")
        approvals = app.workflow.get_approvals(1)
        assert (
            len(
                [
                    a
                    for a in approvals
                    if a.approval_type.value == "RESEARCH"
                    and a.actor == "HUMAN_PARTICIPANT"
                ]
            )
            == 10
        )
        assert (
            len(
                [
                    a
                    for a in approvals
                    if a.approval_type.value == "IMPLEMENTATION"
                    and a.actor == "AI_SUPERVISOR"
                ]
            )
            == 10
        )
        assert not any(a.approval_type.value == "ALLOCATION" for a in approvals)
        assert (
            app.runtime.qa["Q01"] == 2
            and app.runtime.qa["allocation"] == 2
            and app.runtime.allocations == 3
        )
        reports = app.store.history(session_id(1, "control"))
        assert len(reports) == 3
        assert all(m["actor"] == "ROUND_DIRECTOR_AGENT" for m in reports)
        assert (
            "Implementation complete" in reports[1]["content"]
            and "Allocation complete" in reports[2]["content"]
        )
        await C.tick(app, 1)
        assert reports == app.store.history(session_id(1, "control"))
        packet = C.finalize(app, 1, final["submission_preview"], "final-phase-click")
        assert len(packet["rows"]) == 10 and C.get(app, 1)["phase"] == "READY_TO_SUBMIT"
        assert (
            C.finalize(app, 1, final["submission_preview"], "final-phase-click")
            == packet
        )
        assert before == {
            p: app.repository.read_artifact(p).content_sha256 for p in before
        }
        assert app.repository.snapshot().is_clean
        assert (
            len(
                [
                    a
                    for a in app.workflow.get_approvals(1)
                    if a.approval_type.value == "ALLOCATION"
                    and a.actor == "HUMAN_PARTICIPANT"
                ]
            )
            == 1
        )

    asyncio.run(scenario())


def test_restart_adopts_reserved_followups_before_cycle_checkpoint(rig):
    app = rig

    async def scenario():
        run = await review(app)
        saved = state(app, owned_runs=[run["id"]])
        jobs = await S.follow_ups(
            app, 1, run["id"], discussion_only=True, cycle_id=saved["id"]
        )
        assert jobs[0]["id"] not in C.get(app, 1)["owned_runs"]
        launched = []
        app.launch = lambda run_id, **kw: launched.append(run_id)
        # Reopened durable store with the pre-reservation cycle checkpoint.
        app.store = LocalStore(app.store.root)
        await C.tick(app, 1)
        assert (
            jobs[0]["id"] in C.get(app, 1)["owned_runs"] and jobs[0]["id"] in launched
        )
        assert not app.workflow.get_approvals(1)
        items = app.store.history(session_id(1, "Q02"))
        assert (
            len(
                [
                    i
                    for i in items
                    if i.get("provenance", {}).get("instruction_id")
                    == jobs[0]["action_id"]
                    and i["actor"] == "SUPERVISOR_AGENT"
                ]
            )
            == 1
        )

    asyncio.run(scenario())


def test_resume_partial_protected_click_without_fresh_approval(rig):
    from marketmind_orchestrator.runtime.snapshots import research_snapshot
    from marketmind_orchestrator.runtime.cycle_recovery import finish_package_approval

    app = rig
    versions = {
        qid: research_snapshot(app, 1, qid)
        for qid in app.workflow.get_round(1).required_question_ids
    }
    token = app.store.snapshot(
        "implementation-go-ahead", 1, None, dict(questions=versions)
    )
    permission = dict(
        actor="HUMAN_PARTICIPANT",
        event_id="original-click",
        package_version=token,
        research_versions=versions,
    )
    saved = state(app, implementation_event_id="original-click", package_version=token)
    q = app.workflow.get_question(1, "Q01")
    q = app.workflow.mark_research_ready(
        1,
        "Q01",
        versions["Q01"],
        event_id="original-click:ready:Q01",
        expected_revision=q.revision,
    )
    app.workflow.approve_research(
        1,
        "Q01",
        versions["Q01"],
        event_id="original-click:approve:Q01",
        expected_revision=q.revision,
    )
    assert finish_package_approval(app, 1, saved, permission)
    assert len(app.workflow.get_approvals(1)) == 10
    assert finish_package_approval(app, 1, saved, permission)
    assert len(app.workflow.get_approvals(1)) == 10


def test_changed_partial_package_never_resumes_approval(rig):
    from marketmind_orchestrator.runtime.snapshots import research_snapshot
    from marketmind_orchestrator.runtime.cycle_recovery import finish_package_approval

    app = rig
    versions = {
        qid: research_snapshot(app, 1, qid)
        for qid in app.workflow.get_round(1).required_question_ids
    }
    token = app.store.snapshot(
        "implementation-go-ahead", 1, None, dict(questions=versions)
    )
    saved = state(app, implementation_event_id="original-click", package_version=token)
    app.store.append(
        session_id(1, "Q07"),
        "external-change",
        dict(
            role="user",
            actor="HUMAN_PARTICIPANT",
            content="Changed participant constraint",
        ),
    )
    assert not finish_package_approval(
        app,
        1,
        saved,
        dict(
            actor="HUMAN_PARTICIPANT",
            event_id="original-click",
            package_version=token,
            research_versions=versions,
        ),
    )
    assert not app.workflow.get_approvals(1)


def test_running_codex_is_waited_for_not_treated_as_interrupted(rig, monkeypatch):
    app = rig
    from marketmind_orchestrator.runtime import review as implementation

    calls = []

    async def recover(*args):
        calls.append("incorrect recovery")

    monkeypatch.setattr(implementation, "recover_implementation", recover)

    async def scenario():
        permission = app.store.snapshot(
            "implementation-delegation",
            1,
            None,
            dict(actor="HUMAN_PARTICIPANT", research_versions={}),
        )
        saved = state(
            app, phase="IMPLEMENTING", implementation_authorization=permission
        )
        app.store.put(
            "review_lock",
            dict(phase="RUNNING", action_id="live-job", question_id="Q01"),
        )
        app.tasks["implementation:live-job"] = (
            asyncio.get_running_loop().create_future()
        )
        await C.implementation_tick(app, 1, saved)
        assert not calls and C.get(app, 1)["phase"] == "IMPLEMENTING"
        app.tasks["implementation:live-job"].cancel()

    asyncio.run(scenario())


def test_incomplete_handoff_refreshes_without_invalidating_human_research(app_rig):
    app = app_rig

    async def scenario():
        await activate(app)
        run = app.chat(
            1, "Q01", "Synthetic primary-source research", event_id="research"
        )
        await execute(app, run["id"])
        preview = app.review_research(1, "Q01")
        permission = app.store.snapshot(
            "implementation-delegation",
            1,
            None,
            dict(
                actor="HUMAN_PARTICIPANT",
                automatic_technical_review=True,
                research_versions={"Q01": preview["version"]},
            ),
        )
        state(app, phase="IMPLEMENTING", implementation_authorization=permission)
        app.runtime.handoff_ready = False
        await app.approve_research(
            1,
            "Q01",
            token=preview["version"],
            revision=preview["revision"],
            event_id="protected-phase-click",
        )
        await settle(app)
        failed = next(
            r for r in app.store.runs(1) if r["role"] == "ImplementationHandoffAgent"
        )
        assert failed["status"] == "STALE_REJECTED"
        assert (
            app.workflow.get_question(1, "Q01").current_research_version
            == preview["version"]
        )
        assert app.workflow.get_approvals(1)[0].status.value == "ACTIVE"
        await C.tick(app, 1)
        saved = C.get(app, 1)
        assert (
            failed["id"] in saved["superseded_runs"]
            and saved["phase"] == "PAUSED_TEMPORARY"
        )
        app.runtime.handoff_ready = True
        C.save(app, 1, saved | dict(next_retry_at=None))
        await C.tick(app, 1)
        await settle(app)
        assert any(
            r["role"] == "ImplementationHandoffAgent" and r["status"] == "COMPLETED"
            for r in app.store.runs(1)
        )
        assert app.workflow.get_approvals(1)[0].subject_version == preview["version"]
        assert not any(
            a.approval_type.value == "IMPLEMENTATION"
            for a in app.workflow.get_approvals(1)
        )

    asyncio.run(scenario())


def test_repeated_provider_or_code_repairs_use_long_cooldown():
    from marketmind_orchestrator.runtime.cycle_recovery import cooldown

    for key in ("repair:Q01", "retry:provider", "codex:job"):
        saved = cooldown({}, key, "Automatic cooldown")
        assert datetime.fromisoformat(saved["next_retry_at"]) >= datetime.now(
            timezone.utc
        ) + timedelta(minutes=19)
        assert saved["phase"] == "PAUSED_TEMPORARY"
