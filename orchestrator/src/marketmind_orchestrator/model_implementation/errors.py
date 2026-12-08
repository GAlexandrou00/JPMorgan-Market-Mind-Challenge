from marketmind_orchestrator.errors import MarketMindError
from .schemas import FailureCode


class ImplementationError(MarketMindError):
    def __init__(self, code: FailureCode, message: str, *, exit_code=None):
        self.code = code
        self.exit_code = exit_code
        super().__init__(message)


class JobConflictError(MarketMindError):
    pass
