"""Repository adapter for explicit runtime composition; import performs no I/O."""

from .adapter import GitForecastRepository
from .schemas import (
    ArtifactManifest,
    DiffSummary,
    QuestionRepositoryContext,
    RepositoryArtifactRef,
    RepositoryAuthorityBundle,
    RepositoryChange,
    RepositoryDocument,
    RepositorySnapshot,
    RepositoryUpdate,
    RepositoryWriteAuthorization,
    RoundRepositoryContext,
)

__all__ = [
    "GitForecastRepository",
    "ArtifactManifest",
    "DiffSummary",
    "QuestionRepositoryContext",
    "RepositoryArtifactRef",
    "RepositoryAuthorityBundle",
    "RepositoryChange",
    "RepositoryDocument",
    "RepositorySnapshot",
    "RepositoryUpdate",
    "RepositoryWriteAuthorization",
    "RoundRepositoryContext",
]
