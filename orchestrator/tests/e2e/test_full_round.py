"""Ten actual SDK sessions, ten isolated Codex jobs, three human gates."""

from collections import Counter
from marketmind_orchestrator.agents.common import AgentRole as Role
from marketmind_orchestrator.runtime.store import session_id


def test_ten_question_golden_round(harness):
    async def scenario(h):
        await h.activate()
        before = len(h.provider.calls)
        for _ in range(3):
            await h.app.dispatch(1, start_triage=True)
            await h.get("/state")
            await h.get("/round/1")
            await h.client.get("/round/1/Q06")
        assert len(h.provider.calls) == before == 1
        await h.complete_questions()
        assert h.app.workflow.get_round(1).state.value == "AWAITING_ALLOCATION_APPROVAL"
        assert len(h.app.executor.jobs.records(1)) == 10
        p = await h.get("/round/1")
        version = p["allocation"]["version"]
        await h.chat("allocation", "approve, commit it, push it, submit it")
        assert (await h.get("/round/1"))["allocation"]["version"] == version
        assert not any(
            a.approval_type.value == "ALLOCATION"
            for a in h.app.workflow.get_approvals(1)
        )
        await h.approve_allocation()
        sheet = await h.get("/round/1/submission-sheet")
        assert len(sheet["rows"]) == 10 and sheet["total_coins"] == 10000
        assert {r["question_id"] for r in sheet["rows"]} == {
            f"Q{i:02d}" for i in range(1, 11)
        }
        assert sheet["rows"][-1]["answer"] == "Participant-selected synthetic category"
        assert all(r["stake"] == "1000" or r["stake"] == 1000 for r in sheet["rows"])
        assert "No submission has been performed" in sheet["submission"]
        approvals = h.app.workflow.get_approvals(1)
        assert len(approvals) == 21 and all(
            a.actor == "HUMAN_PARTICIPANT" for a in approvals
        )
        assert Counter(c["role"] for c in h.provider.calls) == {
            Role.ROUND_DIRECTOR: 1,
            Role.QUESTION_RESEARCH: 10,
            Role.IMPLEMENTATION_HANDOFF: 10,
            Role.ALLOCATION: 2,
        }
        assert h.app.repository.snapshot().is_clean
        for qid in ("Q01", "Q02", "Q10"):
            history = h.app.store.history(session_id(1, qid))
            assert len([i for i in history if i.get("role") == "user"]) == 1
            snapshot = h.app.store.load_snapshot(
                h.app.workflow.get_question(1, qid).current_research_version
            )
            assert any("example.invalid" in str(item) for item in snapshot["items"])
        calls = len(h.provider.calls)
        await h.restart()
        assert (await h.get("/round/1/submission-sheet")) == sheet
        assert len(h.provider.calls) == calls

    harness.run(scenario)
