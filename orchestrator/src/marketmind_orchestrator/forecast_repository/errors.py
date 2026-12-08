"""Repository failures never include raw Git output or credentials."""

from marketmind_orchestrator.errors import MarketMindError


class ForecastRepositoryError(MarketMindError):
    pass


class RepositoryIntegrityError(ForecastRepositoryError):
    pass


class RepositoryPathError(ForecastRepositoryError):
    pass


class RepositoryAuthorizationError(ForecastRepositoryError):
    pass


class RepositoryConflictError(ForecastRepositoryError):
    """Dirty, stale, divergent or concurrent state requires caller intervention."""


class GitCommandError(ForecastRepositoryError):
    pass
