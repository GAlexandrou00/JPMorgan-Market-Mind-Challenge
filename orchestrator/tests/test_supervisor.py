"""Supervisor contracts and end-to-end research bridge; only synthetic state."""

import asyncio
import json
from pathlib import Path
import pytest
import httpx2
from pydantic import ValidationError
from marketmind_orchestrator.runtime import supervisor as S
from marketmind_orchestrator.runtime.application import Application
from marketmind_orchestrator.runtime.store import LocalStore, session_id, version
from marketmind_orchestrator.runtime.agents import AgentRuntime
from marketmind_orchestrator.runtime.routing import defaults, catalog_models, SUPERVISOR
from marketmind_orchestrator.runtime.runs import execute
from marketmind_orchestrator.config import Settings
from marketmind_orchestrator.auth.plan_usage import classify
from test_plan_runtime import sse, FakeOAuth
from e2e.support import expand_round

ROOT = Path(__file__).resolve().parents[1]
CATALOG = [
    {"slug": "gpt-5.6-sol", "visibility": "list"},
    {"slug": "gpt-6.1-sol", "supported_reasoning_efforts": ["medium", "high"]},
    {"slug": "gpt-6-astra", "visibility": "list"},
]


class Runtime:
    def __init__(self):
        self.calls = []
        self.fail = None
        self.change = None
        self.output = None

    async def models(self):
        return CATALOG

    async def run(self, role, *, number, target=None, payload, **kwargs):
        self.calls.append((role, payload))
        if self.fail:
            raise self.fail
        if self.change:
            self.change()
        if role == SUPERVISOR:
            snap = payload["supervisor_snapshot"]
            output = {
                "schema_version": 1,
                "snapshot_id": snap["snapshot_id"],
                "questions": [
                    {
                        "question_id": q,
                        "status": "MORE_RESEARCH"
                        if q == "Q02"
                        else "READY_FOR_HUMAN_REVIEW",
                        "rationale": "Check primary evidence",
                        "follow_up": "Compare source vintages and base rates."
                        if q == "Q02"
                        else None,
                    }
                    for q in snap["state"]["required_question_ids"]
                ],
            }
            if self.output:
                output = self.output(output)
            return {
                "output": output,
                "items": [],
                "skills": {},
                "usage": {"total_tokens": 1},
            }
        return {
            "output": "Neutral research answer",
            "items": [{"role": "assistant", "content": "Neutral research answer"}],
            "skills": {},
            "usage": {"total_tokens": 1},
        }


@pytest.fixture
def rig(forecast_repo, tmp_path):
    expand_round(forecast_repo.root, 1, 10)
    runtime = Runtime()
    app = Application(
        Settings(
            forecasting_repo=forecast_repo.root,
            state_db=tmp_path / "wf.sqlite3",
            app_root=ROOT,
        ),
        runtime=runtime,
    )
    app.initialize(1)
    app.workflow.start_triage(1, event_id="triage-start")
    app.workflow.complete_triage(1, "synthetic-triage", event_id="triage-done")
    for qid in app.workflow.get_round(1).required_question_ids:
        app.workflow.start_research(1, qid, event_id="start-" + qid)
        app.store.append(
            session_id(1, qid),
            "human-" + qid,
            {
                "role": "user",
                "actor": "HUMAN_PARTICIPANT",
                "content": "Check facts only; no approvals.",
            },
        )
        app.store.append(
            session_id(1, qid),
            "answer-" + qid,
            {
                "role": "assistant",
                "actor": "QUESTION_RESEARCH_AGENT",
                "content": "Synthetic base rates, current evidence, uncertainties and catalysts.",
            },
        )
    defaults(app.store, CATALOG)
    app.launch = lambda run_id, **kwargs: None
    return app


async def review(app, event="review"):
    run = await S.start(app, 1, event)
    await execute(app, run["id"])
    return app.store.run(run["id"])


def protected(app):
    return {
        str(p.relative_to(app.repository.root)): p.read_bytes()
        for p in app.repository.root.rglob("*")
        if p.is_file() and ".git" not in p.parts
    }


