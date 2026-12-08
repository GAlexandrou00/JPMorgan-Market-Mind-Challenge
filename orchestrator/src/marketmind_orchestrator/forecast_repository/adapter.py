"""Forecasting source-of-truth adapter, independent of workflow and agent runtime."""

import hashlib
import json
import stat
from pathlib import Path, PurePosixPath
from .errors import (
    RepositoryConflictError,
    RepositoryIntegrityError,
    RepositoryPathError,
)
from .git import GitAccess
from .readers import parse
from .schemas import ArtifactManifest, RepositoryArtifactRef, RepositoryDocument


class GitForecastRepository:
    def __init__(self, root: Path, *, branch: str = "main", remote: str = "origin"):
        self.git = GitAccess(root, branch=branch, remote=remote)
        self.root = self.git.root

    @classmethod
    def from_settings(cls, settings):
        return cls(
            settings.forecasting_repo,
            branch=settings.forecast_branch,
            remote=settings.forecast_remote,
        )

    def resolve_path(
        self, path: str, *, write: bool = False, allow_directory: bool = False
    ) -> tuple[str, Path]:
        if not isinstance(path, str) or not path or "\0" in path or "\\" in path:
            raise RepositoryPathError("Invalid repository-relative path")
        value = PurePosixPath(path)
        if (
            value.is_absolute()
            or ".." in value.parts
            or any(p.lower() == ".git" for p in value.parts)
        ):
            raise RepositoryPathError(
                "Path escapes repository or addresses Git internals"
            )
        normalized = value.as_posix()
        if normalized == ".":
            raise RepositoryPathError("A file path is required")
        candidate = self.root / normalized
        try:
            resolved = candidate.resolve()
            resolved.relative_to(self.root)
            # Include resolved aliases into .git as well as lexical paths.
            if any(p.lower() == ".git" for p in resolved.relative_to(self.root).parts):
                raise RepositoryPathError("Git internals are inaccessible")
            for parent in (candidate, *candidate.parents):
                if parent == self.root:
                    break
                if write and parent.is_symlink():
                    raise RepositoryPathError("Writes through symlinks are forbidden")
            if resolved.exists() and not (
                stat.S_ISREG(resolved.stat().st_mode)
                or allow_directory
                and resolved.is_dir()
            ):
                raise RepositoryPathError("Artifact must be a regular file")
        except (ValueError, OSError, RuntimeError):
            raise RepositoryPathError(
                "Path cannot be safely resolved inside repository"
            ) from None
        return normalized, candidate

    def snapshot(self):
        return self.git.snapshot()

    def require_authoritative_state(self, *, expected_head=None, expected_branch=None):
        return self.git.require_state(
            expected_head=expected_head, branch=expected_branch
        )

    def fetch_remote(self):
        return self.git.fetch_remote()

    def fast_forward(self, *, expected_head):
        return self.git.fast_forward(expected_head=expected_head)

    def read_artifact(self, path: str, *, repository_head: str | None = None):
        normalized, target = self.resolve_path(path)
        head = repository_head or self.git.head()
        if not target.exists():
            return RepositoryArtifactRef(
                relative_path=normalized,
                content_sha256=None,
                size_bytes=0,
                repository_head=head,
                exists=False,
                kind=target.suffix.lstrip("."),
            )
        digest, size = hashlib.sha256(), 0
        try:
            with target.open("rb") as stream:
                while block := stream.read(65536):
                    digest.update(block)
                    size += len(block)
        except OSError:
            raise RepositoryIntegrityError(
                f"Cannot read artifact: {normalized}"
            ) from None
        return RepositoryArtifactRef(
            relative_path=normalized,
            content_sha256=digest.hexdigest(),
            size_bytes=size,
            repository_head=head,
            exists=True,
            kind=target.suffix.lstrip("."),
        )

    def read_document(self, path: str, *, repository_head: str | None = None):
        normalized, target = self.resolve_path(path)
        try:
            raw = target.read_bytes()
        except OSError:
            raise RepositoryIntegrityError(
                f"Missing/unreadable artifact: {normalized}"
            ) from None
        ref = RepositoryArtifactRef(
            relative_path=normalized,
            content_sha256=hashlib.sha256(raw).hexdigest(),
            size_bytes=len(raw),
            exists=True,
            repository_head=repository_head or self.git.head(),
            kind=target.suffix.lstrip("."),
        )
        return RepositoryDocument(ref=ref, data=parse(normalized, raw))

    def read_text(self, path: str):
        _, target = self.resolve_path(path)
        try:
            return target.read_bytes().decode("utf-8")
        except (OSError, UnicodeError):
            raise RepositoryIntegrityError(
                f"Missing/unreadable UTF-8 artifact: {path}"
            ) from None

    def read_structured_file(self, path: str):
        return self.read_document(path)

    def artifact_manifest(self, paths):
        normalized = [self.resolve_path(p)[0] for p in paths]
        if not normalized or len(set(normalized)) != len(normalized):
            raise RepositoryIntegrityError("Manifest requires nonempty unique paths")
        head = self.git.head()
        entries = tuple(
            self.read_artifact(p, repository_head=head) for p in sorted(normalized)
        )
        if any(not ref.exists for ref in entries):
            raise RepositoryIntegrityError("Manifest artifact is missing")
        canonical = json.dumps(
            [(ref.relative_path, ref.content_version) for ref in entries],
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode("utf-8")
        return ArtifactManifest(
            entries=entries,
            token="manifest-v1:" + hashlib.sha256(canonical).hexdigest(),
        )

    def validate_artifact_versions(self, refs, *, expected_head):
        self.git.require_state(expected_head=expected_head, clean=False)
        for ref in refs:
            current = self.read_artifact(ref.relative_path)
            if (current.exists, current.content_version) != (
                ref.exists,
                ref.content_version,
            ):
                raise RepositoryConflictError(
                    f"Artifact version changed: {ref.relative_path}"
                )

    def get_authority_bundle(self):
        from .contexts import authority_bundle

        return authority_bundle(self)

    def get_round_context(self, round_number, *, allow_dirty=False):
        from .contexts import round_context

        return round_context(self, round_number, allow_dirty=allow_dirty)

    def get_question_context(self, round_number, question_id, *, allow_dirty=False):
        from .contexts import question_context

        return question_context(
            self, round_number, question_id, allow_dirty=allow_dirty
        )

    def read_diff(self, *, staged=False, paths=None):
        """Explicit textual review only; never logged or stored in workflow SQLite."""
        args = ["diff", "--no-ext-diff", "--no-textconv"]
        if staged:
            args.append("--cached")
        if paths is not None:
            args += ["--", *(self.resolve_path(path)[0] for path in paths)]
        return self.git.run(args).decode("utf-8", errors="replace")

    def validate_change_scope(self, authorization):
        from .writes import validate_scope

        return validate_scope(self, authorization)

    def apply_authorized_writes(self, authorization, updates):
        from .writes import apply_writes

        return apply_writes(self, authorization, updates)

    def commit_authorized_changes(self, authorization, message):
        from .writes import commit_changes

        return commit_changes(self, authorization, message)

    def unstage_authorized_changes(self, authorization):
        """Restore only the authorized index paths after a failed scoped commit."""
        from .writes import unstage_changes

        return unstage_changes(self, authorization)

    def push_authorized_head(self, authorization):
        from .writes import push_head

        return push_head(self, authorization)
