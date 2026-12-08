import asyncio, json
from types import SimpleNamespace
from pathlib import Path
from itertools import count
from datetime import timedelta
import pytest
from conftest import fixture_commit
from test_workflow import (
    active_round,
    question_ready,
    allocation_approved,
    research_approved,
)
from marketmind_orchestrator.workflow import WorkflowService
from marketmind_orchestrator.workflow.states import (
    QuestionWorkflowState as Q,
    ApprovalStatus,
)
from marketmind_orchestrator.config import Settings
from marketmind_orchestrator.runtime.store import LocalStore
from marketmind_orchestrator.monitoring.service import ingest_updates, MonitoringService
from marketmind_orchestrator.monitoring.repository import history
from .conftest import run


def app_for(monitor, tmp_path):
    settings = Settings(state_db=tmp_path / "workflow.sqlite3")
    app = SimpleNamespace(
        workflow=WorkflowService(settings),
        repository=monitor.repo,
        store=LocalStore(tmp_path / "application"),
        control_lock=asyncio.Lock(),
        tasks={},
    )
    seq = count()
    eid = lambda: "human:" + str(next(seq))
    active_round(app.workflow, eid, ids=("Q01", "Q02"))
    app.store.put("rounds", [1])
    return app, eid


def test_update_persisted_first_invalidates_allocation_exactly_once(monitor, tmp_path):
    app, eid = app_for(monitor, tmp_path)
    for q in ("Q01", "Q02"):
        question_ready(app.workflow, eid, q)
    allocation_approved(app.workflow, eid)
    monitor.app = app
    monitor.runtime.status = "UPDATE_REQUIRED"
    monitor.manual(1, "Q01", event_id="material")
    run(monitor.tick())
    assert history(monitor.repo, 1)["runs.jsonl"][0]["notes"]["assessment"]
    assert app.workflow.get_question(1, "Q01").state == Q.RESEARCHING
    assert not app.workflow.get_round_readiness(1).ready
    approvals = app.workflow.get_approvals(1)
    assert all(
        a.status == ApprovalStatus.INVALIDATED
        for a in approvals
        if a.question_id == "Q01" or a.question_id is None
    )
    before = app.workflow.get_snapshot(1)
    run(ingest_updates(app, monitor))
    assert app.workflow.get_snapshot(1) == before
    assert monitor.store.get("notice:1:Q01")["status"] == "APPLIED"


def test_researching_notice_without_duplicate_invalidation(monitor, tmp_path):
    app, eid = app_for(monitor, tmp_path)
    app.workflow.start_research(1, "Q01", event_id=eid())
    revision = app.workflow.get_question(1, "Q01").revision
    monitor.app = app
    monitor.runtime.status = "UPDATE_REQUIRED"
    monitor.manual(1, "Q01", event_id="notice")
    run(monitor.tick())
    assert app.workflow.get_question(1, "Q01").revision == revision
    assert monitor.store.get("notice:1:Q01")["status"] == "NOTICE_ONLY"


def test_remote_signal_ingested_and_old_research_obsolete(monitor, tmp_path):
    app, eid = app_for(monitor, tmp_path)
    question_ready(app.workflow, eid, "Q01")
    monitor.runtime.status = "UPDATE_REQUIRED"
    monitor.deployment = "REMOTE"
    # Independent remote collector does not construct/access local Workflow.
    assert monitor.app is None
    monitor.manual(1, "Q01", event_id="remote")
    run(monitor.tick())
    assert app.workflow.get_question(1, "Q01").state == Q.READY_FOR_ALLOCATION
    run(ingest_updates(app, monitor))
    assert app.workflow.get_question(1, "Q01").state == Q.RESEARCHING
    before = app.workflow.get_snapshot(1)
    run(ingest_updates(app, monitor))
    assert app.workflow.get_snapshot(1) == before


def test_stale_version_never_invalidates_newer_research(monitor, tmp_path):
    app, eid = app_for(monitor, tmp_path)
    question_ready(app.workflow, eid, "Q01")
    monitor.app = app
    monitor.runtime.status = "UPDATE_REQUIRED"

    # Persist with baseline R1, simulate crash before local ingestion.
    async def scenario():
        identities = monitor.manual(1, "Q01", event_id="old")
        job = monitor.store.claim(identities[0], owner=monitor.owner)
        saved = monitor.app

        async def no_ingest(*args):
            pass

        import marketmind_orchestrator.monitoring.service as module

        original = module.ingest_updates
        module.ingest_updates = no_ingest
        try:
            await monitor.execute(job)
        finally:
            module.ingest_updates = original
        app.workflow.invalidate_research(
            1, "Q01", "human newer evidence", event_id=eid()
        )
        app.workflow.mark_research_ready(1, "Q01", "R2", event_id=eid())
        app.workflow.approve_research(1, "Q01", "R2", event_id=eid())
        await ingest_updates(app, monitor)

    run(scenario())
    assert app.workflow.get_question(1, "Q01").current_research_version == "R2"
    assert app.workflow.get_question(1, "Q01").state == Q.RESEARCH_APPROVED
    assert monitor.store.get("notice:1:Q01")["status"] == "OBSOLETE"


