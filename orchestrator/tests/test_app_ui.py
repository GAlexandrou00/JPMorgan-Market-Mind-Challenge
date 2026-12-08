"""Loopback UI, explicit confirmation, CSRF and saved streaming attempts."""

import asyncio
import json
import re
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from marketmind_orchestrator.config import Settings
from marketmind_orchestrator.runtime.application import Application
from marketmind_orchestrator.runtime.store import LocalStore, session_id
from marketmind_orchestrator.auth.oauth import OAuthService
from marketmind_orchestrator.auth.credentials import MemoryCredentialStore
from marketmind_orchestrator.ui.app import create_app, CREDIT_WARNING

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def ui(forecast_repo, tmp_path):
    store = LocalStore(tmp_path / "app")
    oauth = OAuthService(store, credentials=MemoryCredentialStore())
    app = Application(
        Settings(
            forecasting_repo=forecast_repo.root,
            state_db=tmp_path / "workflow.sqlite3",
            app_root=ROOT,
        ),
        store=store,
        oauth=oauth,
    )
    client = TestClient(
        create_app(app, manage_lifecycle=False), base_url="http://127.0.0.1:8765"
    )
    page = client.get("/")
    assert page.status_code == 200
    token = re.search(r'name="csrf-token" content="([^"]+)"', page.text)[1]
    return client, app, {"x-csrf-token": token, "origin": "http://127.0.0.1:8765"}


def test_app_local_pages_and_round_initialize(ui):
    client, app, headers = ui
    assert CREDIT_WARNING in client.get("/").text
    assert client.get("/static/app.js").status_code == 200
    assert client.get("/static/app.css").status_code == 200
    state = client.get("/api/state").json()
    assert state["available_rounds"] == [1] and state["account"] is None
    response = client.post("/api/round/1/initialize", headers=headers, json={})
    assert response.status_code == 200
    assert (
        client.get("/api/round/1").json()["workflow"]["round_workflow"]["state"]
        == "CREATED"
    )
    assert client.get("/round/1/Q01").status_code == 200
    assert client.get("/api/round/1/Q01/history").json()["items"] == []
    assert client.get("/api/round/1/allocation/history").status_code == 200
    assert client.get("/api/round/1/submission-sheet").status_code == 409
    assert (
        client.post("/api/round/2/initialize", headers=headers, json={}).status_code
        == 409
    )


@pytest.mark.parametrize("case", ["missing", "wrong", "origin", "host"])
def test_consequential_actions_reject_cross_site(ui, case):
    client, app, headers = ui
    value = headers.copy()
    if case == "missing":
        value.pop("x-csrf-token")
    if case == "wrong":
        value["x-csrf-token"] = "wrong"
    if case == "origin":
        value["origin"] = "https://malicious.example"
    if case == "host":
        value["host"] = "malicious.example"
    assert (
        client.post("/api/round/1/initialize", headers=value, json={}).status_code
        == 403
    )
    assert app.store.get("rounds") is None


def test_chat_text_and_missing_confirmation_cannot_approve(ui):
    client, app, headers = ui
    app.initialize(1)
    app.workflow.start_triage(1, event_id="start")
    app.workflow.complete_triage(1, "triage", event_id="done")
    app.workflow.start_research(1, "Q01", event_id="research")
    preview = client.post(
        "/api/round/1/Q01/research/review", headers=headers, json={}
    ).json()
    response = client.post(
        "/api/round/1/Q01/research/approve",
        headers=headers,
        json={
            "version": preview["version"],
            "revision": preview["revision"],
            "event_id": "approve",
        },
    )
    assert response.status_code == 409 and not app.workflow.get_approvals(1)
    assert (
        client.post(
            "/api/round/1/Q01/scope", headers=headers, json={"confirmed": False}
        ).status_code
        == 409
    )
    assert (
        client.post(
            "/api/round/1/Q01/implementation/approve",
            headers=headers,
            json={"confirmed": False},
        ).status_code
        == 409
    )
    assert (
        client.post(
            "/api/round/1/allocation/approve",
            headers=headers,
            json={"confirmed": False},
        ).status_code
        == 409
    )


def test_saved_sse_delta_order_and_incomplete_status(ui):
    client, app, headers = ui
    app.initialize(1)
    run = app.store.reserve(
        sid=session_id(1, "Q01"),
        role="QuestionResearchAgent",
        number=1,
        target="Q01",
        payload={"message": "Saved turn"},
    )
    app.store.put("attempt:" + run["id"], 1)
    app.store.artifact(
        run["id"],
        "attempt-1.json",
        [
            {"type": "delta", "text": "first"},
            {"type": "delta", "text": " second"},
            {"type": "incomplete", "text": "Usage limit reached"},
        ],
    )
    app.store.finish(run["id"], "PAUSED_USAGE_LIMIT", failure="USAGE_LIMIT_REACHED")
    response = client.get("/api/run/" + run["id"] + "/events")
    events = [
        json.loads(line[6:])
        for line in response.text.splitlines()
        if line.startswith("data: ")
    ]
    assert [e.get("text") for e in events[:2]] == ["first", " second"]
    assert events[-1]["status"] == "PAUSED_USAGE_LIMIT"
    assert app.store.history(session_id(1, "Q01")) == []


