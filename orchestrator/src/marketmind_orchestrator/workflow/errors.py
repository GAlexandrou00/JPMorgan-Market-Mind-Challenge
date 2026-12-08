"""Deterministic workflow failures."""

from marketmind_orchestrator.errors import MarketMindError


class WorkflowError(MarketMindError):
    """Invalid workflow command or unsupported storage schema."""


class InvalidTransitionError(WorkflowError):
    pass


class VersionMismatchError(WorkflowError):
    pass


class ApprovalError(WorkflowError):
    pass


class ReadinessError(WorkflowError):
    pass


class WorkflowConflictError(WorkflowError):
    pass


class IdempotencyConflictError(WorkflowConflictError):
    pass


class WorkflowNotFoundError(WorkflowError):
    pass
