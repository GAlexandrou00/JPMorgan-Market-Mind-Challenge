"""Explicit exact-path writes, commits and ordinary pushes; never workflow approval."""

import hashlib
import os
import re
import tempfile
from pathlib import PurePosixPath
from .errors import (
    RepositoryAuthorizationError,
    RepositoryConflictError,
    RepositoryIntegrityError,
)
from .schemas import DiffSummary, RepositoryWriteAuthorization, RepositoryUpdate


def require_authorization(repo, authorization):
    if not isinstance(authorization, RepositoryWriteAuthorization):
        raise RepositoryAuthorizationError(
            "Explicit repository write authorization is required"
        )
    # Revalidate even if a caller used Pydantic's unchecked model_copy/model_construct.
    try:
        auth = RepositoryWriteAuthorization.model_validate(authorization.model_dump())
    except ValueError:
        raise RepositoryAuthorizationError("Invalid authorization") from None
    paths = tuple(repo.resolve_path(p, write=True)[0] for p in auth.allowed_paths)
    if len(set(paths)) != len(paths) or any(any(c in p for c in "*?[") for p in paths):
        raise RepositoryAuthorizationError(
            "Scope must contain unique exact paths, no glob patterns"
        )
    if auth.expected_branch != repo.git.branch:
        raise RepositoryAuthorizationError("Authorization must match configured branch")
    snapshot = repo.git.require_state(
        expected_head=auth.expected_head, branch=auth.expected_branch, clean=False
    )
    outside = set(snapshot.changed_paths) - set(paths)
    if outside:
        raise RepositoryConflictError(
            f"Unrelated dirty changes: {tuple(sorted(outside))}"
        )
    if any("U" in c.status or c.status in ("AA", "DD") for c in snapshot.changes):
        raise RepositoryConflictError("Unmerged index entries prevent operations")
    if (repo.root / ".marketmind.lock").exists() or any(
        (folder / ".marketmind.lock").exists()
        for folder in (repo.root / "data").glob("round_*")
    ):
        raise RepositoryConflictError("Forecasting domain writer is active")
    return auth, paths, snapshot


def validate_scope(repo, authorization):
    _, paths, snapshot = require_authorization(repo, authorization)
    return DiffSummary(
        snapshot=snapshot, changes=snapshot.changes, authorized_paths=paths
    )


def protect(path, *, direct_write):
    parts = PurePosixPath(path).parts
    basename = parts[-1].lower()
    if (
        parts[0] in ("sources", ".aws", ".ssh")
        or path == "docs/execution_brief.md"
        or basename == ".env"
        or basename.startswith(".env.")
        and basename != ".env.example"
        or basename in ("id_rsa", "id_ed25519", "credentials", "credentials.json")
        or basename.endswith((".pem", ".key", ".p12"))
    ):
        raise RepositoryAuthorizationError(
            "Protected source, historical input or credential path"
        )
    if direct_write and (
        basename in ("forecasts.csv", "revisions.jsonl", "results.csv", "lock.json")
        or len(parts) >= 2
        and parts[-2:] in (("monitoring", "events.jsonl"), ("monitoring", "runs.jsonl"))
    ):
        raise RepositoryAuthorizationError(
            "Use the forecasting domain writer for decisions/histories"
        )


def secret_check(raw):
    patterns = (
        rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----",
        rb"\b(?:ghp_|github_pat_|sk-proj-)[A-Za-z0-9_\-]{16,}",
        rb"\bAKIA[A-Z0-9]{16}\b",
    )
    if any(re.search(pattern, raw) for pattern in patterns):
        raise RepositoryAuthorizationError(
            "Recognizable credential material must not be committed"
        )


def atomic_replace(target, content, mode):
    descriptor, temporary = tempfile.mkstemp(
        prefix=".marketmind-write-", dir=target.parent
    )
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(content)
            stream.flush()
            os.fchmod(stream.fileno(), mode)
            os.fsync(stream.fileno())
        os.replace(temporary, target)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def apply_writes(repo, authorization, updates):
    auth, allowed, _ = require_authorization(repo, authorization)
    updates = tuple(updates)
    if not updates or any(not isinstance(u, RepositoryUpdate) for u in updates):
        raise RepositoryAuthorizationError("Nonempty typed updates are required")
    prepared = []
    seen = set()
    for supplied in updates:
        try:
            update = RepositoryUpdate.model_validate(supplied.model_dump())
        except ValueError:
            raise RepositoryAuthorizationError("Invalid update") from None
        normalized, target = repo.resolve_path(update.path, write=True)
        if normalized not in allowed or normalized in seen:
            raise RepositoryAuthorizationError(
                "Update is outside exact scope or duplicated"
            )
        seen.add(normalized)
        protect(normalized, direct_write=True)
        ref = repo.read_artifact(normalized)
        if (
            update.expected_content_version is not None
            and update.expected_content_version != ref.content_version
        ):
            raise RepositoryConflictError(
                f"Artifact compare-and-swap failed: {normalized}"
            )
        if update.new_bytes is None:
            if (
                not auth.allow_delete
                or not ref.exists
                or update.expected_content_version is None
            ):
                raise RepositoryAuthorizationError(
                    "Deletion requires permission, existing file and exact current version"
                )
        elif not (auth.allow_modify if ref.exists else auth.allow_create):
            raise RepositoryAuthorizationError(
                "Required create/modify permission is absent"
            )
        else:
            secret_check(update.new_bytes)
        original = target.read_bytes() if ref.exists else None
        # Detect read races between the reference and backup.
        if (
            original is not None
            and hashlib.sha256(original).hexdigest() != ref.content_sha256
        ):
            raise RepositoryConflictError("Artifact changed during write preparation")
        prepared.append(
            (
                normalized,
                target,
                update,
                ref,
                original,
                target.stat().st_mode & 0o777 if ref.exists else 0o644,
            )
        )
    created_dirs, completed = [], []
    try:
        require_authorization(repo, auth)
        for normalized, target, update, ref, original, mode in prepared:
            repo.resolve_path(normalized, write=True)
            repo.validate_artifact_versions((ref,), expected_head=auth.expected_head)
            missing = []
            parent = target.parent
            while not parent.exists():
                missing.append(parent)
                parent = parent.parent
            for directory in reversed(missing):
                directory.mkdir()
                created_dirs.append(directory)
            if update.new_bytes is None:
                target.unlink()
            else:
                atomic_replace(target, update.new_bytes, mode)
            completed.append((normalized, target, update, original, mode))
        require_authorization(repo, auth)
    except Exception as error:
        rollback_failures = []
        for normalized, target, update, original, mode in reversed(completed):
            try:
                repo.resolve_path(normalized, write=True)
                actual = target.read_bytes() if target.exists() else None
                if actual != update.new_bytes:
                    raise RepositoryConflictError(
                        "Concurrent content prevents rollback"
                    )
                if original is None:
                    target.unlink()
                else:
                    atomic_replace(target, original, mode)
            except Exception:
                rollback_failures.append(normalized)
        for directory in reversed(created_dirs):
            try:
                directory.rmdir()
            except OSError:
                pass
        if rollback_failures:
            raise RepositoryConflictError(
                f"Write failed; rollback incomplete: {tuple(rollback_failures)}"
            ) from None
        if isinstance(
            error,
            (
                RepositoryAuthorizationError,
                RepositoryConflictError,
                RepositoryIntegrityError,
            ),
        ):
            raise
        raise RepositoryConflictError(
            "Write failed; completed changes rolled back"
        ) from None
    return repo.snapshot()


