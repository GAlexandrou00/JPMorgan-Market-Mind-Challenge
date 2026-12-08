"""Deterministic control plane with deferred executors.

Import CoreOrchestrator from .runner explicitly. Eager exports would create a
cycle because the workflow service depends on .storage, not on the coordinator.
"""