def test_frozen_review_dashboard_actor_idempotency_human_gates(rig):
    app = rig

    async def scenario():
        before = protected(app)
        workflow = app.workflow.get_snapshot(1)
        run = await review(app)
        assert run["status"] == "COMPLETED"
        snap = S.snapshot_for(app, app.store.request(run["id"]))
        assert not S.is_stale(app, snap)
        d = S.dashboard(app, 1)
        assert d["ready_count"] == 9 and d["required_count"] == 10
        assert (
            next(q for q in d["questions"] if q["question_id"] == "Q09")["status"]
            == "READY_FOR_HUMAN_REVIEW"
        )
        assert (
            len(
                [
                    m
                    for m in app.store.history(session_id(1, "Q02"))
                    if m.get("actor") == "ASTRA_SUPERVISOR"
                ]
            )
            == 1
        )
        S.publish(app, run)
        assert len(app.store.history(session_id(1, "Q02"))) == 3
        same = await S.start(app, 1, "review")
        assert same["id"] == run["id"]
        jobs = await S.follow_ups(app, 1, run["id"])
        again = await S.follow_ups(app, 1, run["id"])
        assert [j["id"] for j in jobs] == [j["id"] for j in again] and len(jobs) == 1
        await execute(app, jobs[0]["id"])
        assert app.store.run(jobs[0]["id"])["status"] == "COMPLETED"
        answer = app.store.history(session_id(1, "Q02"))[-1]
        assert answer["actor"] == "QUESTION_RESEARCH_AGENT"
        assert answer["provenance"]["instruction_id"] == jobs[0]["action_id"]
        assert answer["provenance"]["model"] == "gpt-6.1-sol"
        assert S.dashboard(app, 1)["latest"]["stale"]
        assert app.workflow.get_snapshot(
            1
        ) == workflow and not app.workflow.get_approvals(1)
        assert protected(app) == before
        assert [e["event"] for e in app.store.audit(run["id"])] == [
            "RESERVED",
            "RUNNING",
            "COMPLETED",
        ]

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "kind",
    ["missing", "unreadable", "malformed", "duplicate", "wrong_snapshot", "approval"],
)
def test_fail_closed(rig, monkeypatch, kind):
    app = rig
    if kind == "unreadable":
        original = app.context

        def context(number, qid):
            if qid == "Q06":
                raise ValueError("unreadable")
            return original(number, qid)

        monkeypatch.setattr(app, "context", context)
    else:

        def change(output):
            if kind == "missing":
                output["questions"] = [
                    q for q in output["questions"] if q["question_id"] != "Q06"
                ]
            if kind == "malformed":
                output["questions"][5]["status"] = "APPROVED"
            if kind == "duplicate":
                output["questions"][5] = output["questions"][0]
            if kind == "wrong_snapshot":
                output["snapshot_id"] = "wrong"
            if kind == "approval":
                output["approval"] = {"actor": "HUMAN_PARTICIPANT"}
            return output

        app.runtime.output = change
    run = asyncio.run(review(app))
    d = S.dashboard(app, 1)
    if kind in {"missing", "unreadable"}:
        assert (
            next(q for q in d["questions"] if q["question_id"] == "Q06")["status"]
            == "SUPERVISOR_INCOMPLETE"
        )
    else:
        assert run["status"] == "STALE_REJECTED" and d["ready_count"] == 0
    assert not app.workflow.get_approvals(1)


def test_stale_inflight_and_immutable_hash(rig):
    app = rig
    app.runtime.change = lambda: app.store.append(
        session_id(1, "Q01"),
        "changed",
        {"role": "user", "actor": "HUMAN_PARTICIPANT", "content": "New constraint"},
    )
    run = asyncio.run(review(app))
    assert run["status"] == "STALE_REJECTED"
    assert not any(
        i.get("actor") == "ASTRA_SUPERVISOR"
        for i in app.store.history(session_id(1, "Q01"))
    )
    token = app.store.request(run["id"])["snapshot_id"]
    path = app.store.root / "snapshots" / (token.replace(":", "-") + ".json")
    value = json.loads(path.read_text())
    value["sequence"] = 999
    path.write_text(json.dumps(value))
    with pytest.raises(ValueError, match="integrity"):
        app.store.load_snapshot(token)


@pytest.mark.parametrize("stage", ["supervisor", "follow-up"])
def test_usage_pause_restart_and_retry(rig, stage):
    app = rig

    async def scenario():
        if stage == "supervisor":
            run = await S.start(app, 1, "usage")
        else:
            review_run = await review(app)
            run = (await S.follow_ups(app, 1, review_run["id"]))[0]
        app.runtime.fail = classify("subscription_sharing_usage_limit_exceeded")
        await execute(app, run["id"])
        assert app.store.run(run["id"])["status"] == "PAUSED_USAGE_LIMIT"
        items = app.store.history(session_id(1, "Q02"))
        reopened = LocalStore(app.store.root)
        assert reopened.run(run["id"])["status"] == "PAUSED_USAGE_LIMIT"
        app.runtime.fail = None
        app.gate.allow_manual_probe()
        await execute(app, run["id"], retry=True)
        assert app.store.run(run["id"])["status"] == "COMPLETED"
        assert len(app.store.history(session_id(1, "Q02"))) == len(items) + 1
        assert not app.workflow.get_approvals(1)

    asyncio.run(scenario())


