"""Typed stream failures, real SDK retry and OAuth rotation across restart."""

import asyncio
import pytest
from marketmind_orchestrator.agents.common import AgentRole as Role
from marketmind_orchestrator.runtime.store import session_id

LIMIT = "subscription_sharing_usage_limit_exceeded"


@pytest.mark.parametrize(
    ("status", "body", "kind"),
    [
        (
            401,
            {"detail": "Direct identity admission failed"},
            "AUTH_RECONNECT_REQUIRED",
        ),
        (403, {"detail": "Serving policy restriction"}, "PLAN_PERMISSION_MISSING"),
        (
            503,
            {"detail": "Direct route temporarily unavailable"},
            "USAGE_AVAILABILITY_TEMPORARY",
        ),
        (
            403,
            {"error": {"code": "subscription_sharing_user_not_eligible"}},
            "USER_NOT_ELIGIBLE",
        ),
        (
            400,
            {
                "error": {
                    "code": "subscription_sharing_unsupported_capability",
                    "param": "tools",
                }
            },
            "UNSUPPORTED_PLAN_CAPABILITY",
        ),
        (
            403,
            {"error": {"code": "chatpass_v2_scope_not_authorized"}},
            "PLAN_PERMISSION_MISSING",
        ),
    ],
)
def test_direct_route_errors_do_not_retry_or_change_billing(
    small_harness, status, body, kind
):
    async def scenario(h):
        await h.activate()
        h.provider.script(Role.QUESTION_RESEARCH, "Q01", (status, body))
        run = await h.chat("Q01", "Preserve this failed message")
        assert run["failure_kind"] == kind and run["status"] != "COMPLETED"
        calls = len(h.provider.calls)
        await h.app.dispatch(1)
        assert len(h.provider.calls) == calls
        assert not h.app.workflow.get_approvals(1) and not h.app.executor.jobs.records(
            1
        )
        history = h.app.store.history(session_id(1, "Q01"))
        assert len(history) == 1
        assert {key: history[0][key] for key in ("role", "content")} == {
            "role": "user",
            "content": "Preserve this failed message",
        }
        assert history[0]["actor"] == "HUMAN_PARTICIPANT"

    small_harness.run(scenario)


@pytest.mark.parametrize("stage", ["triage", "question", "handoff", "allocation"])
def test_plan_limit_restart_and_explicit_retry(small_harness, stage):
    async def scenario(h):
        if stage == "triage":
            h.provider.script(Role.ROUND_DIRECTOR, None, LIMIT)
            await h.post("/round/1/initialize", {})
            await h.post("/round/1/start", {})
            await h.settle()
        else:
            await h.activate()
            if stage == "question":
                await h.chat("Q01", "Prior durable discussion")
                h.provider.script(Role.QUESTION_RESEARCH, "Q01", LIMIT)
                await h.chat("Q01", "Exact unanswered message")
            elif stage == "handoff":
                await h.chat("Q01")
                h.provider.script(Role.IMPLEMENTATION_HANDOFF, "Q01", LIMIT)
                await h.approve_research("Q01")
            else:
                h.provider.script(Role.ALLOCATION, None, LIMIT)
                await h.complete_questions(count=2)
        run = next(
            r
            for r in reversed(h.app.store.runs(1))
            if r["status"] == "PAUSED_USAGE_LIMIT"
        )
        workflow = h.app.workflow.get_snapshot(1)
        approvals = h.app.workflow.get_approvals(1)
        head = h.app.repository.snapshot().head_sha
        calls = len(h.provider.calls)
        history = h.app.store.history(run["session_id"]) if run["session_id"] else None
        assert h.app.gate.state == {"state": "PAUSED_USAGE_LIMIT"}
        assert h.app.store.request(run["id"])
        await h.restart()
        await h.app.dispatch(1, start_triage=True)
        assert (
            h.app.workflow.get_snapshot(1) == workflow
            and h.app.workflow.get_approvals(1) == approvals
        )
        assert (
            h.app.repository.snapshot().head_sha == head
            and len(h.provider.calls) == calls
        )
        if history is not None:
            assert h.app.store.history(run["session_id"]) == history
        if stage == "handoff":
            assert not h.app.executor.jobs.records(1)
        if stage == "allocation":
            assert h.app.store.get("allocation:1") is None
        await h.post("/run/" + run["id"] + "/retry", {})
        await h.settle()
        assert h.app.store.run(run["id"])["status"] == "COMPLETED"
        assert h.app.gate.state["state"] == "AVAILABLE"
        assert len([r for r in h.app.store.runs(1) if r["id"] == run["id"]]) == 1
        if stage == "question":
            items = h.app.store.history(session_id(1, "Q01"))
            assert (
                len(
                    [
                        i
                        for i in items
                        if i.get("role") == "user"
                        and i["content"] == "Exact unanswered message"
                    ]
                )
                == 1
            )
            assert len([i for i in items if i.get("role") == "assistant"]) == 2

    small_harness.run(scenario)


