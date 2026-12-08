"""Changed Core action identity must not authorize an automatic Codex retry."""


def test_failed_codex_requires_explicit_retry_across_restart(small_harness):
    async def scenario(h):
        await h.activate()
        await h.chat("Q01")
        h.app.executor.cli.executable = str(
            h.fake_codex(mode="fail", scoped_writes=True)
        )
        await h.approve_research("Q01")
        q = h.app.workflow.get_question(1, "Q01")
        calls = len(h.provider.calls)
        assert q.state.value == "READY_FOR_IMPLEMENTATION"
        assert len(h.app.executor.jobs.records(1)) == 1
        await h.restart()
        await h.app.dispatch(1)
        await h.settle()
        assert h.app.workflow.get_question(1, "Q01") == q
        assert len(h.app.executor.jobs.records(1)) == 1
        await h.post("/round/1/Q01/implementation/retry", {})
        await h.settle()
        reviewed = h.app.workflow.get_question(1, "Q01")
        assert reviewed.state.value == "AWAITING_IMPLEMENTATION_REVIEW"
        assert reviewed.current_research_version == q.current_research_version
        assert (
            len(h.app.executor.jobs.records(1)) == 2 and len(h.provider.calls) == calls
        )

    small_harness.run(scenario)