def test_restart_running_review_and_follow_up(rig):
    app = rig

    async def scenario():
        run = await S.start(app, 1, "interrupted")
        app.store.claim(run["id"])
        app.store.recover()
        assert app.store.run(run["id"])["status"] == "INTERRUPTED"
        await execute(app, run["id"], retry=True)
        jobs = await S.follow_ups(app, 1, run["id"])
        app.store.claim(jobs[0]["id"])
        app.store.recover()
        assert app.store.run(jobs[0]["id"])["status"] == "INTERRUPTED"
        await execute(app, jobs[0]["id"], retry=True)
        assert app.store.run(jobs[0]["id"])["status"] == "COMPLETED"
        S.recover(app)
        S.recover(app)
        assert (
            len(
                [
                    i
                    for i in app.store.history(session_id(1, "Q01"))
                    if i.get("actor") == "ASTRA_SUPERVISOR"
                ]
            )
            == 1
        )

    asyncio.run(scenario())


def test_model_selection_applies_only_to_new_runs(rig):
    app = rig
    a = app.chat(1, "Q01", "First", event_id="first-model")
    app.store.put("selected_model", "gpt-5.6-sol")
    b = app.chat(1, "Q03", "Second", event_id="second-model")
    assert app.store.run(a["id"])["model"] == "gpt-6.1-sol"
    assert b["model"] == "gpt-5.6-sol"


@pytest.mark.parametrize("catalog", [CATALOG, [CATALOG[0], CATALOG[2]]])
def test_live_catalog_defaults_only_present_models(tmp_path, catalog):
    store = LocalStore(tmp_path / "store")
    defaults(store, catalog)
    assert store.get("selected_model") == (
        "gpt-6.1-sol" if len(catalog) == 3 else "gpt-5.6-sol"
    )
    assert store.get("supervisor_model") == "gpt-6-astra"
    assert not catalog_models({"models": [{"slug": "hidden", "visibility": "hidden"}]})


def test_actual_oauth_sdk_supervisor_has_no_tools_and_pinned_effort(forecast_repo):
    requests = []
    output = {
        "schema_version": 1,
        "snapshot_id": "snapshot-fixture",
        "questions": [
            {
                "question_id": "Q01",
                "status": "MORE_RESEARCH",
                "rationale": "Source coverage gap",
                "follow_up": "Verify source date",
            }
        ],
    }

    def handle(request):
        requests.append(request)
        if request.url.path.endswith("/models"):
            return httpx2.Response(200, json={"models": CATALOG})
        return httpx2.Response(
            200,
            headers={"content-type": "text/event-stream"},
            content=sse(json.dumps(output)),
        )

    runtime = AgentRuntime(
        FakeOAuth(),
        forecast_repo,
        ROOT / "skills",
        transport=httpx2.MockTransport(handle),
    )
    result = asyncio.run(
        runtime.run(
            SUPERVISOR,
            number=1,
            payload={
                "supervisor_snapshot": {
                    "snapshot_id": "snapshot-fixture",
                    "large_evidence": "EVIDENCE_ONLY_" + "x" * 300000,
                },
                "_routing": {"model": "gpt-6-astra", "effort": None},
            },
        )
    )
    body = json.loads(requests[-1].content)
    assert (
        body["model"] == "gpt-6-astra"
        and body["tools"] == []
        and body["store"] is False
    )
    assert "EVIDENCE_ONLY_" not in body.get("instructions", "")
    assert "EVIDENCE_ONLY_" in json.dumps(body["input"])
    assert len(body.get("instructions", "")) < 300000
    assert result["output"] == output


def test_sdk_strips_provenance_and_uses_pinned_sol_effort(forecast_repo):
    requests = []

    def handle(request):
        requests.append(request)
        if request.url.path.endswith("/models"):
            return httpx2.Response(200, json={"models": CATALOG})
        return httpx2.Response(
            200, headers={"content-type": "text/event-stream"}, content=sse()
        )

    runtime = AgentRuntime(
        FakeOAuth(),
        forecast_repo,
        ROOT / "skills",
        model="gpt-5.6-sol",
        transport=httpx2.MockTransport(handle),
    )
    from marketmind_orchestrator.agents.common import AgentRole

    asyncio.run(
        runtime.run(
            AgentRole.QUESTION_RESEARCH,
            number=1,
            target="Q01",
            discussion=True,
            payload={"_routing": {"model": "gpt-6.1-sol", "effort": "high"}},
            history=[
                {
                    "role": "assistant",
                    "actor": "ASTRA_SUPERVISOR",
                    "content": "Neutral source check",
                    "provenance": {"snapshot_id": "fixture"},
                }
            ],
        )
    )
    body = json.loads(requests[-1].content)
    assert body["model"] == "gpt-6.1-sol" and body["reasoning"]["effort"] == "high"
    assert "actor" not in body["input"][0] and "provenance" not in body["input"][0]


