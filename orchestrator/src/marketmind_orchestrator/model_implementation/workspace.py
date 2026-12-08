"""Independent local clone, no shared objects/worktree/remote publication target."""

import hashlib
import shutil
import tempfile
from pathlib import Path
from marketmind_orchestrator.forecast_repository import GitForecastRepository
from .errors import ImplementationError
from .schemas import FailureCode


class ImplementationWorkspace:
    def __init__(self, source, expected_head, *, max_file_bytes=32_000_000):
        self.source, self.expected_head = source, expected_head
        self.max_file_bytes = max_file_bytes
        self.temporary = None

    def create(self):
        self.temporary = Path(
            tempfile.mkdtemp(prefix="marketmind-implementation-")
        ).resolve()
        self.path = self.temporary / "repository"
        self.source.git.run(
            [
                "-c",
                "core.hooksPath=/dev/null",
                "clone",
                "--no-local",
                "--no-hardlinks",
                "--no-checkout",
                "--",
                str(self.source.root),
                str(self.path),
            ],
            timeout=60,
        )
        self.repo = GitForecastRepository(
            self.path, branch=self.source.git.branch, remote=self.source.git.remote
        )
        for remote in self.repo.git.run(["remote"]).decode().splitlines():
            self.repo.git.run(["remote", "remove", remote])
        self.repo.git.run(
            [
                "-c",
                "core.hooksPath=/dev/null",
                "checkout",
                "--detach",
                self.expected_head,
            ]
        )
        if (
            self.repo.snapshot().head_sha != self.expected_head
            or not self.repo.snapshot().detached_head
        ):
            raise ImplementationError(
                FailureCode.PREFLIGHT_FAILED,
                "Isolated clone does not match exact detached HEAD",
            )
        self.baseline = self.inventory()
        self.metadata_baseline = self.metadata()
        return self

    def metadata(self):
        git = self.repo.git
        return (
            git.head(),
            git.current_branch(),
            git.run(["remote"]),
            git.run(["config", "--local", "--list", "-z"]),
            git.run(["for-each-ref", "--format=%(refname) %(objectname)"]),
            git.run(["reflog", "--all", "--format=%H %gD"]),
        )

    def inventory(self):
        files = {}
        for target in sorted(self.path.rglob("*")):
            relative = target.relative_to(self.path).as_posix()
            if relative == ".git" or relative.startswith(".git/"):
                continue
            if target.is_symlink():
                raise ImplementationError(
                    FailureCode.OUT_OF_SCOPE_CHANGE,
                    "Symlink artifacts are not implementation deliverables",
                )
            if target.is_dir():
                continue
            ref = self.repo.read_artifact(relative, repository_head=self.expected_head)
            if ref.size_bytes > self.max_file_bytes:
                raise ImplementationError(
                    FailureCode.OUT_OF_SCOPE_CHANGE,
                    "Implementation artifact exceeds configured size limit",
                )
            files[relative] = (ref.content_version, target.stat().st_mode & 0o777)
        return files

    def changes(self):
        current = self.inventory()
        changed = {
            p
            for p in set(current) | set(self.baseline)
            if current.get(p) != self.baseline.get(p)
        }
        return tuple(sorted(changed | set(self.repo.snapshot().changed_paths)))

    def audit(self, authorization):
        if self.metadata() != self.metadata_baseline:
            raise ImplementationError(
                FailureCode.OUT_OF_SCOPE_CHANGE,
                "Isolated Git HEAD/refs/config/remotes changed",
            )
        current = self.inventory()
        changed = tuple(
            sorted(
                path
                for path in set(current) | set(self.baseline)
                if current.get(path) != self.baseline.get(path)
            )
        )
        status = self.repo.snapshot()
        changed = tuple(sorted(set(changed) | set(status.changed_paths)))
        allowed = {
            self.repo.resolve_path(p, write=True)[0]
            for p in authorization.allowed_paths
        }
        if set(changed) - allowed:
            raise ImplementationError(
                FailureCode.OUT_OF_SCOPE_CHANGE,
                "Changes exceed exact authorized paths: "
                + ", ".join(sorted(set(changed) - allowed)),
            )
        for path in changed:
            if path in current and path in self.baseline:
                if current[path][1] != self.baseline[path][1]:
                    raise ImplementationError(
                        FailureCode.OUT_OF_SCOPE_CHANGE,
                        "File-mode changes are unsupported",
                    )
                permitted = authorization.allow_modify
            elif path in current:
                if current[path][1] != 0o644:
                    raise ImplementationError(
                        FailureCode.OUT_OF_SCOPE_CHANGE,
                        "New executable/nonstandard-mode artifacts are unsupported",
                    )
                permitted = authorization.allow_create
            else:
                permitted = authorization.allow_delete
            if not permitted:
                raise ImplementationError(
                    FailureCode.OUT_OF_SCOPE_CHANGE,
                    "Required create/modify/delete permission is absent",
                )
        return changed

    def cleanup(self):
        if self.temporary is not None:
            shutil.rmtree(self.temporary)
