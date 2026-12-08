import os
import pytest
from marketmind_orchestrator.config import Settings
from conftest import fixture_commit, git_test
from marketmind_orchestrator.forecast_repository import (
    RepositoryWriteAuthorization as Auth,
    RepositoryUpdate as Update,
)
from marketmind_orchestrator.forecast_repository.errors import (
    RepositoryAuthorizationError,
    RepositoryConflictError,
    RepositoryPathError,
    GitCommandError,
)


def authorize(repo, paths=("README.md",), **kwargs):
    return Auth(
        authorization_id="human-approved-test",
        expected_head=repo.snapshot().head_sha,
        allowed_paths=paths,
        reason="synthetic scoped operation",
        **kwargs,
    )


def test_default_denies_writes_commit_push(forecast_repo):
    auth = authorize(forecast_repo)
    with pytest.raises(RepositoryAuthorizationError):
        forecast_repo.apply_authorized_writes(
            auth, [Update(path="README.md", new_bytes=b"new")]
        )
    with pytest.raises(RepositoryAuthorizationError):
        forecast_repo.commit_authorized_changes(auth, "test")
    with pytest.raises(RepositoryAuthorizationError):
        forecast_repo.push_authorized_head(auth)
    with pytest.raises(RepositoryAuthorizationError):
        forecast_repo.apply_authorized_writes(None, [])
    assert forecast_repo.snapshot().is_clean


def test_authorized_modify_and_commit(forecast_repo):
    auth = authorize(forecast_repo, allow_modify=True, allow_commit=True)
    original = forecast_repo.read_artifact("README.md")
    forecast_repo.apply_authorized_writes(
        auth,
        [
            Update(
                path="README.md",
                new_bytes=b"new",
                expected_content_version=original.content_version,
            )
        ],
    )
    assert forecast_repo.read_text("README.md") == "new"
    snap = forecast_repo.commit_authorized_changes(auth, "scoped test")
    assert snap.is_clean and snap.head_sha != auth.expected_head
    assert (
        git_test(forecast_repo.root, "show", "--format=", "--name-only", "HEAD")
        == "README.md"
    )


def test_create_delete(forecast_repo):
    auth = authorize(
        forecast_repo, ("nested/new.txt",), allow_create=True, allow_delete=True
    )
    forecast_repo.apply_authorized_writes(
        auth, [Update(path="nested/new.txt", new_bytes=b"new")]
    )
    ref = forecast_repo.read_artifact("nested/new.txt")
    forecast_repo.apply_authorized_writes(
        auth,
        [
            Update(
                path="nested/new.txt",
                new_bytes=None,
                expected_content_version=ref.content_version,
            )
        ],
    )
    assert not (forecast_repo.root / "nested/new.txt").exists()


@pytest.mark.parametrize(
    "kind",
    [
        "stale",
        "scope",
        "cas",
        "create",
        "delete",
        "delete-cas",
        "duplicate",
        "glob",
        "branch",
    ],
)
def test_write_rejections_before_mutation(forecast_repo, kind):
    auth = authorize(forecast_repo, ("README.md", "new"), allow_modify=True)
    update = Update(path="README.md", new_bytes=b"new")
    if kind == "stale":
        auth = auth.model_copy(update={"expected_head": "0" * 40})
    elif kind == "scope":
        update = Update(path="AGENTS.md", new_bytes=b"new")
    elif kind == "cas":
        update = update.model_copy(
            update={"expected_content_version": "sha256:" + "0" * 64}
        )
    elif kind == "create":
        update = Update(path="new", new_bytes=b"new")
    elif kind in ("delete", "delete-cas"):
        update = Update(path="README.md", new_bytes=None)
        if kind == "delete-cas":
            auth = auth.model_copy(update={"allow_delete": True})
    elif kind == "glob":
        auth = auth.model_copy(update={"allowed_paths": ("**",)})
    elif kind == "branch":
        auth = auth.model_copy(update={"expected_branch": "other"})
    before = forecast_repo.read_text("README.md")
    with pytest.raises((RepositoryAuthorizationError, RepositoryConflictError)):
        forecast_repo.apply_authorized_writes(
            auth, [update, update] if kind == "duplicate" else [update]
        )
    assert (
        forecast_repo.read_text("README.md") == before
        and forecast_repo.snapshot().is_clean
    )


@pytest.mark.parametrize("path", ["../bad", "/tmp/bad", ".git/config"])
def test_unsafe_write_paths(forecast_repo, path):
    auth = authorize(forecast_repo, (path,), allow_create=True)
    with pytest.raises(RepositoryPathError):
        forecast_repo.apply_authorized_writes(
            auth, [Update(path=path, new_bytes=b"bad")]
        )


def test_symlink_write_rejected(forecast_repo):
    (forecast_repo.root / "alias").symlink_to(forecast_repo.root / "README.md")
    auth = authorize(forecast_repo, ("alias",), allow_modify=True)
    with pytest.raises(RepositoryPathError):
        forecast_repo.apply_authorized_writes(
            auth, [Update(path="alias", new_bytes=b"bad")]
        )


