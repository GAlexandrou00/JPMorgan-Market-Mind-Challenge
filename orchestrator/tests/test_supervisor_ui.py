"""Real protected HTTP controls and transactional publication regressions."""

import asyncio
import re
import pytest
from fastapi.testclient import TestClient
from test_supervisor import rig, review, CATALOG
from marketmind_orchestrator.runtime import supervisor as S
from marketmind_orchestrator.runtime.store import LocalStore, session_id
from marketmind_orchestrator.ui.app import create_app


def client_for(app):
    client = TestClient(
        create_app(app, manage_lifecycle=False), base_url="http://127.0.0.1:8765"
    )
    page = client.get("/")
    token = re.search(r'name="csrf-token" content="([^\"]+)"', page.text)[1]
    return client, {"x-csrf-token": token, "origin": "http://127.0.0.1:8765"}, page.text


def test_dashboard_http_catalog_and_provenance(rig):
    app = rig
    client, headers, page = client_for(app)
    for text in [
        "supervisor-summary",
        "supervisor-questions",
        "supervisor-model",
        "supervisor-effort",
    ]:
        assert text in page
    value = client.get("/api/models").json()
    assert "gpt-6.1-sol" in [m["slug"] for m in value["models"]]
    assert "gpt-6-astra" in [m["slug"] for m in value["models"]]
    assert (
        client.post(
            "/api/round/1/supervisor/review", json={"event_id": "no-csrf"}
        ).status_code
        == 403
    )
    run = client.post(
        "/api/round/1/supervisor/review",
        headers=headers,
        json={"event_id": "ui-review", "actor": "HUMAN_PARTICIPANT", "approval": True},
    ).json()
    asyncio.run(
        __import__(
            "marketmind_orchestrator.runtime.runs", fromlist=["execute"]
        ).execute(app, run["id"])
    )
    state = client.get("/api/round/1").json()["supervisor"]
    assert state["ready_count"] == 9 and state["latest"]["model"] == "gpt-6-astra"
    items = client.get("/api/round/1/Q01/history").json()["items"]
    assert items[-1]["actor"] == "ASTRA_SUPERVISOR" and items[-1]["role"] == "assistant"
    audit = client.get("/api/run/" + run["id"] + "/audit").json()
    assert (
        audit["input_snapshot"]["guard_hash"]
        and audit["output"]["provenance"]["output_hash"]
    )
    assert not app.workflow.get_approvals(1)
    assert (
        client.post(
            "/api/model",
            headers=headers,
            json={"role": "supervisor", "model": "gpt-6.1-sol"},
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/api/model",
            headers=headers,
            json={"model": "gpt-6.1-sol", "effort": "imaginary"},
        ).status_code
        == 409
    )


def test_atomic_batch_rollback_and_recovery(tmp_path):
    store = LocalStore(tmp_path / "app")
    sid = store.register(1, "Q01", "QuestionResearchAgent")
    requests = [
        dict(
            action_id="instruction-" + str(i),
            sid=sid,
            role="QuestionResearchAgent",
            number=1,
            target="Q01",
            payload={
                "_routing": {"model": "sol", "effort": None},
                "instruction": str(i),
            },
        )
        for i in range(2)
    ]
    with pytest.raises(ValueError, match="unanswered"):
        store.reserve_many(requests)
    assert not store.runs()
    assert not LocalStore(store.root).runs()


def test_atomic_message_publication_rolls_back_on_invalid_second_message(tmp_path):
    store = LocalStore(tmp_path / "app")
    run = store.reserve(
        role="AstraSupervisor", number=1, payload={"kind": "supervisor"}
    )
    store.claim(run["id"])
    messages = [
        (
            session_id(1, "Q01"),
            "safe",
            {
                "role": "assistant",
                "actor": "ASTRA_SUPERVISOR",
                "content": "MORE_RESEARCH",
            },
        ),
        (
            session_id(1, "Q02"),
            "bad",
            {
                "role": "assistant",
                "actor": "ASTRA_SUPERVISOR",
                "content": "api_key=credential-material-must-be-rejected",
            },
        ),
    ]
    with pytest.raises(ValueError):
        store.publish_supervisor(run["id"], "output-fixture", messages)
    assert not store.history(session_id(1, "Q01"))
    assert store.run(run["id"])["status"] == "RUNNING"


