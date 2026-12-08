"""Lightweight proposal factory: explicit isolated roots, no Application/LocalStore."""

from pathlib import Path
from .coordinator import ProposalCoordinator
from .handlers import base_handlers
from .registry import StepRegistry


def default_manifest():
    return Path(__file__).resolve().parents[3] / "config/step_plan.json"


def create_coordinator(workspace, state_root, *, manifest=None, clock=None):
    from .science import numerical_handlers

    registry = StepRegistry.load(
        manifest or default_manifest(), base_handlers() | numerical_handlers()
    )
    return ProposalCoordinator(
        state_root, workspace, registry, **({"clock": clock} if clock else {})
    )
