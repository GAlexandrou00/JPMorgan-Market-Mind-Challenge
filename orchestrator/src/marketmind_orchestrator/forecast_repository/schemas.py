"""Immutable envelopes; parsed analytical data remains caller-owned transport data."""

from datetime import datetime
from pathlib import Path
from typing import Any
from pydantic import BaseModel, ConfigDict, Field


class Record(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class RepositoryChange(Record):
    path: str
    status: str
    old_path: str | None = None


class RepositorySnapshot(Record):
    repository_root: Path
    head_sha: str
    branch: str | None
    is_clean: bool
    changes: tuple[RepositoryChange, ...]
    changed_paths: tuple[str, ...]
    remote_name: str
    remote_url_sanitized: str | None
    upstream_ref: str | None
    ahead_count: int | None
    behind_count: int | None
    diverged: bool
    detached_head: bool
    captured_at: datetime


class RepositoryArtifactRef(Record):
    relative_path: str
    content_sha256: str | None
    size_bytes: int
    repository_head: str
    exists: bool
    kind: str

    @property
    def content_version(self) -> str | None:
        return f"sha256:{self.content_sha256}" if self.exists else None


class ArtifactManifest(Record):
    entries: tuple[RepositoryArtifactRef, ...]
    token: str


class RepositoryDocument(Record):
    ref: RepositoryArtifactRef
    data: Any


class RepositoryAuthorityBundle(Record):
    snapshot: RepositorySnapshot
    documents: tuple[RepositoryDocument, ...]


class RoundRepositoryContext(Record):
    snapshot: RepositorySnapshot
    round_number: int
    question_ids: tuple[str, ...]
    questions: RepositoryDocument
    forecasts: RepositoryDocument
    revisions: RepositoryDocument
    results: RepositoryDocument
    monitoring: tuple[RepositoryDocument, ...]


class QuestionRepositoryContext(Record):
    snapshot: RepositorySnapshot
    round_number: int
    question_id: str
    definition: RepositoryDocument
    research: RepositoryDocument
    research_version: str
    forecast: RepositoryDocument
    forecast_state: str
    revisions: RepositoryDocument
    results: RepositoryDocument
    model_outputs: tuple[RepositoryArtifactRef, ...]
    unresolved_model_paths: tuple[str, ...]
    monitoring: tuple[RepositoryDocument, ...]


class RepositoryWriteAuthorization(Record):
    authorization_id: str = Field(min_length=1)
    expected_head: str = Field(pattern=r"^(?:[0-9a-f]{40}|[0-9a-f]{64})$")
    allowed_paths: tuple[str, ...] = Field(min_length=1)
    expected_branch: str = "main"
    reason: str = Field(min_length=1)
    allow_create: bool = False
    allow_modify: bool = False
    allow_delete: bool = False
    allow_commit: bool = False
    allow_push: bool = False


class RepositoryUpdate(Record):
    path: str
    new_bytes: bytes | None
    expected_content_version: str | None = None


class DiffSummary(Record):
    snapshot: RepositorySnapshot
    changes: tuple[RepositoryChange, ...]
    authorized_paths: tuple[str, ...]
