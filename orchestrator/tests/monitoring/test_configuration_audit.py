import json
from datetime import timedelta
import pytest, yaml
from conftest import fixture_commit
from marketmind_orchestrator.monitoring.models import MonitoringAssessment, clock
from .conftest import run


@pytest.mark.parametrize(
    "change",
    [
        {"publication": "DANGEROUS"},
        {"ownership": "UNKNOWN"},
        {"timezone": "Not/AZone"},
        {"catch_up": "replay_every_minute"},
        {"max_concurrent_inference": 100},
    ],
)
def test_invalid_runtime_config_rejected(monitor, change):
    watch = monitor.config(1)["watch"]
    watch["runtime"].update(change)
    (monitor.repo.root / "data/round_01/monitoring/watchlist.yaml").write_text(
        yaml.safe_dump(watch)
    )
    fixture_commit(monitor.repo.root)
    with pytest.raises((ValueError, KeyError)):
        monitor.preview(1)


def test_local_path_boundaries_and_missing_watchlist_entry(monitor):
    watch = monitor.config(1)["watch"]
    watch["questions"]["Q01"]["structured_sources"][0]["path"] = ".env"
    (monitor.repo.root / "data/round_01/monitoring/watchlist.yaml").write_text(
        yaml.safe_dump(watch)
    )
    fixture_commit(monitor.repo.root)
    with pytest.raises(ValueError, match="monitoring/inputs"):
        monitor.preview(1)
    del watch["questions"]["Q02"]
    (monitor.repo.root / "data/round_01/monitoring/watchlist.yaml").write_text(
        yaml.safe_dump(watch)
    )
    fixture_commit(monitor.repo.root)
    with pytest.raises(ValueError, match="cover exactly"):
        monitor.preview(1)


def test_future_cutoff_and_forecast_authority_fields_rejected(monitor):
    data = dict(
        round_number=1,
        question_id="Q01",
        information_cutoff=(clock() + timedelta(days=1)).isoformat(),
        status="CLEAR",
        evidence_event_ids=[],
        materiality="LOW",
        what_changed="",
        why_it_matters="",
        affected_assumptions=[],
        affected_forecast_components=[],
        recommended_review_scope=[],
        catalysts_changed=[],
        unresolved_monitoring_gaps=[],
        source_references=[],
        confidence_in_monitoring_assessment="LOW",
    )
    with pytest.raises(ValueError, match="future"):
        MonitoringAssessment.model_validate(data)
    data["information_cutoff"] = clock().isoformat()
    data["official_forecast"] = "Republican win"
    with pytest.raises(ValueError, match="Extra inputs"):
        MonitoringAssessment.model_validate(data)


def test_changed_config_pauses_and_preview_required(monitor):
    monitor.activate(1, monitor.preview(1)["config_version"])
    watch = monitor.config(1)["watch"]
    watch["runtime"]["structured_interval_seconds"] = 600
    (monitor.repo.root / "data/round_01/monitoring/watchlist.yaml").write_text(
        yaml.safe_dump(watch)
    )
    fixture_commit(monitor.repo.root)
    run(monitor.tick())
    assert not monitor.runtime.calls and not any(
        s.enabled for s in monitor.store.schedules()
    )
    assert monitor.summary(1)["config_changed"]


def test_domain_records_compatible_with_real_version1_validators(monitor):
    # Load the read-only validator source without importing or writing the real
    # forecasting package. Only validated temporary records are supplied.
    import importlib.util, sys, types
    from pathlib import Path
    from .conftest import ROOT

    source = (
        ROOT.parent / "research/src/marketmind/monitoring/state.py"
    )
    if not source.exists():
        pytest.skip("Optional local forecasting schema compatibility probe")
    package = types.ModuleType("schema_probe")
    package.__path__ = []
    monitoring = types.ModuleType("schema_probe.monitoring")
    monitoring.__path__ = []
    models = types.ModuleType("schema_probe.models")
    models.timestamp = lambda value: __import__("datetime").datetime.fromisoformat(
        value.replace("Z", "+00:00")
    )
    from marketmind_orchestrator.monitoring.models import utc

    models.timestamp = utc
    supplied = {
        "schema_probe": package,
        "schema_probe.monitoring": monitoring,
        "schema_probe.models": models,
    }
    old = {key: sys.modules.get(key) for key in supplied}
    sys.modules.update(supplied)
    spec = importlib.util.spec_from_file_location(
        "schema_probe.monitoring.state", source
    )
    module = importlib.util.module_from_spec(spec)
    try:
        exec(compile(source.read_text(), str(source), "exec"), module.__dict__)
        monitor.manual(1, "Q01", event_id="schema")
        run(monitor.tick())
        from marketmind_orchestrator.monitoring.repository import history, read_state

        records = history(monitor.repo, 1)
        for row in records["events.jsonl"]:
            module.validate_event(row)
        for row in records["runs.jsonl"]:
            module.validate_run(row)
        module.validate_state(read_state(monitor.repo, 1))
    finally:
        for key, value in old.items():
            if value is None:
                sys.modules.pop(key, None)
            else:
                sys.modules[key] = value


def test_local_input_symlink_cannot_read_other_repo_file(monitor):
    p = monitor.repo.root / "data/round_01/monitoring/inputs/Q01.json"
    p.unlink()
    p.symlink_to(monitor.repo.root / "README.md")
    with pytest.raises(Exception, match="symlink"):
        monitor.preview(1)


def test_dashboard_auth_state_does_not_probe_or_consume_plan(monitor):
    from types import SimpleNamespace

    monitor.runtime.oauth = SimpleNamespace(account=None)
    assert monitor.summary(1)["plan_state"] == "AUTH_REQUIRED"
    monitor.runtime.oauth.account = {"connected": True, "scopes": []}
    assert monitor.summary(1)["plan_state"] == "PLAN_PERMISSION_MISSING"
    monitor.runtime.oauth.account = {
        "connected": True,
        "scopes": ["chatgpt.tokens.use.direct"],
    }
    assert monitor.summary(1)["plan_state"] == "AVAILABLE"
    assert not monitor.runtime.calls


@pytest.mark.parametrize(
    "url",
    [
        "https://example.invalid?api_key=PRIVATE",
        "https://user:secret@example.invalid",
        "file:///etc/passwd",
    ],
)
def test_public_source_config_rejects_credentials_and_schemes(url):
    from marketmind_orchestrator.monitoring.models import Source

    with pytest.raises(ValueError):
        Source(source_id="unsafe", source_type="json", url=url)