def commit_changes(repo, authorization, message):
    auth, allowed, snapshot = require_authorization(repo, authorization)
    if not auth.allow_commit:
        raise RepositoryAuthorizationError("Commit permission is absent")
    if not isinstance(message, str) or not message.strip() or "\0" in message:
        raise RepositoryAuthorizationError("A nonempty commit message is required")
    secret_check(message.encode())
    if snapshot.is_clean:
        raise RepositoryConflictError("No changes to commit")
    for path in snapshot.changed_paths:
        protect(path, direct_write=False)
        _, target = repo.resolve_path(path, write=True)
        if target.exists():
            secret_check(target.read_bytes())
    # Use only changed exact paths, including both ends of renames.
    stage_paths = [
        path
        for path in snapshot.changed_paths
        if (repo.root / path).exists() or repo.git.run(["ls-files", "-z", "--", path])
    ]
    # Already-staged rename sources/deletions may no longer exist in the index.
    if stage_paths:
        repo.git.run(["add", "--", *stage_paths])
    require_authorization(repo, auth)
    staged = (
        repo.git.run(["diff", "--cached", "--name-only", "-z"])
        .decode("utf-8", errors="surrogateescape")
        .split("\0")
    )
    if set(filter(None, staged)) - set(allowed):
        raise RepositoryConflictError("Staged changes exceed authorization")
    for path in filter(None, staged):
        if repo.git.run(["ls-files", "-z", "--", path]):
            secret_check(repo.git.run(["show", f":{path}"]))
    repo.git.run(["commit", "-m", message])
    return repo.require_authoritative_state()


def push_head(repo, authorization):
    auth, allowed, _ = require_authorization(repo, authorization)
    if not auth.allow_push:
        raise RepositoryAuthorizationError("Push permission is absent")
    before = repo.require_authoritative_state(expected_head=auth.expected_head)
    repo.git.require_upstream(before)
    repo.fetch_remote()
    current = repo.require_authoritative_state(expected_head=auth.expected_head)
    repo.git.require_upstream(current)
    if current.behind_count or current.diverged:
        raise RepositoryConflictError(
            "Push refused: fetched remote is ahead or diverged"
        )
    # Check every pending commit, including paths later reverted in another commit.
    pending = repo.git.run(
        [
            "log",
            "-m",
            "--format=",
            "--name-only",
            "-z",
            f"refs/remotes/{repo.git.remote}/{repo.git.branch}..HEAD",
        ]
    )
    paths = {
        p.strip("\n")
        for p in pending.decode("utf-8", errors="surrogateescape").split("\0")
        if p.strip("\n")
    }
    if paths - set(allowed):
        raise RepositoryConflictError("Unpushed history exceeds authorized path scope")
    for path in paths:
        protect(path, direct_write=False)
    commits = (
        repo.git.run(
            ["rev-list", f"refs/remotes/{repo.git.remote}/{repo.git.branch}..HEAD"]
        )
        .decode()
        .split()
    )
    for commit in commits:
        changed = (
            repo.git.run(
                [
                    "diff-tree",
                    "-m",
                    "--root",
                    "-r",
                    "--no-commit-id",
                    "--name-only",
                    "-z",
                    "--diff-filter=ACMRT",
                    commit,
                ]
            )
            .decode("utf-8", errors="surrogateescape")
            .split("\0")
        )
        for path in filter(None, changed):
            secret_check(repo.git.run(["show", f"{commit}:{path}"]))
    repo.git.run(
        ["push", "--", repo.git.remote, f"HEAD:refs/heads/{auth.expected_branch}"],
        timeout=60,
    )
    return repo.snapshot()


def unstage_changes(repo, authorization):
    auth, paths, _ = require_authorization(repo, authorization)
    if not auth.allow_commit:
        raise RepositoryAuthorizationError(
            "Index restoration requires commit authorization"
        )
    repo.git.run(["restore", "--staged", "--source=HEAD", "--", *paths])
    return repo.snapshot()
