"""Participant-started phases: synthetic state only, no live inference."""

import asyncio
from datetime import datetime, timezone, timedelta
import pytest
from pydantic import ValidationError
from test_supervisor import rig, review, protected
from marketmind_orchestrator.runtime import cycle as C, supervisor as S
from marketmind_orchestrator.runtime.store import LocalStore, session_id
from marketmind_orchestrator.runtime.routing import SUPERVISOR
from marketmind_orchestrator.runtime.runs import execute
from marketmind_orchestrator.workflow.schemas import ApprovalRecord
from marketmind_orchestrator.auth.plan_usage import classify


def state(app, **changes):
    base = dict(
        id="cycle-test",
        phase="RESEARCHING",
        round_number=1,
        started_at=datetime.now(timezone.utc).isoformat(),
        owned_runs=[],
        retry_counts={},
        pending_followups=[],
        review_count=0,
        next_retry_at=None,
        deadline=None,
    )
    C.save(app, 1, base | changes)
    return C.get(app, 1)


def test_start_idempotent_and_durable(rig):
    app = rig

    async def scenario():
        before = protected(app)
        workflow = app.workflow.get_snapshot(1)
        first = await C.start(app, 1, "click")
        again = await C.start(app, 1, "duplicate-click")
        assert first["id"] == again["id"]
        authorization = app.store.load_snapshot(first["authorization_version"])
        assert (
            authorization["actor"] == "HUMAN_PARTICIPANT"
            and authorization["event_id"] == "click"
        )
        assert (
            app.store.load_snapshot(first["history_version"])["phase"] == "RESEARCHING"
        )
        assert LocalStore(app.store.root).get(C.KEY + "1")["id"] == first["id"]
        assert app.workflow.get_snapshot(1) == workflow and protected(app) == before

    asyncio.run(scenario())


def test_sol_supervisor_actor_and_frozen_model(rig):
    app = rig
    app.store.put("supervisor_model", "gpt-6.1-sol")
    app.store.put("supervisor_effort", "high")
    run = asyncio.run(review(app))
    assert app.store.history(session_id(1, "Q01"))[-1]["actor"] == "SUPERVISOR_AGENT"
    app.store.put("supervisor_model", "gpt-6-astra")
    app.store.put("supervisor_effort", None)
    assert app.store.request(run["id"])["_routing"]["model"] == "gpt-6.1-sol"
    assert S.dashboard(app, 1)["latest"]["model"] == "gpt-6.1-sol"


def test_research_cycle_pauses_usage_without_approval_or_writes(rig):
    app = rig

    async def scenario():
        run = await S.start(app, 1, "paused")
        app.runtime.fail = classify("subscription_sharing_usage_limit_exceeded")
        await execute(app, run["id"])
        before = protected(app)
        workflow = app.workflow.get_snapshot(1)
        state(app, owned_runs=[run["id"]])
        await C.tick(app, 1)
        saved = C.get(app, 1)
        assert saved["phase"] == "PAUSED_USAGE_LIMIT"
        assert datetime.fromisoformat(saved["next_retry_at"]) > datetime.now(
            timezone.utc
        ) + timedelta(minutes=14)
        calls = len(app.runtime.calls)
        await C.tick(app, 1)
        assert len(app.runtime.calls) == calls
        assert protected(app) == before and app.workflow.get_snapshot(1) == workflow
        assert not app.workflow.get_approvals(1)

    asyncio.run(scenario())


def test_technical_review_recovery_does_not_publish_as_research(rig):
    app = rig
    run = app.store.reserve(
        action_id="qa",
        role=SUPERVISOR,
        number=1,
        target="Q01",
        payload={"kind": "cycle-technical-review"},
    )
    app.store.claim(run["id"])
    token = app.store.snapshot("qa-test", 1, "Q01", {"verdict": "PASS"})
    app.store.finish(run["id"], "COMPLETED", output_version=token)
    history = app.store.history(session_id(1, "Q01"))
    S.recover(app)
    assert app.store.history(session_id(1, "Q01")) == history
    assert S.dashboard(app, 1)["latest"] is None


@pytest.mark.parametrize(
    "verdict,instruction", [("PASS", "change"), ("REVISE", None), ("APPROVE", None)]
)
def test_technical_schema_fails_closed(verdict, instruction):
    with pytest.raises(ValidationError):
        C.TechnicalReview(
            snapshot_id="snapshot",
            question_id="Q01",
            verdict=verdict,
            rationale="Check",
            revision_instruction=instruction,
        )


def test_no_delegation_no_ai_approval(rig):
    with pytest.raises(ValueError, match="No participant"):
        C.check_delegated_review(rig, 1, "Q01", "implementation", "decision")
    assert not rig.workflow.get_approvals(1)