@pytest.mark.parametrize(
    "terminal", ["closed", "incomplete", "server_error", "network", "malformed"]
)
def test_nonterminal_or_failed_output_never_completes_history(small_harness, terminal):
    async def scenario(h):
        await h.activate()
        h.provider.script(Role.QUESTION_RESEARCH, "Q01", terminal)
        # Malformed structured output is tested at the triage boundary below.
        if terminal == "malformed":
            await h.post("/round/2/initialize", {}, expected=409)
            h.provider.script(Role.IMPLEMENTATION_HANDOFF, "Q01", "malformed")
            await h.chat("Q01")
            await h.approve_research("Q01")
            assert (
                h.app.workflow.get_question(1, "Q01").state.value
                == "HANDOFF_IN_PROGRESS"
            )
            assert not h.app.executor.jobs.records(1)
        else:
            run = await h.chat("Q01", "Must remain unanswered")
            assert run["status"] != "COMPLETED"
            history = h.app.store.history(session_id(1, "Q01"))
            assert [i["role"] for i in history] == ["user"]
            await h.post("/round/1/Q01/research/review", {}, expected=409)

    small_harness.run(scenario)


def test_global_limit_stops_new_requests_without_paid_fallback(small_harness):
    async def scenario(h):
        await h.activate()
        h.provider.script(Role.QUESTION_RESEARCH, "Q01", LIMIT)
        await h.chat("Q01")
        calls = len(h.provider.calls)
        run = await h.chat("Q02")
        assert run["status"] == "PAUSED_USAGE_LIMIT" and len(h.provider.calls) == calls
        assert "reset" not in str(h.app.gate.state)
        assert not h.app.executor.jobs.records(1)

    small_harness.run(scenario)


def test_concurrent_requests_refresh_once_and_rotate_token(small_harness):
    async def scenario(h):
        await h.activate()
        account = h.app.oauth.account
        bundle = h.credentials.get(account["credential_id"])
        bundle["expires_at"] = 0
        h.credentials.put(account["credential_id"], bundle)
        before = len(
            [
                r
                for r in h.provider.auth_calls
                if b"grant_type=refresh_token" in r.content
            ]
        )
        runs = await asyncio.gather(h.chat("Q01"), h.chat("Q02"))
        assert all(r["status"] == "COMPLETED" for r in runs)
        refresh = [
            r for r in h.provider.auth_calls if b"grant_type=refresh_token" in r.content
        ]
        assert len(refresh) == before + 1
        latest = h.credentials.get(account["credential_id"])
        assert (
            latest["refresh_token"] != bundle["refresh_token"]
            and latest["access_token"] == h.provider.access
        )

    small_harness.run(scenario)


@pytest.mark.parametrize(
    "error",
    ["invalid_grant", "refresh_token_invalidated", "temporary_error", "network"],
)
def test_auth_failure_preserves_work_and_reconnects_or_retries(small_harness, error):
    async def scenario(h):
        await h.activate()
        await h.chat("Q01", "Saved earlier turn")
        account = h.app.oauth.account
        bundle = h.credentials.get(account["credential_id"])
        bundle["expires_at"] = 0
        h.credentials.put(account["credential_id"], bundle)
        h.provider.refresh_error = error
        run = await h.chat("Q01", "Saved failing turn")
        saved = h.app.store.history(session_id(1, "Q01"))
        terminal = error in {"invalid_grant", "refresh_token_invalidated"}
        assert run["failure_kind"] == (
            "AUTH_RECONNECT_REQUIRED"
            if terminal
            else "USAGE_AVAILABILITY_TEMPORARY"
            if error == "temporary_error"
            else "TRANSIENT_NETWORK_ERROR"
        )
        assert bool(h.credentials.get(account["credential_id"])) != terminal
        await h.restart()
        assert h.app.store.history(session_id(1, "Q01")) == saved
        h.provider.refresh_error = None
        if terminal:
            await h.signin()
        await h.post("/run/" + run["id"] + "/retry", {})
        await h.settle()
        assert h.app.store.run(run["id"])["status"] == "COMPLETED"
        assert (
            len(
                [
                    i
                    for i in h.app.store.history(session_id(1, "Q01"))
                    if i.get("role") == "user" and i["content"] == "Saved failing turn"
                ]
            )
            == 1
        )

    small_harness.run(scenario)


@pytest.mark.parametrize(
    ("code", "status"),
    [
        (LIMIT, "PAUSED_USAGE_LIMIT"),
        ("subscription_sharing_usage_unavailable", "PAUSED_TEMPORARY"),
        ("server_error", "FAILED"),
    ],
)
def test_sdk_raw_sse_errors_preserve_gate_and_hide_body(small_harness, code, status):
    async def scenario(h):
        await h.activate()
        h.provider.script(Role.QUESTION_RESEARCH, "Q01", "raw_sse:" + code)
        run = await h.chat("Q01", "Keep the unanswered research safe")
        assert run["status"] == status
        artifact = h.app.store.root / "agent_runs" / run["id"] / "error.json"
        assert "private-provider-message" not in artifact.read_text()
        assert not h.app.workflow.get_approvals(1)
        assert not h.app.executor.jobs.records(1)
        assert [i["role"] for i in h.app.store.history(session_id(1, "Q01"))] == [
            "user"
        ]

    small_harness.run(scenario)
