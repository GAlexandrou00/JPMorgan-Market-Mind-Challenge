import subprocess
import pytest
from pydantic import ValidationError
from conftest import fixture_commit, git_test
from marketmind_orchestrator.forecast_repository import GitForecastRepository
from marketmind_orchestrator.forecast_repository.errors import (
    GitCommandError,
    RepositoryConflictError,
    RepositoryIntegrityError,
)
from marketmind_orchestrator.forecast_repository.git import sanitize_remote


def test_local_snapshot_is_read_only(forecast_repo, monkeypatch):
    root = forecast_repo.root
    before = {
        p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()
    }
    snap = forecast_repo.snapshot()
    assert snap.is_clean and snap.branch == "main" and snap.ahead_count is None
    assert snap.head_sha == git_test(root, "rev-parse", "HEAD")
    assert snap.repository_root == root and not snap.detached_head
    assert before == {
        p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()
    }
    with pytest.raises(ValidationError):
        snap.branch = "other"


def test_dirty_status_and_authority(forecast_repo):
    (forecast_repo.root / "README.md").write_text("changed")
    snap = forecast_repo.snapshot()
    assert not snap.is_clean and snap.changed_paths == ("README.md",)
    assert snap.changes[0].status == " M"
    with pytest.raises(RepositoryConflictError, match="dirty"):
        forecast_repo.require_authoritative_state()
    assert forecast_repo.read_text("README.md") == "changed"


def test_untracked_and_rename(forecast_repo):
    git_test(forecast_repo.root, "mv", "README.md", "Renamed.md")
    (forecast_repo.root / "new").write_text("new")
    snap = forecast_repo.snapshot()
    assert set(snap.changed_paths) == {"README.md", "Renamed.md", "new"}
    assert snap.changes[0].old_path == "README.md"


def test_detached_head(forecast_repo):
    git_test(forecast_repo.root, "checkout", "--detach")
    assert forecast_repo.snapshot().detached_head
    with pytest.raises(RepositoryConflictError):
        forecast_repo.require_authoritative_state()


def test_wrong_branch(forecast_repo):
    git_test(forecast_repo.root, "checkout", "-b", "other")
    with pytest.raises(RepositoryConflictError):
        forecast_repo.require_authoritative_state()


def test_stale_head(forecast_repo):
    with pytest.raises(RepositoryConflictError, match="stale"):
        forecast_repo.require_authoritative_state(expected_head="0" * 40)


@pytest.mark.parametrize(
    "raw,expected",
    [
        (
            "https://user:secret@example.com/project.git?token=SECRET#password",
            "https://example.com/project.git",
        ),
        ("git@github.com:owner/project.git", "github.com:owner/project.git"),
        (
            "ssh://user:secret@github.com/owner/project.git",
            "ssh://github.com/owner/project.git",
        ),
        ("/tmp/origin.git", "/tmp/origin.git"),
    ],
)
def test_remote_sanitization(raw, expected):
    assert sanitize_remote(raw) == expected


def test_snapshot_hides_remote_credentials(forecast_repo):
    git_test(
        forecast_repo.root,
        "remote",
        "add",
        "origin",
        "https://user:SECRET@example.com/repo?token=HIDDEN",
    )
    assert "SECRET" not in forecast_repo.snapshot().model_dump_json()
    assert "HIDDEN" not in forecast_repo.snapshot().model_dump_json()


def test_fetch_missing_remote(forecast_repo):
    with pytest.raises(RepositoryConflictError):
        forecast_repo.fetch_remote()


def test_fetch_does_not_merge(forecast_repo, remote_tree):
    _, other = remote_tree
    start = forecast_repo.snapshot()
    (other / "README.md").write_text("remote")
    fixture_commit(other)
    git_test(other, "push")
    assert forecast_repo.snapshot().behind_count == 0  # cached refs only
    after = forecast_repo.fetch_remote()
    assert (
        after.head_sha == start.head_sha and after.behind_count == 1 and after.is_clean
    )
    assert forecast_repo.read_text("README.md") != "remote"


def test_fast_forward(forecast_repo, remote_tree):
    _, other = remote_tree
    head = forecast_repo.snapshot().head_sha
    (other / "README.md").write_text("remote")
    remote_head = fixture_commit(other)
    git_test(other, "push")
    snap = forecast_repo.fast_forward(expected_head=head)
    assert snap.head_sha == remote_head and snap.is_clean and snap.behind_count == 0