@pytest.mark.parametrize("kind", ["RESEARCH", "ALLOCATION"])
def test_ai_cannot_be_research_or_allocation_approval(kind):
    with pytest.raises(ValidationError):
        ApprovalRecord(
            approval_id="a",
            approval_type=kind,
            status="ACTIVE",
            round_number=1,
            question_id=None if kind == "ALLOCATION" else "Q01",
            subject_version="v",
            actor="AI_SUPERVISOR",
            approved_at=datetime.now(timezone.utc),
            source_event_id="e",
        )


@pytest.mark.parametrize(
    "answer,probs,confidence",
    [
        ("NaN", ("0.2", "0.3", "0.5"), None),
        ("1", ("0.2", "0.3", "0.6"), None),
        ("1", ("-0.1", "0.3", "0.8"), None),
    ],
)
def test_submission_candidate_rejects_invalid_numbers(answer, probs, confidence):
    with pytest.raises((ValidationError, ValueError)):
        C.SubmissionCandidate(
            schema_version=1,
            question_id="Q01",
            research_version="v",
            answer=answer,
            unit="fixture",
            confidence=confidence,
            p_bullseye=probs[0],
            p_partial_only=probs[1],
            p_miss=probs[2],
            evidence_notes="Synthetic",
        )


def test_phase_package_stale_and_existing_lock_block_before_approvals(rig):
    from marketmind_orchestrator.runtime.snapshots import research_snapshot

    app = rig
    package = {
        "questions": {
            q: research_snapshot(app, 1, q)
            for q in app.workflow.get_round(1).required_question_ids
        }
    }
    token = app.store.snapshot("implementation-go-ahead", 1, None, package)
    state(app, phase="READY_FOR_IMPLEMENTATION_REVIEW", package_version=token)
    app.store.put("review_lock", {"phase": "RUNNING"})
    with pytest.raises(ValueError, match="publication"):
        asyncio.run(C.implement(app, 1, token, "go-ahead"))
    assert not app.workflow.get_approvals(1)
    app.store.put("review_lock", None)
    app.store.append(
        session_id(1, "Q01"),
        "late",
        {
            "role": "user",
            "actor": "HUMAN_PARTICIPANT",
            "content": "New factual constraint",
        },
    )
    with pytest.raises(ValueError, match="research changed"):
        asyncio.run(C.implement(app, 1, token, "go-ahead"))
    assert not app.workflow.get_approvals(1)


def test_v1_migration_preserves_human_records_and_events(tmp_path):
    import sqlite3
    from test_workflow import active_round, research_approved
    from marketmind_orchestrator.config import Settings
    from marketmind_orchestrator.workflow import WorkflowService
    from marketmind_orchestrator.orchestrator.storage import open_storage
    from itertools import count

    ids = count()
    eid = lambda: "migration-" + str(next(ids))
    settings = Settings(state_db=tmp_path / "workflow.sqlite3")
    service = WorkflowService(settings)
    active_round(service, eid)
    research_approved(service, eid)
    approvals = service.get_approvals(1)
    events = service.get_events(1)
    with open_storage(settings) as c:
        sql = c.execute(
            "SELECT sql FROM sqlite_master WHERE name='approvals'"
        ).fetchone()[0]
        old = sql.replace(
            "actor = 'HUMAN_PARTICIPANT' OR (actor = 'AI_SUPERVISOR' AND approval_type = 'IMPLEMENTATION')",
            "actor = 'HUMAN_PARTICIPANT'",
        )
        c.execute("ALTER TABLE approvals RENAME TO approvals_v2")
        c.execute("DROP INDEX active_approval_scope")
        c.execute(old)
        c.execute("INSERT INTO approvals SELECT * FROM approvals_v2")
        c.execute("DROP TABLE approvals_v2")
        c.execute(
            "CREATE UNIQUE INDEX active_approval_scope ON approvals(round_number, COALESCE(question_id, ''), approval_type) WHERE status = 'ACTIVE'"
        )
        c.execute(
            "CREATE TRIGGER approvals_no_delete BEFORE DELETE ON approvals BEGIN SELECT RAISE(ABORT, 'approval history cannot be deleted'); END"
        )
        c.execute("PRAGMA user_version=1")
    migrated = WorkflowService(settings)
    assert migrated.get_approvals(1) == approvals and migrated.get_events(1) == events
    WorkflowService(settings)
    with open_storage(settings) as c:
        assert c.execute("PRAGMA user_version").fetchone()[0] == 2
        assert not c.execute("PRAGMA foreign_key_check").fetchall()
        with pytest.raises(sqlite3.IntegrityError):
            c.execute("DELETE FROM approvals")


