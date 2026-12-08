"""Actual SDK + HTTP boundary, no OpenAI calls or server memory."""

import asyncio
import json
from pathlib import Path
import httpx2 as httpx
import pytest
from marketmind_orchestrator.runtime.agents import AgentRuntime, UNSUPPORTED
from marketmind_orchestrator.runtime.skills import materialize
from marketmind_orchestrator.runtime.tools import tools_for
from marketmind_orchestrator.agents import AGENT_SPECS
from marketmind_orchestrator.agents.common import AgentRole as Role
from marketmind_orchestrator.agents.outputs import (
    RoundTriageOutput,
    ImplementationHandoffOutput,
    AllocationOutput,
)
from marketmind_orchestrator.auth.plan_usage import PlanFailure, FailureKind

ROOT = Path(__file__).resolve().parents[1]


def sse(text="Completed answer", *, failure=None):
    message = dict(
        id="msg_fixture",
        type="message",
        role="assistant",
        status="completed",
        content=[dict(type="output_text", text=text, annotations=[])],
    )
    response = dict(
        id="resp_fixture",
        object="response",
        created_at=1,
        status="completed",
        model="fixture-model",
        output=[message],
        parallel_tool_calls=False,
        tool_choice="auto",
        tools=[],
        usage=dict(input_tokens=12, output_tokens=4, total_tokens=16),
        error=None,
        incomplete_details=None,
    )
    events = [
        dict(
            type="response.created",
            response=response | {"status": "in_progress", "output": []},
        ),
        dict(
            type="response.output_item.added",
            output_index=0,
            item=message | {"status": "in_progress", "content": []},
        ),
        dict(
            type="response.content_part.added",
            item_id="msg_fixture",
            output_index=0,
            content_index=0,
            part=dict(type="output_text", text="", annotations=[]),
        ),
        dict(
            type="response.output_text.delta",
            item_id="msg_fixture",
            output_index=0,
            content_index=0,
            delta=text,
        ),
        dict(
            type="response.output_text.done",
            item_id="msg_fixture",
            output_index=0,
            content_index=0,
            text=text,
        ),
        dict(
            type="response.content_part.done",
            item_id="msg_fixture",
            output_index=0,
            content_index=0,
            part=message["content"][0],
        ),
        dict(type="response.output_item.done", output_index=0, item=message),
    ]
    if failure:
        events.append(
            dict(
                type="response.failed",
                response=response
                | {
                    "status": "failed",
                    "error": {"code": failure, "message": "Fixture failure"},
                },
            )
        )
    else:
        events.append(dict(type="response.completed", response=response))
    for index, event in enumerate(events):
        event["sequence_number"] = index
    return "".join(
        "event: " + e["type"] + "\ndata: " + json.dumps(e) + "\n\n" for e in events
    )


class FakeOAuth:
    async def access_token(self):
        return "OAUTH_ONLY_TOKEN"


