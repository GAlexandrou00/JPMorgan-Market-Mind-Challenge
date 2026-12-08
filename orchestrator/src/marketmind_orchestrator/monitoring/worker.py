"""Independent worker: no local workflow/session authority is constructed."""

import asyncio
from pathlib import Path
from marketmind_orchestrator.runtime.store import LocalStore
from marketmind_orchestrator.auth.oauth import OAuthService
from marketmind_orchestrator.auth.plan_usage import PlanUsageGate
from marketmind_orchestrator.auth.credentials import ProtectedFileCredentialStore
from marketmind_orchestrator.runtime.agents import AgentRuntime
from marketmind_orchestrator.forecast_repository import GitForecastRepository
from .storage import MonitoringStore
from .service import MonitoringService


def build_worker(settings):
    repo = GitForecastRepository.from_settings(settings)
    root = settings.monitoring_root or settings.state_db.parent / "monitoring"
    if root.resolve().is_relative_to(repo.root):
        raise ValueError("Monitoring operational state must be outside forecasting Git")
    store = MonitoringStore(root)
    auth_store = LocalStore(settings.state_db.parent / "app")
    from uuid import uuid4

    auth_store.put_if_absent("host_id", "urn:uuid:" + str(uuid4()))
    credentials = None
    if settings.monitoring_credential_file:
        credentials = ProtectedFileCredentialStore(settings.monitoring_credential_file)
        account = credentials.metadata()
        auth_store.put("account", account)
        auth_store.put("registration", {"client_id": account["client_id"]})
    oauth = OAuthService(auth_store, credentials=credentials)
    gate = PlanUsageGate(auth_store)
    runtime = AgentRuntime(
        oauth, repo, settings.app_root / "skills", model=settings.agent_model, gate=gate
    )
    return MonitoringService(
        repo,
        store,
        runtime,
        gate,
        deployment=settings.monitoring_deployment,
        worker_mode=True,
    )


async def run_worker(settings, *, daemon=False, once=False):
    service = build_worker(settings)
    try:
        if daemon:
            await service.daemon()
        else:
            await service.tick()
    finally:
        await service.runtime.oauth.http.aclose()