def test_delegated_workflow_actor_is_distinct(tmp_path):
    from test_workflow import active_round, implementation_started
    from marketmind_orchestrator.config import Settings
    from marketmind_orchestrator.workflow import WorkflowService
    from itertools import count

    ids = count()
    eid = lambda: "delegate-" + str(next(ids))
    s = WorkflowService(Settings(state_db=tmp_path / "workflow.sqlite3"))
    active_round(s, eid)
    implementation_started(s, eid)
    s.complete_implementation(1, "Q01", "I1", event_id=eid())
    s.approve_implementation_by_supervisor(
        1, "Q01", "I1", delegation="immutable-passed-review", event_id="ai-pass"
    )
    rows = s.get_approvals(1)
    assert [(a.approval_type.value, a.actor) for a in rows] == [
        ("RESEARCH", "HUMAN_PARTICIPANT"),
        ("IMPLEMENTATION", "AI_SUPERVISOR"),
    ]
    before = s.get_events(1)
    s.approve_implementation_by_supervisor(
        1, "Q01", "I1", delegation="immutable-passed-review", event_id="ai-pass"
    )
    assert s.get_events(1) == before


def test_technical_run_output_stale_rejected_without_approval(rig):
    app = rig
    ref = app.repository.read_artifact("README.md")
    inputs = dict(
        review_kind="IMPLEMENTATION",
        question_id="Q01",
        implementation_version="manifest",
        files={"README.md": {"sha256": ref.content_sha256}},
        delegation="authorization",
    )
    token = app.store.snapshot("technical-review-input", 1, "Q01", inputs)
    payload = dict(
        kind="cycle-technical-review",
        snapshot_id=token,
        _routing={"model": "gpt-6.1-sol", "effort": "high"},
    )
    run = app.store.reserve(
        action_id="qa-stale", role=SUPERVISOR, number=1, target="Q01", payload=payload
    )

    async def result(*args, **kwargs):
        p = app.repository.root / "README.md"
        p.write_text(p.read_text() + "\nExternal edit during review")
        return {
            "output": dict(
                snapshot_id=token,
                question_id="Q01",
                verdict="PASS",
                rationale="Synthetic validation",
                revision_instruction=None,
            )
        }

    app.runtime.run = result
    asyncio.run(execute(app, run["id"]))
    assert app.store.run(run["id"])["status"] == "STALE_REJECTED"
    assert not app.workflow.get_approvals(1)
    assert not any(
        "Implementation QA" in i.get("content", "")
        for i in app.store.history(session_id(1, "Q01"))
    )


def test_usage_paused_catalog_can_be_read_without_inference(rig):
    from test_supervisor_ui import client_for

    app = rig
    app.gate.fail(classify("subscription_sharing_usage_limit_exceeded"))
    client, headers, _ = client_for(app)
    response = client.get("/api/models")
    assert response.status_code == 200
    assert "gpt-6.1-sol" in [m["slug"] for m in response.json()["models"]]
    assert app.gate.state["state"] == "PAUSED_USAGE_LIMIT"
    assert not app.runtime.calls


from test_app_workflow import app_rig


