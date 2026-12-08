"""Local Git inspection and explicitly requested remote operations."""

import os
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
from .errors import GitCommandError, RepositoryConflictError, RepositoryIntegrityError
from .schemas import RepositoryChange, RepositorySnapshot


def sanitize_remote(value: str) -> str:
    if "://" in value:
        parsed = urlsplit(value)
        # Drop user info, query and fragment, which may carry credentials.
        host = parsed.netloc.rsplit("@", 1)[-1]
        return urlunsplit((parsed.scheme, host, parsed.path, "", ""))
    return re.sub(r"^[^/@:]+@(?=[^/]+:)", "", value)


class GitAccess:
    def __init__(self, root: Path, *, branch: str = "main", remote: str = "origin"):
        self.root = Path(root).expanduser().resolve()
        if not self.root.is_dir():
            raise RepositoryIntegrityError("Repository directory does not exist")
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", remote):
            raise RepositoryIntegrityError("Invalid configured remote name")
        self.branch, self.remote = branch, remote
        self.run(["check-ref-format", "--branch", branch])
        top = Path(
            self.run(["rev-parse", "--show-toplevel"]).decode().strip()
        ).resolve()
        if top != self.root:
            raise RepositoryIntegrityError(
                "Configure the repository root, not a subdirectory"
            )

    def run(
        self, args: list[str], *, optional: bool = False, timeout: int = 30
    ) -> bytes | None:
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(GIT_TERMINAL_PROMPT="0", GIT_OPTIONAL_LOCKS="0")
        try:
            result = subprocess.run(
                [
                    "git",
                    "--no-optional-locks",
                    "--literal-pathspecs",
                    "-c",
                    "core.fsmonitor=false",
                    *args,
                ],
                cwd=self.root,
                env=env,
                capture_output=True,
                timeout=timeout,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            raise GitCommandError("Git command unavailable or timed out") from None
        if result.returncode:
            if optional and (
                result.returncode in (1, 128)
                or args[:2] == ["remote", "get-url"]
                and result.returncode == 2
            ):
                return None
            raise GitCommandError(
                f"Git {args[0]} failed (exit {result.returncode}); raw output withheld"
            )
        return result.stdout

    def head(self) -> str:
        return self.run(["rev-parse", "--verify", "HEAD"]).decode().strip()

    def current_branch(self) -> str | None:
        raw = self.run(["symbolic-ref", "--quiet", "--short", "HEAD"], optional=True)
        return raw.decode().strip() if raw else None

    def snapshot(self) -> RepositorySnapshot:
        head, branch = self.head(), self.current_branch()
        raw = self.run(["status", "--porcelain=v1", "-z", "--untracked-files=all"])
        pieces = raw.decode("utf-8", errors="surrogateescape").split("\0")
        changes = []
        index = 0
        while index < len(pieces) and pieces[index]:
            part = pieces[index]
            status, path = part[:2], part[3:]
            old = None
            if "R" in status or "C" in status:
                index += 1
                old = pieces[index]
            changes.append(RepositoryChange(path=path, status=status, old_path=old))
            index += 1
        url = self.run(["remote", "get-url", self.remote], optional=True)
        upstream = self.run(
            ["rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}"],
            optional=True,
        )
        ahead = behind = None
        if upstream:
            counts = self.run(
                ["rev-list", "--left-right", "--count", "HEAD...@{upstream}"]
            )
            ahead, behind = map(int, counts.split())
        if (head, branch) != (self.head(), self.current_branch()):
            raise RepositoryConflictError("HEAD or branch changed during snapshot")
        paths = sorted(
            {p for c in changes for p in (c.path, c.old_path) if p is not None}
        )
        return RepositorySnapshot(
            repository_root=self.root,
            head_sha=head,
            branch=branch,
            is_clean=not changes,
            changes=tuple(changes),
            changed_paths=tuple(paths),
            remote_name=self.remote,
            remote_url_sanitized=sanitize_remote(url.decode().strip()) if url else None,
            upstream_ref=upstream.decode().strip() if upstream else None,
            ahead_count=ahead,
            behind_count=behind,
            diverged=bool(ahead and behind),
            detached_head=branch is None,
            captured_at=datetime.now(timezone.utc),
        )

    def require_state(
        self,
        *,
        expected_head: str | None = None,
        branch: str | None = None,
        clean: bool = True,
    ) -> RepositorySnapshot:
        snapshot = self.snapshot()
        if snapshot.branch != (branch or self.branch) or snapshot.detached_head:
            raise RepositoryConflictError("Expected attached repository branch")
        if expected_head is not None and snapshot.head_sha != expected_head:
            raise RepositoryConflictError("Repository HEAD is stale")
        if clean and not snapshot.is_clean:
            raise RepositoryConflictError(f"Repository dirty: {snapshot.changed_paths}")
        return snapshot

    def require_upstream(self, snapshot: RepositorySnapshot) -> None:
        if (
            snapshot.remote_url_sanitized is None
            or snapshot.upstream_ref != f"{self.remote}/{self.branch}"
        ):
            raise RepositoryConflictError(
                "Configured remote/branch upstream is required"
            )

    def fetch_remote(self) -> RepositorySnapshot:
        if self.snapshot().remote_url_sanitized is None:
            raise RepositoryConflictError("Configured remote is missing")
        self.run(["fetch", "--", self.remote], timeout=60)
        return self.snapshot()

    def fast_forward(self, *, expected_head: str) -> RepositorySnapshot:
        before = self.require_state(expected_head=expected_head)
        self.require_upstream(before)
        self.fetch_remote()
        current = self.require_state(expected_head=expected_head)
        self.require_upstream(current)
        if current.diverged or current.ahead_count:
            raise RepositoryConflictError(
                "Fast-forward refused: local commits or divergence"
            )
        if current.behind_count:
            self.run(
                [
                    "merge",
                    "--ff-only",
                    "--",
                    f"refs/remotes/{self.remote}/{self.branch}",
                ]
            )
        return self.require_state()