def test_crash_after_assessment_before_invalidation_recovery(monitor, tmp_path):
    app, eid = app_for(monitor, tmp_path)
    question_ready(app.workflow, eid, "Q01")
    monitor.runtime.status = "UPDATE_REQUIRED"
    monitor.manual(1, "Q01", event_id="crash")
    run(monitor.tick())
    fresh = MonitoringService(
        monitor.repo, monitor.store, monitor.runtime, monitor.gate, app=app
    )
    run(ingest_updates(app, fresh))
    assert app.workflow.get_question(1, "Q01").state == Q.RESEARCHING
    assert (
        len(
            [
                e
                for e in app.workflow.get_events(1)
                if e.event_id.startswith("monitoring:")
            ]
        )
        == 1
    )


def test_inflight_publication_signal_remains_pending(monitor, tmp_path):
    app, eid = app_for(monitor, tmp_path)
    question_ready(app.workflow, eid, "Q01")
    monitor.app = app
    monitor.runtime.status = "UPDATE_REQUIRED"
    app.store.put("review_lock", {"question_id": "Q02"})
    monitor.manual(1, "Q01", event_id="locked")
    run(monitor.tick())
    assert app.workflow.get_question(1, "Q01").state == Q.READY_FOR_ALLOCATION
    assert monitor.store.jobs()[0]["status"] == "PENDING_REPOSITORY_PERSISTENCE"
    app.store.put("review_lock", None)
    run(monitor.tick())
    run(ingest_updates(app, monitor))
    assert app.workflow.get_question(1, "Q01").state == Q.RESEARCHING


def test_benign_monitoring_preserves_research_evidence_resolution(monitor, tmp_path):
    from marketmind_orchestrator.runtime.snapshots import (
        research_snapshot,
        resolve_research,
    )
    from .conftest import ROOT

    app, eid = app_for(monitor, tmp_path)
    app.skills_root = ROOT / "skills"
    app.monitoring = monitor
    app.workflow.start_research(1, "Q01", event_id=eid())
    token = research_snapshot(app, 1, "Q01")
    app.workflow.mark_research_ready(1, "Q01", token, event_id=eid())
    app.workflow.approve_research(1, "Q01", token, event_id=eid())
    before = resolve_research(app, token, 1, "Q01")
    monitor.app = app
    monitor.manual(1, "Q01", event_id="benign")
    run(monitor.tick())
    assert resolve_research(app, token, 1, "Q01") == before
    assert app.workflow.get_question(1, "Q01").current_research_version == token
    protected = monitor.repo.root / "README.md"
    protected.write_text("Unrelated approved baseline change")
    fixture_commit(monitor.repo.root)
    with pytest.raises(ValueError, match="outside monitoring"):
        resolve_research(app, token, 1, "Q01")


@pytest.mark.parametrize(
    "mutation",
    ["none", "collection", "assessment", "gap", "state", "pending", "events_reverted"],
)
def test_empty_configuration_check_preserves_only_unchanged_research(
    monitor, tmp_path, mutation
):
    import yaml
    from marketmind_orchestrator.runtime.snapshots import (
        research_snapshot,
        resolve_research,
    )
    from .conftest import ROOT

    watch = monitor.repo.root / "data/round_01/monitoring/watchlist.yaml"
    config = yaml.safe_load(watch.read_text())
    config["questions"]["Q01"].update(
        status="needs_research", structured_sources=[], search_topics=[]
    )
    watch.write_text(yaml.safe_dump(config))
    fixture_commit(monitor.repo.root)
    app, eid = app_for(monitor, tmp_path)
    app.skills_root = ROOT / "skills"
    app.monitoring = monitor
    monitor.app = app
    app.workflow.start_research(1, "Q01", event_id=eid())
    token = research_snapshot(app, 1, "Q01")
    app.workflow.mark_research_ready(1, "Q01", token, event_id=eid())
    app.workflow.approve_research(1, "Q01", token, event_id=eid())
    approved = app.workflow.get_approvals(1)
    monitor.manual(1, "Q01", event_id="empty")
    run(monitor.tick())
    base = monitor.repo.root / "data/round_01/monitoring"
    if mutation in {"collection", "assessment", "gap"}:
        path = base / "runs.jsonl"
        row = json.loads(path.read_text())
        if mutation == "collection":
            row.update(attempted_sources=["source"], failed_sources=["source"])
        elif mutation == "assessment":
            row["notes"]["assessment"] = {"status": "UPDATE_REQUIRED"}
        else:
            row["notes"]["gaps"] = ["Unknown coverage failure"]
        path.write_text(json.dumps(row) + "\n")
        fixture_commit(monitor.repo.root)
    elif mutation == "state":
        path = base / "state.json"
        state = json.loads(path.read_text())
        state["last_values"] = {"new": 1}
        path.write_text(json.dumps(state))
        fixture_commit(monitor.repo.root)
    elif mutation == "events_reverted":
        path = base / "events.jsonl"
        original = path.read_bytes()
        path.write_bytes(original + b"new evidence later removed\n")
        fixture_commit(monitor.repo.root)
        path.write_bytes(original)
        fixture_commit(monitor.repo.root)
    elif mutation == "pending":
        monitor.store.pending = lambda number: [{"question_id": "Q01"}]
    if mutation == "none":
        assert resolve_research(app, token, 1, "Q01")
    else:
        with pytest.raises(ValueError, match="incomplete|awaits interpretation"):
            resolve_research(app, token, 1, "Q01")
    assert app.workflow.get_approvals(1) == approved
    assert monitor.summary(1)["questions"]["Q01"]["status"] == "MONITORING_INCOMPLETE"
