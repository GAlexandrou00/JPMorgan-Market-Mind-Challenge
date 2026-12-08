"""Regressions at owning production boundaries; no workflow mocks."""

import pytest
from marketmind_orchestrator.agents.common import AgentRole as Role


def test_failed_unanswered_turn_requires_retry_or_dismiss(small_harness):
    async def scenario(h):
        await h.activate()
        h.provider.script(Role.QUESTION_RESEARCH, "Q01", "closed")
        run = await h.chat("Q01", "First unanswered message")
        assert run["status"] == "FAILED"
        await h.post(
            "/round/1/Q01/chat",
            {"message": "Second message", "event_id": h.event_id()},
            expected=409,
        )
        await h.post("/run/" + run["id"] + "/dismiss", {})
        assert (await h.chat("Q01", "Second message"))["status"] == "COMPLETED"

    small_harness.run(scenario)


def test_catalog_network_failure_is_typed_and_retryable(small_harness):
    async def scenario(h):
        await h.activate()
        h.provider.model_error = "network"
        run = await h.chat("Q01")
        assert run["failure_kind"] == "TRANSIENT_NETWORK_ERROR"
        assert h.app.oauth.account["connected"]
        h.provider.model_error = None
        await h.post("/run/" + run["id"] + "/retry", {})
        await h.settle()
        assert h.app.store.run(run["id"])["status"] == "COMPLETED"

    small_harness.run(scenario)


def test_publication_queue_builds_handoff_after_prior_human_commit(small_harness):
    async def scenario(h):
        await h.activate()
        await h.chat("Q01")
        await h.approve_research("Q01")
        assert h.app.store.get("review_lock")["question_id"] == "Q01"
        await h.chat("Q02")
        await h.approve_research("Q02")
        assert len(h.app.executor.jobs.records(1)) == 1
        await h.approve_implementation("Q01")
        assert (
            h.app.workflow.get_question(1, "Q02").state.value
            == "AWAITING_IMPLEMENTATION_REVIEW"
        )
        jobs = h.app.executor.jobs.records(1)
        assert len(jobs) == 2 and jobs[-1].requires_human_review
        await h.approve_implementation("Q02")
        assert h.app.workflow.get_round(1).state.value == "AWAITING_ALLOCATION_APPROVAL"

    small_harness.run(scenario)


def test_reopening_failed_implementation_releases_next_approved_question(small_harness):
    async def scenario(h):
        await h.activate()
        await h.chat("Q01")
        h.app.executor.cli.executable = str(
            h.fake_codex(mode="fail", scoped_writes=True)
        )
        await h.approve_research("Q01")
        assert (
            h.app.workflow.get_question(1, "Q01").state.value
            == "READY_FOR_IMPLEMENTATION"
        )
        h.app.executor.cli.executable = str(h.executable)
        await h.chat("Q02")
        await h.approve_research("Q02")
        assert h.app.workflow.get_question(1, "Q02").state.value == "RESEARCH_APPROVED"
        assert (
            h.app.workflow.get_question(1, "Q01").state.value
            == "READY_FOR_IMPLEMENTATION"
        )
        assert len(h.app.executor.jobs.records(1)) == 1
        q = h.app.workflow.get_question(1, "Q01")
        await h.post(
            "/round/1/Q01/research/reopen",
            {
                "revision": q.revision,
                "reason": "Revisit approved method",
                "event_id": h.event_id(),
            },
        )
        await h.settle()
        assert h.app.workflow.get_question(1, "Q01").state.value == "RESEARCHING"
        assert (
            h.app.workflow.get_question(1, "Q02").state.value
            == "AWAITING_IMPLEMENTATION_REVIEW"
        )

    small_harness.run(scenario)


@pytest.mark.parametrize(
    "mode", ["fail", "malformed", "out_of_scope", "validation", "timeout"]
)
def test_fake_codex_failure_keeps_approved_research_and_never_publishes(
    small_harness, mode
):
    async def scenario(h):
        await h.activate()
        await h.chat("Q01")
        old_head = h.app.repository.snapshot().head_sha
        if mode == "out_of_scope":
            executable = h.fake_codex(writes={"README.md": "Unauthorized change"})
        else:
            executable = h.fake_codex(
                scoped_writes=True,
                mode=mode if mode in {"fail", "malformed"} else "success",
                timeout=2 if mode == "timeout" else 0,
            )
        h.app.executor.cli.executable = str(executable)
        if mode == "timeout":
            h.app.executor.cli.timeout = 0.2
        if mode == "validation":
            # Trusted validation failure in the synthetic source, committed
            # before research approval so no stale-baseline error masks it.
            from conftest import fixture_commit

            (h.repo_root / "tests/test_synthetic.py").write_text(
                "from pathlib import Path\ndef test_new_implementation_failure():\n"
                '    assert "Synthetic independently validated implementation." not in '
                'Path("data/round_01/research/q01_synthetic.qmd").read_text()\n'
            )
            fixture_commit(h.repo_root)
            old_head = h.app.repository.snapshot().head_sha
        await h.approve_research("Q01")
        jobs = h.app.executor.jobs.records(1)
        assert len(jobs) == 1 and jobs[0].finished and not jobs[0].applied
        assert not jobs[0].requires_human_review
        q = h.app.workflow.get_question(1, "Q01")
        assert q.state.value == "READY_FOR_IMPLEMENTATION"
        assert q.current_research_version
        assert (
            h.app.repository.snapshot().head_sha == old_head
            and h.app.repository.snapshot().is_clean
        )
        assert h.app.store.get("review_lock") is None

    small_harness.run(scenario)


def test_reported_limitations_are_presented_for_review(small_harness):
    async def scenario(h):
        await h.activate()
        await h.chat("Q01")
        h.app.executor.cli.executable = str(
            h.fake_codex(scoped_writes=True, unresolved=True)
        )
        await h.approve_research("Q01")
        job = h.app.executor.jobs.records(1)[0]
        assert job.requires_human_review and job.applied
        assert job.codex_report.unresolved_issues == ("missing approved data",)
        assert (
            h.app.workflow.get_question(1, "Q01").state.value
            == "AWAITING_IMPLEMENTATION_REVIEW"
        )
        assert all(
            a.approval_type.value == "RESEARCH" for a in h.app.workflow.get_approvals(1)
        )
        from marketmind_orchestrator.runtime.store import session_id

        history = h.app.store.history(session_id(1, "Q01"))
        assert any("missing approved data" in str(item) for item in history)

    small_harness.run(scenario)