@pytest.mark.parametrize("role", list(Role))
def test_all_roles_actual_requests_stream_and_omit_unsupported(
    forecast_repo, monkeypatch, role
):
    monkeypatch.setenv("OPENAI_API_KEY", "PAID_KEY_MUST_NOT_BE_USED")
    monkeypatch.setenv(
        "OPENAI_CUSTOM_HEADERS", "Authorization: Bearer PAID_KEY_MUST_NOT_BE_USED"
    )
    calls = []
    outputs = {
        Role.ROUND_DIRECTOR: RoundTriageOutput(round_number=1).model_dump(mode="json"),
        Role.IMPLEMENTATION_HANDOFF: ImplementationHandoffOutput(
            round_number=1,
            question_id="Q01",
            readiness="READY",
            implementation_spec="Implement approved evidence",
        ).model_dump(mode="json"),
        Role.ALLOCATION: AllocationOutput(
            round_number=1, readiness="NOT_READY_COMPETITION_MECHANIC_UNRESOLVED"
        ).model_dump(mode="json"),
    }

    def handle(request):
        calls.append(request)
        if request.url.path == "/v1/models":
            return httpx.Response(
                200,
                json={
                    "models": [
                        {
                            "slug": "fixture-model",
                            "display_name": "Fixture",
                            "visibility": "list",
                        }
                    ]
                },
            )
        text = json.dumps(outputs[role]) if role in outputs else "Completed answer"
        return httpx.Response(
            200, headers={"content-type": "text/event-stream"}, content=sse(text)
        )

    runtime = AgentRuntime(
        FakeOAuth(),
        forecast_repo,
        ROOT / "skills",
        model="fixture-model",
        transport=httpx.MockTransport(handle),
    )
    context = (
        forecast_repo.get_question_context(1, "Q01").model_dump(mode="json")
        if role in {Role.QUESTION_RESEARCH, Role.IMPLEMENTATION_HANDOFF}
        else None
    )
    result = asyncio.run(
        runtime.run(
            role,
            number=1,
            target="Q01" if context else None,
            payload={"tool_context": context} if context else {},
            history=[
                {"role": "user", "content": "Prior turn"},
                {"role": "assistant", "content": "Prior answer"},
                {"role": "user", "content": "New question"},
            ],
        )
    )
    assert result["output"] == outputs.get(role, "Completed answer")
    request = calls[-1]
    body = json.loads(request.content)
    assert (
        request.url.path == "/v1/responses"
        and request.headers["authorization"] == "Bearer OAUTH_ONLY_TOKEN"
    )
    assert (
        body["store"] is False
        and body["stream"] is True
        and not UNSUPPORTED & body.keys()
    )
    assert len(body["input"]) == 3 and body["input"][0]["content"] == "Prior turn"
    assert "text" in body if role != Role.QUESTION_RESEARCH else True
    types = {t["type"] for t in body["tools"]}
    assert ("web_search" in types) == (
        role in {Role.ROUND_DIRECTOR, Role.QUESTION_RESEARCH}
    )
    assert "namespace" in types and "function" not in types
    assert result["usage"]["total_tokens"] == 16
    assert set(result["skills"]) == set(
        next(s.required_skills for s in AGENT_SPECS if s.role == role)
    )


@pytest.mark.parametrize(
    "failure,kind",
    [
        ("subscription_sharing_usage_limit_exceeded", FailureKind.USAGE_LIMIT_REACHED),
        (
            "subscription_sharing_usage_unavailable",
            FailureKind.USAGE_AVAILABILITY_TEMPORARY,
        ),
    ],
)
def test_partial_stream_failure_is_typed(forecast_repo, failure, kind):
    def handle(request):
        if request.url.path.endswith("/models"):
            return httpx.Response(
                200, json={"models": [{"slug": "fixture-model", "visibility": "list"}]}
            )
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream"},
            content=sse("partial", failure=failure),
        )

    runtime = AgentRuntime(
        FakeOAuth(),
        forecast_repo,
        ROOT / "skills",
        model="fixture-model",
        transport=httpx.MockTransport(handle),
    )
    events = []

    async def emit(event):
        events.append(event)

    with pytest.raises(PlanFailure) as error:
        asyncio.run(
            runtime.run(
                Role.QUESTION_RESEARCH,
                number=1,
                target="Q01",
                payload={
                    "tool_context": forecast_repo.get_question_context(
                        1, "Q01"
                    ).model_dump(mode="json")
                },
                emit=emit,
            )
        )
    assert error.value.kind == kind and any(e["type"] == "delta" for e in events)


def test_skill_materialization_has_exact_role_sets_and_fresh_hashes(tmp_path):
    import shutil

    root = tmp_path / "skills"
    shutil.copytree(ROOT / "skills", root)
    for spec in AGENT_SPECS:
        text, hashes = materialize(spec, root)
        assert set(hashes) == set(spec.required_skills)
        assert text
    spec = AGENT_SPECS[0]
    _, before = materialize(spec, root)
    path = root / spec.required_skills[0] / "SKILL.md"
    path.write_text(path.read_text() + "\nFixture clarification.\n")
    _, after = materialize(spec, root)
    assert before != after


