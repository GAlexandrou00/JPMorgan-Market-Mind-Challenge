"""Retainable synthetic fixture for the explicitly manual live smoke checklist."""


def test_manual_smoke_fixture_is_safe(harness):
    from marketmind_orchestrator.forecast_repository import GitForecastRepository

    repo = GitForecastRepository(harness.repo_root)
    assert repo.snapshot().is_clean
    assert len(repo.get_round_context(1).question_ids) == 10
    assert not harness.provider.calls and not harness.provider.auth_calls
    assert harness.repo_root.parent == harness.directory
