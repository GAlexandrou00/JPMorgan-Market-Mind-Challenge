"""Control-plane contract failures, separate from analytical judgment."""

from marketmind_orchestrator.errors import MarketMindError


class OrchestrationError(MarketMindError):
    pass


class ResultContractError(OrchestrationError):
    pass


class StaleActionError(OrchestrationError):
    pass


class AuthorizationCeilingError(ResultContractError):
    pass