@pytest.mark.parametrize("state", ["dirty", "ahead", "diverged", "other", "detached"])
def test_fast_forward_refuses(forecast_repo, remote_tree, state):
    _, other = remote_tree
    if state in ("dirty", "ahead", "diverged"):
        (forecast_repo.root / "README.md").write_text("local")
    if state in ("ahead", "diverged"):
        fixture_commit(forecast_repo.root)
    if state == "diverged":
        (other / "AGENTS.md").write_text("remote")
        fixture_commit(other)
        git_test(other, "push")
    if state == "other":
        git_test(forecast_repo.root, "checkout", "-b", "other")
    if state == "detached":
        git_test(forecast_repo.root, "checkout", "--detach")
    head = forecast_repo.snapshot().head_sha
    with pytest.raises(RepositoryConflictError):
        forecast_repo.fast_forward(expected_head=head)
    assert forecast_repo.snapshot().head_sha == head


def test_divergence_counts(forecast_repo, remote_tree):
    _, other = remote_tree
    (forecast_repo.root / "README.md").write_text("local")
    fixture_commit(forecast_repo.root)
    (other / "AGENTS.md").write_text("remote")
    fixture_commit(other)
    git_test(other, "push")
    snap = forecast_repo.fetch_remote()
    assert snap.diverged and (snap.ahead_count, snap.behind_count) == (1, 1)


def test_git_errors_and_timeout_do_not_leak(forecast_repo, monkeypatch):
    def fail(*args, **kwargs):
        assert isinstance(args[0], list) and not kwargs.get("shell")
        assert kwargs["timeout"] > 0
        return subprocess.CompletedProcess(args[0], 3, b"SECRET", b"PASSWORD")

    monkeypatch.setattr(subprocess, "run", fail)
    with pytest.raises(GitCommandError) as error:
        forecast_repo.snapshot()
    assert "SECRET" not in str(error.value) and "PASSWORD" not in str(error.value)

    def timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired(args[0], 1, output=b"SECRET")

    monkeypatch.setattr(subprocess, "run", timeout)
    with pytest.raises(GitCommandError, match="timed out"):
        forecast_repo.snapshot()


def test_configured_root_validation(repo_tree):
    with pytest.raises(RepositoryIntegrityError):
        GitForecastRepository(repo_tree / "docs")
    with pytest.raises(RepositoryIntegrityError):
        GitForecastRepository(repo_tree / "missing")
    with pytest.raises(RepositoryIntegrityError):
        GitForecastRepository(repo_tree, remote="--upload-pack=bad")


def test_git_worktree_layout(repo_tree, tmp_path):
    worktree = tmp_path / "worktree"
    git_test(repo_tree, "worktree", "add", "-b", "worktree", str(worktree))
    repo = GitForecastRepository(worktree, branch="worktree")
    assert (worktree / ".git").is_file()
    assert repo.require_authoritative_state().is_clean


def test_diff_is_explicit_read_only(forecast_repo):
    before = forecast_repo.snapshot().head_sha
    (forecast_repo.root / "README.md").write_text("review this patch")
    assert "+review this patch" in forecast_repo.read_diff(paths=["README.md"])
    assert forecast_repo.read_diff(staged=True) == ""
    assert forecast_repo.snapshot().head_sha == before


def test_fast_forward_rejects_wrong_upstream(forecast_repo, remote_tree):
    git_test(
        forecast_repo.root,
        "update-ref",
        "refs/remotes/origin/other",
        forecast_repo.snapshot().head_sha,
    )
    git_test(forecast_repo.root, "branch", "--set-upstream-to=origin/other")
    with pytest.raises(RepositoryConflictError):
        forecast_repo.fast_forward(expected_head=forecast_repo.snapshot().head_sha)


def test_configuration_git_defaults_and_overrides(repo_tree, monkeypatch):
    from marketmind_orchestrator.config import load_settings

    monkeypatch.setenv("MARKETMIND_FORECASTING_REPO", str(repo_tree))
    settings = load_settings(env_file=None)
    assert (settings.forecast_branch, settings.forecast_remote) == ("main", "origin")
    assert GitForecastRepository.from_settings(settings).snapshot().is_clean
    monkeypatch.setenv("MARKETMIND_FORECAST_BRANCH", "custom")
    monkeypatch.setenv("MARKETMIND_FORECAST_REMOTE", "backup")
    settings = load_settings(env_file=None)
    assert (settings.forecast_branch, settings.forecast_remote) == ("custom", "backup")