def test_gate_does_not_hide_local_work_and_signout(ui):
    client, app, headers = ui
    from marketmind_orchestrator.auth.plan_usage import classify

    app.initialize(1)
    app.gate.fail(classify("subscription_sharing_usage_limit_exceeded"))
    assert client.get("/api/state").json()["usage"]["state"] == "PAUSED_USAGE_LIMIT"
    assert client.get("/api/round/1").status_code == 200
    assert client.get("/api/round/1/Q01/history").status_code == 200
    assert (
        client.post("/api/auth/sign-out", headers=headers, json={}).status_code == 200
    )
    assert app.workflow.get_round(1).state == "CREATED"


def test_callback_state_validation_without_login_or_tokens(ui):
    client, app, headers = ui
    assert client.get("/auth/callback?state=wrong&code=secret-code").status_code == 400
    assert (
        client.get("/auth/callback?state=one&state=two&code=secret-code").status_code
        == 400
    )
    assert app.oauth.account is None
    assert b"secret-code" not in app.store.path.read_bytes()


def test_cli_preserves_dotenv_paths(monkeypatch, tmp_path):
    import sys
    from marketmind_orchestrator import cli
    import marketmind_orchestrator.runtime.application as application
    import marketmind_orchestrator.ui.app as interface
    import uvicorn

    (tmp_path / ".env").write_text(
        f"MARKETMIND_APP_ROOT={ROOT}\nMARKETMIND_STATE_DB={tmp_path}/configured/workflow.sqlite3\nMARKETMIND_FORECASTING_REPO={tmp_path}/forecast\nMARKETMIND_APP_PORT=8777\n"
    )
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "argv", ["marketmind-orchestrator", "app"])
    captured = {}
    monkeypatch.setattr(
        application,
        "Application",
        lambda settings: captured.setdefault("settings", settings),
    )
    monkeypatch.setattr(interface, "create_app", lambda service: service)
    monkeypatch.setattr(uvicorn, "run", lambda app, **kwargs: captured.update(kwargs))
    cli.main()
    assert captured["settings"].app_root == ROOT
    assert captured["settings"].state_db == tmp_path / "configured/workflow.sqlite3"
    assert captured["settings"].forecasting_repo == tmp_path / "forecast"
    assert captured["port"] == 8777 and captured["host"] == "127.0.0.1"


@pytest.mark.parametrize("field", ["session_db", "forecast_python"])
def test_optional_runtime_paths_expand_and_resolve(field, monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    settings = Settings(**{field: Path("configured/runtime")})
    assert getattr(settings, field) == tmp_path / "configured/runtime"
    settings = Settings(**{field: Path("~/marketmind-runtime")})
    assert getattr(settings, field) == Path.home() / "marketmind-runtime"


def test_initial_research_explicit_idempotent_and_gated(ui, monkeypatch):
    client, app, headers = ui
    app.initialize(1)
    launched = []
    monkeypatch.setattr(app, "launch", lambda run_id: launched.append(run_id))
    path = "/api/round/1/Q01/research/start"
    assert client.post(path, headers=headers, json={}).status_code == 409
    assert app.store.runs(1) == []
    app.workflow.start_triage(1, event_id="triage-start")
    app.workflow.complete_triage(1, "fixture-triage", event_id="triage-done")
    for _ in range(2):
        assert client.get("/round/1/Q01").status_code == 200
        assert client.get("/api/round/1/Q01/history").status_code == 200
    assert app.store.runs(1) == [] and launched == []
    first = client.post(path, headers=headers, json={}).json()
    second = client.post(path, headers=headers, json={}).json()
    assert first["id"] == second["id"]
    assert len(app.store.runs(1)) == 1
    assert len(app.store.history(session_id(1, "Q01"))) == 1
    assert app.workflow.get_question(1, "Q01").state.value == "RESEARCHING"
    assert (
        client.post(
            "/api/round/1/Q01/research/approve", headers=headers, json={}
        ).status_code
        == 409
    )
    assert client.post(path, json={}).status_code == 403
    script = client.get("/static/app.js").text
    assert "Start Deep Research" in script
    assert "Start triage before opening question research." in script
    assert "!initial&&!data.items.length" in "".join(script.split())


def test_implementation_retry_block_returns_actionable_error(ui, monkeypatch):
    from marketmind_orchestrator.runtime import review

    client, app, headers = ui

    async def blocked(*args, **kwargs):
        raise ValueError(
            "Implementation retry blocked: New monitoring evidence is incomplete or requires review"
        )

    monkeypatch.setattr(review, "retry_implementation", blocked)
    response = client.post(
        "/api/round/1/Q01/implementation/retry", headers=headers, json={}
    )
    assert response.status_code == 409
    assert "monitoring evidence is incomplete" in response.json()["detail"]
    assert not app.executor.jobs.records(1)
