"""Real application reconstruction from private persisted stores."""

import asyncio
from marketmind_orchestrator.agents.common import AgentRole as Role
from marketmind_orchestrator.runtime.store import session_id
from .support import expand_round


def test_mixed_question_restart_preserves_independent_progress(harness):
    async def scenario(h):
        await h.activate()
        await h.chat("Q01")
        await h.approve_research("Q01")
        await h.approve_implementation("Q01")
        await h.chat("Q02", "Distinct Q02 evidence")
        await h.chat("Q03")
        preview = await h.post("/round/1/Q03/research/review", {})
        q = h.app.workflow.get_question(1, "Q03")
        h.app.workflow.mark_research_ready(
            1,
            "Q03",
            preview["version"],
            event_id=h.event_id(),
            expected_revision=q.revision,
        )
        await h.chat("Q07")
        await h.approve_research("Q07")
        # Publication/review serialization means an implementation in progress
        # and another awaiting review are deliberately not fabricated together.
        snapshot = h.app.workflow.get_snapshot(1)
        plan = h.app.core.get_plan(1)
        approvals = h.app.workflow.get_approvals(1)
        jobs = h.app.executor.jobs.records(1)
        lock = h.app.store.get("review_lock")
        calls = len(h.provider.calls)
        history = {
            q: h.app.store.history(session_id(1, q))
            for q in ("Q01", "Q02", "Q03", "Q07")
        }
        assert [q.state.value for q in snapshot.questions][:3] == [
            "READY_FOR_ALLOCATION",
            "RESEARCHING",
            "AWAITING_RESEARCH_APPROVAL",
        ]
        await h.restart()
        assert (
            h.app.workflow.get_snapshot(1) == snapshot
            and h.app.core.get_plan(1) == plan
        )
        assert (
            h.app.workflow.get_approvals(1) == approvals
            and h.app.executor.jobs.records(1) == jobs
        )
        assert h.app.store.get("review_lock") == lock
        for q, items in history.items():
            assert h.app.store.history(session_id(1, q)) == items
        dashboard = await h.get("/round/1")
        assert (
            dashboard["workflow"]["questions"]
            == snapshot.model_dump(mode="json")["questions"]
        )
        assert len(h.provider.calls) == calls
        await h.approve_implementation("Q07")
        assert (
            h.app.workflow.get_question(1, "Q07").state.value == "READY_FOR_ALLOCATION"
        )

    harness.run(scenario)


def test_interrupted_turn_restart_never_relaunches_without_retry(small_harness):
    async def scenario(h):
        await h.activate()
        hold = asyncio.Event()
        h.provider.holds[(Role.QUESTION_RESEARCH, "Q01")] = hold
        run = await h.chat("Q01", "Interrupted exact message", settle=False)
        for _ in range(100):
            if h.app.store.run(run["id"])["status"] == "RUNNING":
                break
            await asyncio.sleep(0)
        # Different question remains usable while this SDK request is running.
        assert (await h.chat("Q02", "Independent concurrent message", settle=False))[
            "status"
        ] in {"PENDING", "RUNNING", "COMPLETED"}
        await h.restart()
        calls = len(h.provider.calls)
        assert h.app.store.run(run["id"])["status"] == "INTERRUPTED"
        await h.app.dispatch(1)
        assert len(h.provider.calls) == calls
        history = h.app.store.history(session_id(1, "Q01"))
        assert len(history) == 1
        assert {key: history[0][key] for key in ("role", "content")} == {
            "role": "user",
            "content": "Interrupted exact message",
        }
        assert history[0]["actor"] == "HUMAN_PARTICIPANT"
        assert history[0]["provenance"]["run_id"] == run["id"]
        hold.set()
        await h.post("/run/" + run["id"] + "/retry", {})
        await h.settle()
        assert h.app.store.run(run["id"])["status"] == "COMPLETED"

    small_harness.run(scenario)


def test_round_and_question_sessions_are_distinct(small_harness):
    async def scenario(h):
        expand_round(h.repo_root, 2, 2)
        await h.activate(1)
        await h.activate(2)
        await h.chat("Q01", "Round one evidence", number=1)
        await h.chat("Q01", "Round two evidence", number=2)
        one = h.app.store.history(session_id(1, "Q01"))
        two = h.app.store.history(session_id(2, "Q01"))
        assert "Round one evidence" in str(one) and "Round two evidence" not in str(one)
        assert "Round two evidence" in str(two) and "Round one evidence" not in str(two)
        assert not h.app.store.history(session_id(1, "Q02"))
        assert not h.app.workflow.get_approvals(1) and not h.app.workflow.get_approvals(
            2
        )

    small_harness.run(scenario)