def test_multifile_validation_precedes_all_writes(forecast_repo):
    auth = authorize(forecast_repo, ("README.md", "AGENTS.md"), allow_modify=True)
    before = forecast_repo.read_text("README.md")
    with pytest.raises(RepositoryConflictError):
        forecast_repo.apply_authorized_writes(
            auth,
            [
                Update(path="README.md", new_bytes=b"new"),
                Update(
                    path="AGENTS.md",
                    new_bytes=b"bad",
                    expected_content_version="sha256:wrong",
                ),
            ],
        )
    assert forecast_repo.read_text("README.md") == before


def test_rollback_on_replace_failure(forecast_repo, monkeypatch):
    auth = authorize(forecast_repo, ("README.md", "AGENTS.md"), allow_modify=True)
    before = {p: (forecast_repo.root / p).read_bytes() for p in auth.allowed_paths}
    real_replace = os.replace
    count = 0

    def fail_second(*args):
        nonlocal count
        count += 1
        if count == 2:
            raise OSError("injected failure")
        return real_replace(*args)

    monkeypatch.setattr(os, "replace", fail_second)
    with pytest.raises(RepositoryConflictError, match="rolled back"):
        forecast_repo.apply_authorized_writes(
            auth, [Update(path=p, new_bytes=b"changed") for p in auth.allowed_paths]
        )
    assert before == {
        p: (forecast_repo.root / p).read_bytes() for p in auth.allowed_paths
    }
    assert forecast_repo.snapshot().is_clean


@pytest.mark.parametrize("staged", [False, True])
def test_unrelated_changes_block_commit_and_write(forecast_repo, staged):
    auth = authorize(forecast_repo, allow_modify=True, allow_commit=True)
    (forecast_repo.root / "AGENTS.md").write_text("unrelated")
    if staged:
        git_test(forecast_repo.root, "add", "AGENTS.md")
    with pytest.raises(RepositoryConflictError, match="Unrelated"):
        forecast_repo.commit_authorized_changes(auth, "test")
    with pytest.raises(RepositoryConflictError):
        forecast_repo.apply_authorized_writes(
            auth, [Update(path="README.md", new_bytes=b"new")]
        )
    assert forecast_repo.snapshot().head_sha == auth.expected_head


@pytest.mark.parametrize(
    "path",
    [
        "sources/input.md",
        "docs/execution_brief.md",
        ".env",
        "private.pem",
        "data/round_01/forecasts.csv",
        "data/round_01/revisions.jsonl",
        "data/round_01/monitoring/events.jsonl",
        "data/round_01/monitoring/runs.jsonl",
    ],
)
def test_protected_domain_paths(forecast_repo, path):
    auth = authorize(forecast_repo, (path,), allow_modify=True, allow_create=True)
    with pytest.raises(RepositoryAuthorizationError):
        forecast_repo.apply_authorized_writes(
            auth, [Update(path=path, new_bytes=b"unsafe overwrite")]
        )


def test_credentials_refused(forecast_repo):
    auth = authorize(forecast_repo, allow_modify=True, allow_commit=True)
    private = b"-----BEGIN PRIVATE KEY-----\nSECRET"
    with pytest.raises(RepositoryAuthorizationError):
        forecast_repo.apply_authorized_writes(
            auth, [Update(path="README.md", new_bytes=private)]
        )
    (forecast_repo.root / "README.md").write_bytes(private)
    with pytest.raises(RepositoryAuthorizationError):
        forecast_repo.commit_authorized_changes(auth, "test")


def test_push_separate_and_authorized(forecast_repo, remote_tree):
    bare, _ = remote_tree
    auth = authorize(
        forecast_repo, allow_modify=True, allow_commit=True, allow_push=True
    )
    old = auth.expected_head
    forecast_repo.apply_authorized_writes(
        auth, [Update(path="README.md", new_bytes=b"new")]
    )
    snap = forecast_repo.commit_authorized_changes(auth, "local only")
    assert git_test(bare, "rev-parse", "refs/heads/main") == old
    with pytest.raises(RepositoryConflictError):
        forecast_repo.push_authorized_head(auth)
    push_auth = authorize(forecast_repo, allow_push=True)
    forecast_repo.push_authorized_head(push_auth)
    assert git_test(bare, "rev-parse", "refs/heads/main") == snap.head_sha


def test_push_fetches_remote_and_refuses_divergence(forecast_repo, remote_tree):
    _, other = remote_tree
    (forecast_repo.root / "README.md").write_text("local")
    fixture_commit(forecast_repo.root)
    auth = authorize(forecast_repo, allow_push=True)
    (other / "AGENTS.md").write_text("remote")
    fixture_commit(other)
    git_test(other, "push")
    with pytest.raises(RepositoryConflictError):
        forecast_repo.push_authorized_head(auth)


