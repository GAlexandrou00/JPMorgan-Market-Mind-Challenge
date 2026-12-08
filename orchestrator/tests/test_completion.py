"""Completion observations preserve workflow authority and numeric records."""

import asyncio
import json
import pytest
from marketmind_orchestrator.runtime import completion, cycle
from marketmind_orchestrator.runtime.store import LocalStore, now
from test_supervisor import rig, protected
from test_supervisor_ui import client_for


def evidence():
    return dict(
        schema_version=1,
        round_number=1,
        status="CLOSED_MANUAL_SUBMISSION_OBSERVED",
        submission_actor="HUMAN_PARTICIPANT",
        verification_actor="DESKTOP_UI_AUDITOR",
        observed_at=now(),
        exact_submitted_at=None,
        exact_official_lock_at=None,
        entries=[
            dict(question_id=f"Q{i:02d}", answer="1", stake="1000", confidence=50)
            for i in range(1, 11)
        ],
    )


def test_completion_persists_idempotently_without_approval_or_official_write(rig):
    app = rig
    before = protected(app)
    workflow = app.workflow.get_snapshot(1)
    value = evidence()
    token = completion.record(app.store, 1, value)
    assert completion.record(LocalStore(app.store.root), 1, value) == token
    client, headers, _ = client_for(app)
    observed = client.get("/api/round/1").json()["completion"]
    assert observed["version"] == token and observed["exact_official_lock_at"] is None
    assert (
        client.post(
            "/api/round/1/orchestrator/start",
            headers=headers,
            json={"event_id": "closed"},
        ).status_code
        == 409
    )
    assert (
        protected(app) == before
        and app.workflow.get_snapshot(1) == workflow
        and not app.workflow.get_approvals(1)
    )
    assert not app.store.runs(1)
    assert client.get("/api/round/1/allocation/history").status_code == 200


@pytest.mark.parametrize(
    "change",
    [
        lambda e: e.update(submission_actor="ASTRA_SUPERVISOR"),
        lambda e: e.update(exact_submitted_at=now()),
        lambda e: e["entries"].pop(),
        lambda e: e["entries"][0].update(stake="0"),
        lambda e: e["entries"][0].update(answer="NaN"),
    ],
)
def test_invalid_completion_fails_closed(rig, change):
    value = evidence()
    change(value)
    with pytest.raises(ValueError):
        completion.record(rig.store, 1, value)
    assert completion.get(rig, 1) is None


def test_corrupt_completion_is_rejected(rig):
    token = completion.record(rig.store, 1, evidence())
    path = rig.store.root / "snapshots" / (token.replace(":", "-") + ".json")
    saved = json.loads(path.read_text())
    saved["evidence"]["entries"][0]["answer"] = "100"
    path.write_text(json.dumps(saved))
    with pytest.raises(ValueError, match="integrity"):
        completion.get(rig, 1)
