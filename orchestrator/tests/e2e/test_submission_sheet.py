"""Configured mechanics and durable participant answers govern export."""

import pytest
from marketmind_orchestrator.agents.outputs import AllocationOutput
from marketmind_orchestrator.runtime.allocation import validate_final


@pytest.mark.parametrize(
    "case", ["increment", "unknown", "conditional", "review", "bankroll", "coverage"]
)
def test_final_allocation_rejects_invalid_mechanics(small_harness, case):
    async def scenario(h):
        await h.activate()
        data = dict(
            round_number=1,
            readiness="FINAL_ALLOCATION_READY",
            recommended_allocation=[
                dict(question_id=q, proposed_stake=1000, reasoning="Synthetic")
                for q in ("Q01", "Q02")
            ],
        )
        if case == "increment":
            for p in data["recommended_allocation"]:
                p["proposed_stake"] = 875
        elif case in {"unknown", "conditional"}:
            data["mechanics"] = [
                dict(
                    mechanic="Required staking rule",
                    status=case.upper(),
                    allocation_effect="Required to validate final stakes",
                )
            ]
        elif case == "review":
            data["recommended_allocation"][0]["forecast_review_required"] = True
        elif case == "bankroll":
            data["recommended_allocation"][0]["proposed_stake"] = 1250
        else:
            data["recommended_allocation"].pop()
        with pytest.raises(ValueError):
            validate_final(h.app, 1, AllocationOutput.model_validate(data))
        assert not h.app.workflow.get_approvals(1)

    small_harness.run(scenario)


@pytest.mark.parametrize("case", ["missing_answer", "stale_head", "reopened_question"])
def test_submission_sheet_blocks_missing_answer_or_stale_authority(small_harness, case):
    async def scenario(h):
        if case == "missing_answer":
            from .support import expand_round

            expand_round(h.repo_root, 1, 2, missing="Q02")
        await h.activate()
        await h.complete_questions(count=2)
        await h.approve_allocation()
        if case == "stale_head":
            from conftest import fixture_commit

            (h.repo_root / "README.md").write_text("Changed authoritative baseline")
            fixture_commit(h.repo_root)
        elif case == "reopened_question":
            q = h.app.workflow.get_question(1, "Q01")
            await h.post(
                "/round/1/Q01/research/reopen",
                {
                    "revision": q.revision,
                    "reason": "Material new evidence",
                    "event_id": h.event_id(),
                },
            )
            assert h.app.workflow.get_round(1).state.value == "QUESTIONS_ACTIVE"
            assert len(h.app.workflow.get_approvals(1)) == 5
        response = await h.client.get("/api/round/1/submission-sheet")
        assert response.status_code == 409
        assert (
            "Q02" in response.text
            if case == "missing_answer"
            else "HEAD" in response.text
            if case == "stale_head"
            else "approved allocation" in response.text
        )

    small_harness.run(scenario)