def test_push_unrelated_pending_history(forecast_repo, remote_tree):
    (forecast_repo.root / "AGENTS.md").write_text("unrelated")
    fixture_commit(forecast_repo.root)
    with pytest.raises(RepositoryConflictError, match="history"):
        forecast_repo.push_authorized_head(authorize(forecast_repo, allow_push=True))


def test_remote_race_is_surfaced_no_retry(forecast_repo, remote_tree, monkeypatch):
    bare, other = remote_tree
    (forecast_repo.root / "README.md").write_text("local")
    local_head = fixture_commit(forecast_repo.root)
    auth = authorize(forecast_repo, allow_push=True)
    original = forecast_repo.git.run
    pushes = 0

    def race(args, **kwargs):
        nonlocal pushes
        if args[0] == "push":
            pushes += 1
            assert not any("force" in a for a in args)
            (other / "AGENTS.md").write_text("remote race")
            fixture_commit(other)
            git_test(other, "push")
        return original(args, **kwargs)

    monkeypatch.setattr(forecast_repo.git, "run", race)
    with pytest.raises(GitCommandError):
        forecast_repo.push_authorized_head(auth)
    assert pushes == 1 and forecast_repo.snapshot().head_sha == local_head
    assert git_test(bare, "rev-parse", "refs/heads/main") != local_head


def test_write_does_not_create_workflow_state(forecast_repo, tmp_path):
    from marketmind_orchestrator.workflow.service import WorkflowService

    WorkflowService(Settings(state_db=tmp_path / "workflow.sqlite3"))
    before = (tmp_path / "workflow.sqlite3").read_bytes()
    forecast_repo.apply_authorized_writes(
        authorize(forecast_repo, allow_modify=True),
        [Update(path="README.md", new_bytes=b"new")],
    )
    assert (tmp_path / "workflow.sqlite3").read_bytes() == before


def test_commit_rename_checks_both_paths(forecast_repo):
    auth = authorize(forecast_repo, ("README.md", "renamed.md"), allow_commit=True)
    git_test(forecast_repo.root, "mv", "README.md", "renamed.md")
    summary = forecast_repo.validate_change_scope(auth)
    assert set(summary.snapshot.changed_paths) == set(auth.allowed_paths)
    assert forecast_repo.commit_authorized_changes(auth, "rename").is_clean


def test_push_refuses_secret_in_reverted_commit(forecast_repo, remote_tree):
    before = (forecast_repo.root / "README.md").read_bytes()
    (forecast_repo.root / "README.md").write_bytes(
        b"-----BEGIN PRIVATE KEY-----\nSECRET"
    )
    fixture_commit(forecast_repo.root)
    (forecast_repo.root / "README.md").write_bytes(before)
    fixture_commit(forecast_repo.root)
    with pytest.raises(RepositoryAuthorizationError):
        forecast_repo.push_authorized_head(authorize(forecast_repo, allow_push=True))


def test_authorization_is_immutable(forecast_repo):
    from pydantic import ValidationError

    auth = authorize(forecast_repo)
    with pytest.raises(ValidationError):
        auth.allow_push = True


def test_dirty_push_refused(forecast_repo, remote_tree):
    auth = authorize(forecast_repo, allow_push=True)
    (forecast_repo.root / "README.md").write_text("dirty")
    with pytest.raises(RepositoryConflictError):
        forecast_repo.push_authorized_head(auth)


def test_active_domain_writer_blocks_operation(forecast_repo):
    auth = authorize(forecast_repo, allow_modify=True)
    lock = forecast_repo.root / "data/round_01/.marketmind.lock"
    lock.write_text("writer active")
    with pytest.raises(RepositoryConflictError):
        forecast_repo.apply_authorized_writes(
            auth, [Update(path="README.md", new_bytes=b"new")]
        )


def test_delete_without_permission_even_with_cas(forecast_repo):
    auth = authorize(forecast_repo)
    ref = forecast_repo.read_artifact("README.md")
    with pytest.raises(RepositoryAuthorizationError):
        forecast_repo.apply_authorized_writes(
            auth,
            [
                Update(
                    path="README.md",
                    new_bytes=None,
                    expected_content_version=ref.content_version,
                )
            ],
        )


def test_cas_preserves_newer_external_research(forecast_repo):
    path = "data/round_01/research/q01_cpi.qmd"
    auth = authorize(forecast_repo, (path,), allow_modify=True)
    version = forecast_repo.read_artifact(path).content_version
    (forecast_repo.root / path).write_bytes(b"newer external interpretation")
    with pytest.raises(RepositoryConflictError):
        forecast_repo.apply_authorized_writes(
            auth,
            [
                Update(
                    path=path,
                    new_bytes=b"old proposal",
                    expected_content_version=version,
                )
            ],
        )
    assert (forecast_repo.root / path).read_bytes() == b"newer external interpretation"


def test_commit_deletion_already_staged(forecast_repo):
    auth = authorize(forecast_repo, allow_commit=True)
    git_test(forecast_repo.root, "rm", "README.md")
    assert forecast_repo.commit_authorized_changes(
        auth, "delete synthetic readme"
    ).is_clean