def test_historical_snapshot_head_does_not_block_current_review(rig):
    app = rig
    from marketmind_orchestrator.runtime.runs import evidence_refs

    ref = next(evidence_refs(app.context(1, "Q01"))).model_dump(mode="json")
    ref["repository_head"] = "historical-head"
    token = app.store.snapshot("research", 1, "Q01", {"historical_evidence": ref})

    async def scenario():
        run = await S.start(app, 1, "historical-reference")
        snap = S.snapshot_for(app, app.store.request(run["id"]))
        case = snap["state"]["questions"]["Q01"]
        assert case["latest_research_snapshot_version"] == token
        assert (
            case["latest_research_snapshot"]["historical_evidence"]["repository_head"]
            == "historical-head"
        )
        assert not S.is_stale(app, snap)

    asyncio.run(scenario())


def test_implementation_test_fixture_names_are_hashed_not_execution_inputs():
    from marketmind_orchestrator.model_implementation.artifacts import reject_secrets
    from marketmind_orchestrator.runtime.store import canonical

    class Job:
        def model_dump(self, **kwargs):
            return {
                "status": "COMPLETED",
                "validation_summary": [
                    {
                        "passed": True,
                        "collected_tests": [
                            "test_reject[https://fixture:dummy@example.com]"
                        ],
                    }
                ],
            }

    projected = S.implementation_state(Job())
    reject_secrets(canonical(projected))
    result = projected["validation_summary"][0]
    assert result["collected_test_count"] == 1
    assert result["collected_tests_hash"].startswith("test-collection-v1:")
    assert "collected_tests" not in result
    with pytest.raises(ValueError, match="Credential material"):
        reject_secrets("https://fixture:dummy@example.com")


def test_review_view_is_frozen_deterministic_and_retains_latest_evidence(rig):
    import copy

    state = S.capture(rig, 1)
    snapshot = {"snapshot_id": "supervisor-snapshot-v1:fixture", "state": state}
    before = copy.deepcopy(snapshot)
    view = S.review_view(snapshot)
    assert snapshot == before
    assert view == S.review_view(snapshot)
    for qid, case in view["state"]["questions"].items():
        original = state["questions"][qid]
        assert case["context"] == original["context"]
        assert case["participant_constraints"] == original["participant_constraints"]
        assert case["messages"][-1] == original["messages"][-1]
        assert "latest_research_snapshot" not in case


def test_approved_question_is_skipped_without_blocking_or_duplicate_jobs(rig):
    app = rig
    app.workflow.mark_research_ready(1, "Q02", "approved-fixture", event_id="q02-ready")
    app.workflow.approve_research(1, "Q02", "approved-fixture", event_id="q02-approved")

    def output(value):
        row = next(q for q in value["questions"] if q["question_id"] == "Q03")
        row.update(status="MORE_RESEARCH", follow_up="Check Q03 source vintages.")
        return value

    app.runtime.output = output

    async def scenario():
        before = app.workflow.get_snapshot(1)
        approvals = app.workflow.get_approvals(1)
        files = protected(app)
        run = await review(app)
        rows = S.dashboard(app, 1)["questions"]
        assert (
            "Reopen Research"
            in next(q for q in rows if q["question_id"] == "Q02")[
                "follow_up_block_reason"
            ]
        )
        assert (
            next(q for q in rows if q["question_id"] == "Q03")["follow_up_block_reason"]
            is None
        )
        jobs = await S.follow_ups(app, 1, run["id"])
        assert [j["target"] for j in jobs] == ["Q03"]
        again = await S.follow_ups(app, 1, run["id"])
        assert [j["id"] for j in jobs] == [j["id"] for j in again]
        assert app.workflow.get_snapshot(1) == before
        assert app.workflow.get_approvals(1) == approvals
        assert protected(app) == files

    asyncio.run(scenario())


def test_unexpected_failure_diagnostic_excludes_exception_message(rig):
    marker = "private-provider-message-must-not-be-persisted"
    before = protected(rig)

    async def fail_follow_up():
        reviewed = await review(rig, "safe-diagnostic")
        job = (await S.follow_ups(rig, 1, reviewed["id"]))[0]
        rig.runtime.fail = RuntimeError(marker)
        await execute(rig, job["id"])
        return rig.store.run(job["id"])

    run = asyncio.run(fail_follow_up())
    assert run["status"] == "FAILED"
    error_path = rig.store.root / "agent_runs" / run["id"] / "error.json"
    error = json.loads(error_path.read_text())
    assert error["exception_type"] == "RuntimeError"
    assert error["frames"]
    assert all(set(frame) == {"file", "line", "function"} for frame in error["frames"])
    assert marker not in error_path.read_text()
    assert protected(rig) == before