def test_repository_tool_refuses_other_question_and_host_files(forecast_repo):
    spec = next(s for s in AGENT_SPECS if s.role == Role.QUESTION_RESEARCH)
    tools = tools_for(
        spec,
        forecast_repo,
        1,
        "Q01",
        context=forecast_repo.get_question_context(1, "Q01"),
    )
    tool = next(
        t for t in tools if getattr(t, "name", "") == "read_forecasting_artifact"
    )

    # SDK function errors remain tool errors, never produce read results.
    async def scenario():
        for path in [
            "../outside",
            "/etc/passwd",
            ".git/config",
            ".env",
            "data/round_01/research/q02_gdp.qmd",
        ]:
            from agents.tool_context import ToolContext

            value = await tool.on_invoke_tool(
                ToolContext(
                    context=None,
                    tool_name=tool.name,
                    tool_call_id="fixture",
                    tool_arguments=json.dumps({"path": path}),
                ),
                json.dumps({"path": path}),
            )
            assert (
                "error" in value.lower()
                or "outside" in value.lower()
                or "escapes" in value.lower()
            )

    asyncio.run(scenario())


def test_sdk_session_adapter_replays_persistent_history(forecast_repo, tmp_path):
    from marketmind_orchestrator.runtime.sessions import AttemptSession
    from marketmind_orchestrator.runtime.store import LocalStore, session_id

    store = LocalStore(tmp_path / "sessions")
    sid = store.register(1, "Q01", Role.QUESTION_RESEARCH)
    store.append(sid, "first", {"role": "user", "content": "Prior question"})
    store.append(sid, "reply", {"role": "assistant", "content": "Prior answer"})
    store.append(sid, "new", {"role": "user", "content": "Current question"})
    calls = []

    def handle(request):
        calls.append(request)
        if request.url.path.endswith("/models"):
            return httpx.Response(
                200, json={"models": [{"slug": "fixture-model", "visibility": "list"}]}
            )
        return httpx.Response(
            200, headers={"content-type": "text/event-stream"}, content=sse()
        )

    runtime = AgentRuntime(
        FakeOAuth(),
        forecast_repo,
        ROOT / "skills",
        model="fixture-model",
        transport=httpx.MockTransport(handle),
    )
    session = AttemptSession(LocalStore(store.root), sid)
    result = asyncio.run(
        runtime.run(
            Role.QUESTION_RESEARCH,
            number=1,
            target="Q01",
            payload={
                "tool_context": forecast_repo.get_question_context(1, "Q01").model_dump(
                    mode="json"
                )
            },
            discussion=True,
            session=session,
        )
    )
    body = json.loads(calls[-1].content)
    assert [i["content"] for i in body["input"]] == [
        "Prior question",
        "Prior answer",
        "Current question",
    ]
    # SDK mutation is staged, never a partial durable answer.
    assert len(store.history(sid)) == 3 and session.staged
    assert result["output"] == "Completed answer"


@pytest.mark.parametrize("key", ["temperature", "previous_response_id", "extra_body"])
def test_request_adapter_rejects_incompatible_settings(key):
    from agents import ModelSettings
    from marketmind_orchestrator.runtime.agents import (
        PlanResponsesModel,
        OAuthOpenAIClient,
    )

    client = OAuthOpenAIClient(api_key="fixture-oauth")
    model = PlanResponsesModel("fixture-model", client, FakeOAuth())
    settings = ModelSettings(
        store=False,
        temperature=0.2 if key == "temperature" else None,
        extra_body={"store": True} if key == "extra_body" else None,
    )
    with pytest.raises(PlanFailure):
        model._build_response_create_kwargs(
            system_instructions="Current instructions",
            input=[],
            model_settings=settings,
            tools=[],
            output_schema=None,
            handoffs=[],
            previous_response_id="resp_old" if key == "previous_response_id" else None,
            stream=True,
        )
    asyncio.run(client.close())


def test_request_adapter_refuses_nonstreaming():
    from agents import ModelSettings
    from marketmind_orchestrator.runtime.agents import (
        PlanResponsesModel,
        OAuthOpenAIClient,
    )

    client = OAuthOpenAIClient(api_key="fixture-oauth")
    model = PlanResponsesModel("fixture-model", client, FakeOAuth())
    with pytest.raises(PlanFailure):
        model._build_response_create_kwargs(
            system_instructions="Current instructions",
            input=[],
            model_settings=ModelSettings(store=False),
            tools=[],
            output_schema=None,
            handoffs=[],
            stream=False,
        )
    asyncio.run(client.close())