def test_exact_implementation_qa_local_commit_and_ai_actor(app_rig, fake_codex):
    import json
    from test_app_workflow import activate, settle
    from conftest import fixture_commit
    from marketmind_orchestrator.model_implementation.codex_cli import CodexCLI
    from marketmind_orchestrator.runtime import review as implementation
    from marketmind_orchestrator.workflow.states import QuestionWorkflowState as Q

    app = app_rig
    questions = app.repository.root / "data/round_01/questions.yaml"
    questions.write_text(
        questions.read_text().replace("title: CPI", "title: CPI\n  unit: percent")
    )
    fixture_commit(app.repository.root)
    original = app.runtime.run

    async def runtime(role, **kwargs):
        if role == SUPERVISOR:
            snap = kwargs["payload"]["supervisor_snapshot"]
            return {
                "output": dict(
                    snapshot_id=snap["snapshot_id"],
                    question_id=snap["question_id"],
                    verdict="PASS",
                    rationale="Synthetic exact-file inspection passed",
                    revision_instruction=None,
                )
            }
        return await original(role, **kwargs)

    app.runtime.run = runtime
    app.store.put("supervisor_model", "fixture-model")

    async def scenario():
        await activate(app)
        run = app.chat(1, "Q01", "Synthetic research", event_id="research")
        await execute(app, run["id"])
        preview = app.review_research(1, "Q01")
        permission = app.store.snapshot(
            "implementation-delegation",
            1,
            None,
            dict(
                actor="HUMAN_PARTICIPANT",
                automatic_technical_review=True,
                research_versions={"Q01": preview["version"]},
            ),
        )
        state(app, phase="IMPLEMENTING", implementation_authorization=permission)
        candidate = dict(
            schema_version=1,
            question_id="Q01",
            research_version=preview["version"],
            answer="1.2",
            unit="percent",
            confidence=None,
            p_bullseye="0.2",
            p_partial_only="0.3",
            p_miss="0.5",
            evidence_notes="Executed synthetic fixture",
        )
        app.executor.cli = CodexCLI(
            str(
                fake_codex(
                    writes={
                        "data/round_01/research/q01_cpi.qmd": "# Executed CPI fixture\n",
                        C.candidate_path(1, "Q01"): json.dumps(candidate),
                    }
                )
            ),
            timeout_seconds=5,
        )
        protected_before = {
            p: app.repository.read_artifact(p).content_sha256
            for p in [
                "data/round_01/forecasts.csv",
                "data/round_01/results.csv",
                "data/round_01/revisions.jsonl",
            ]
        }
        await app.approve_research(
            1,
            "Q01",
            token=preview["version"],
            revision=preview["revision"],
            event_id="human-phase-go-ahead",
        )
        await settle(app)
        q = app.workflow.get_question(1, "Q01")
        assert q.state == Q.AWAITING_IMPLEMENTATION_REVIEW
        saved = C.get(app, 1)
        job = await C.reserve_technical_review(app, 1, saved, "Q01", "IMPLEMENTATION")
        await settle(app)
        assert app.store.run(job["id"])["status"] == "COMPLETED"
        before = app.repository.snapshot().head_sha
        await C.implementation_tick(app, 1, saved)
        assert app.workflow.get_question(1, "Q01").state == Q.READY_FOR_ALLOCATION
        assert (
            app.repository.snapshot().head_sha != before
            and app.repository.snapshot().is_clean
        )
        approvals = app.workflow.get_approvals(1)
        assert [(a.approval_type.value, a.actor) for a in approvals] == [
            ("RESEARCH", "HUMAN_PARTICIPANT"),
            ("IMPLEMENTATION", "AI_SUPERVISOR"),
        ]
        assert not app.store.get("review_lock")
        assert protected_before == {
            p: app.repository.read_artifact(p).content_sha256 for p in protected_before
        }
        assert any(
            i.get("actor") == "SUPERVISOR_AGENT"
            and "Implementation QA: PASS" in i.get("content", "")
            for i in app.store.history(session_id(1, "Q01"))
        )

    asyncio.run(scenario())


def test_legacy_test_identifier_projection_is_secret_safe_and_stable():
    from marketmind_orchestrator.model_implementation.artifacts import (
        safe_test_identifier,
        reject_secrets,
    )

    original = "test_auth[API_KEY=synthetic_fixture_value]"
    safe = safe_test_identifier(original)
    assert safe != original and safe == safe_test_identifier(original)
    assert "synthetic_fixture_value" not in safe
    reject_secrets(safe)
    assert (
        safe_test_identifier("test_snapshot_immutability")
        == "test_snapshot_immutability"
    )
    assert safe_test_identifier(original + "other") != safe


def test_partial_package_approval_never_dispatches_coding(rig):
    app = rig
    permission = app.store.snapshot(
        "implementation-delegation",
        1,
        None,
        dict(
            actor="HUMAN_PARTICIPANT",
            automatic_technical_review=True,
            research_versions={"Q01": "unapproved-version"},
        ),
    )
    saved = state(app, phase="IMPLEMENTING", implementation_authorization=permission)
    calls = []

    async def dispatch(*args, **kwargs):
        calls.append("coding")

    app.dispatch = dispatch
    asyncio.run(C.implementation_tick(app, 1, saved))
    assert not calls and C.get(app, 1)["phase"] == "ATTENTION_REQUIRED"
    assert not app.workflow.get_approvals(1)


def test_waiting_cycle_preserves_confirmed_plan_pause_until_probe(rig):
    app = rig
    app.store.put(
        "triage:1",
        app.store.snapshot("triage", 1, None, {"output": {"question_briefs": []}}),
    )
    app.gate.fail(classify("subscription_sharing_usage_limit_exceeded"))
    state(app)
    asyncio.run(C.tick(app, 1))
    saved = C.get(app, 1)
    assert (
        saved["phase"] == "PAUSED_USAGE_LIMIT"
        and app.gate.state["state"] == "PAUSED_USAGE_LIMIT"
    )
    assert not app.store.runs(1)
    C.save(
        app,
        1,
        saved
        | {
            "next_retry_at": (
                datetime.now(timezone.utc) - timedelta(seconds=1)
            ).isoformat()
        },
    )
    asyncio.run(C.tick(app, 1))
    assert len(app.store.runs(1)) == 1
    assert app.store.runs(1)[0]["status"] == "PENDING"
    assert not app.workflow.get_approvals(1)