def test_research_bytes_make_completed_review_inapplicable(rig):
    app = rig
    run = asyncio.run(review(app))
    snap = S.snapshot_for(app, app.store.request(run["id"]))
    assert not S.is_stale(app, snap)
    p = app.repository.root / "data/round_01/research/q02_synthetic.qmd"
    p.write_text(p.read_text() + "\nNew synthetic source vintage.\n")
    assert S.is_stale(app, snap)
    assert S.dashboard(app, 1)["ready_count"] == 0
    with pytest.raises(ValueError, match="stale"):
        asyncio.run(S.follow_ups(app, 1, run["id"]))


def test_q09_ai_forecast_follow_up_uses_normal_audited_bridge(rig):
    app = rig

    def change(output):
        row = next(q for q in output["questions"] if q["question_id"] == "Q09")
        row.update(
            status="MORE_RESEARCH",
            rationale="Missing exact-cutoff distribution",
            follow_up="Estimate the AP-called seat distribution using neutral evidence, AP timing and uncertainty.",
        )
        return output

    app.runtime.output = change

    async def scenario():
        run = await review(app)
        row = next(
            q for q in S.dashboard(app, 1)["questions"] if q["question_id"] == "Q09"
        )
        assert row["status"] == "MORE_RESEARCH" and row["follow_up"]
        instruction = app.store.history(session_id(1, "Q09"))[-1]
        assert (
            instruction["actor"] == "ASTRA_SUPERVISOR"
            and instruction["role"] == "assistant"
        )
        jobs = await S.follow_ups(app, 1, run["id"])
        q09 = next(j for j in jobs if j["target"] == "Q09")
        again = await S.follow_ups(app, 1, run["id"])
        assert {j["id"] for j in jobs} == {j["id"] for j in again}
        from marketmind_orchestrator.runtime.runs import execute

        await execute(app, q09["id"])
        assert app.store.run(q09["id"])["status"] == "COMPLETED"
        assert (
            app.store.history(session_id(1, "Q09"))[-1]["actor"]
            == "QUESTION_RESEARCH_AGENT"
        )
        assert not app.workflow.get_approvals(1)

    asyncio.run(scenario())


def test_corrupt_snapshot_replaces_ready_dashboard_with_explicit_incomplete(rig):
    app = rig
    run = asyncio.run(review(app))
    token = app.store.request(run["id"])["snapshot_id"]
    path = app.store.root / "snapshots" / (token.replace(":", "-") + ".json")
    path.write_text("{corrupt")
    d = S.dashboard(app, 1)
    assert d["ready_count"] == 0 and not d["all_ready"]
    assert len(d["questions"]) == 10
    assert all(
        q["status"] == "SUPERVISOR_INCOMPLETE" and not q["applicable"]
        for q in d["questions"]
    )


def test_all_ten_can_be_ready_without_participant_electoral_input(rig):
    app = rig

    def ready(output):
        for row in output["questions"]:
            row.update(
                status="READY_FOR_HUMAN_REVIEW",
                rationale="Synthetic mature evidence and uncertainty inspected",
                follow_up=None,
            )
        return output

    app.runtime.output = ready
    asyncio.run(review(app))
    d = S.dashboard(app, 1)
    assert d["all_ready"] and d["ready_count"] == 10
    assert (
        next(q for q in d["questions"] if q["question_id"] == "Q09")["status"]
        == "READY_FOR_HUMAN_REVIEW"
    )
    assert not app.workflow.get_approvals(1)


def test_q09_unreadable_still_fails_closed(rig, monkeypatch):
    app = rig
    original = app.context

    def context(number, qid):
        if qid == "Q09":
            raise ValueError("Missing exact-cutoff evidence")
        return original(number, qid)

    monkeypatch.setattr(app, "context", context)
    asyncio.run(review(app))
    q = next(q for q in S.dashboard(app, 1)["questions"] if q["question_id"] == "Q09")
    assert q["status"] == "SUPERVISOR_INCOMPLETE"
    assert not app.workflow.get_approvals(1)
