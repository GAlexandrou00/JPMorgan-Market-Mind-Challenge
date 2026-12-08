import asyncio
from pathlib import Path
import socket
import json
import pytest
import yaml
from conftest import fixture_commit
from marketmind_orchestrator.monitoring.models import clock, utc
from marketmind_orchestrator.monitoring.storage import MonitoringStore
from marketmind_orchestrator.monitoring.service import MonitoringService
from marketmind_orchestrator.monitoring.collectors import CollectorRegistry
from marketmind_orchestrator.auth.plan_usage import PlanUsageGate
from marketmind_orchestrator.forecast_repository import GitForecastRepository
from marketmind_orchestrator.runtime.store import LocalStore

ROOT = Path(__file__).resolve().parents[2]


def configure(
    root, *, web=False, number=1, ownership="LOCAL", publication="APPLY_AND_COMMIT"
):
    base = root / f"data/round_{number:02d}/monitoring"
    base.mkdir(parents=True, exist_ok=True)
    watch = dict(
        schema_version=1,
        round=number,
        scan_policy=dict(
            regular=dict(frequency="daily", lookback_hours=48),
            deep=dict(approximately_every_days=3, lookback_days=7),
        ),
        runtime=dict(
            structured_interval_seconds=3600,
            ownership=ownership,
            publication=publication,
        ),
        questions={
            q: dict(
                status="ready",
                structured_sources=[
                    dict(
                        source_id=q + "-value",
                        source_type="local_json",
                        path=f"data/round_{number:02d}/monitoring/inputs/{q}.json",
                        pointer=["value"],
                        min_interval_seconds=1,
                    )
                ],
                search_topics=["synthetic neutral public evidence"] if web else [],
                materiality_rules=[],
                variables=[],
                unstructured_sources=[],
            )
            for q in ("Q01", "Q02")
        },
    )
    (base / "watchlist.yaml").write_text(yaml.safe_dump(watch))
    (base / "catalysts.yaml").write_text(
        yaml.safe_dump(dict(schema_version=1, round=number, events=[]))
    )
    (base / "state.json").write_text(
        json.dumps(
            dict(
                schema_version=1,
                last_successful_scan=None,
                last_deep_sweep=None,
                last_final_reconciliation=None,
                seen_information=[],
                fingerprints=[],
                source_versions={},
                last_values={},
            )
        )
    )
    (base / "events.jsonl").write_text("")
    (base / "runs.jsonl").write_text("")
    (base / "digest.md").write_text("# Monitoring incomplete\n")
    (base / "inputs").mkdir(exist_ok=True)
    for qid in ("Q01", "Q02"):
        (base / "inputs" / f"{qid}.json").write_text('{"value":1}')
    fixture_commit(root)
    return watch


class ReviewRuntime:
    def __init__(self):
        self.calls = []
        self.failure = None
        self.status = "NEW_NO_UPDATE_REQUIRED"
        self.override = {}

    async def run(self, role, *, number, target, payload, monitoring):
        assert monitoring and role.value == "QuestionResearchAgent"
        self.calls.append(payload)
        if self.failure:
            raise self.failure
        data = payload["monitoring"]
        output = dict(
            round_number=number,
            question_id=target,
            information_cutoff=data["information_cutoff"],
            status=self.status,
            evidence_event_ids=[e["event_id"] for e in data["events"]],
            materiality="LOW",
            what_changed="Synthetic observed source changed",
            why_it_matters="Reviewed neutral test evidence",
            affected_assumptions=[],
            affected_forecast_components=[],
            recommended_review_scope=[],
            catalysts_changed=[],
            unresolved_monitoring_gaps=[],
            source_references=[],
            confidence_in_monitoring_assessment="MEDIUM",
        )
        output.update(self.override)
        return dict(output=output, items=[])


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def rejected(*args, **kwargs):
        raise AssertionError("Phase 10 tests must not use external network")

    monkeypatch.setattr(socket.socket, "connect", rejected)
    monkeypatch.setenv("OPENAI_API_KEY", "DO_NOT_USE_MONITORING")


@pytest.fixture
def monitor(repo_tree, tmp_path):
    configure(repo_tree)
    repo = GitForecastRepository(repo_tree)
    store = MonitoringStore(tmp_path / "monitoring")
    gate = PlanUsageGate(LocalStore(tmp_path / "auth"))
    runtime = ReviewRuntime()
    return MonitoringService(repo, store, runtime, gate)


def run(coro):
    return asyncio.run(coro)
