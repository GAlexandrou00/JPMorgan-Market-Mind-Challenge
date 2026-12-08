"""F09 through real accepted calculation/portfolio/export boundaries."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path
from marketmind_orchestrator.proposal_pipeline.factory import create_coordinator
from marketmind_orchestrator.proposal_pipeline.fixtures import fixture
from marketmind_orchestrator.proposal_pipeline.driver import replay, AutomaticDriver, ReplayHost


def test_late_export_preserves_prelock_seal_and_later_verification_gets_new_clock(
    tmp_path,
):
    start = datetime.now(timezone.utc)
    f = fixture(ten=False)
    request = f["request"]
    lock = start + timedelta(hours=1)
    request["official_lock"] = {
        "at": lock.isoformat(),
        "zone": "UTC",
        "status": "VERIFIED",
        "evidence_ref": "synthetic-original-lock-capture",
    }
    c = create_coordinator(tmp_path, tmp_path / "state")
    initial = replay(
        c, f, event_id="one-start-clock-test", output=tmp_path / "original.json"
    )
    assert initial["status"] == "PROPOSAL_CONDITIONAL"
    first = initial["export"]
    original_hash = first["packet"]["package_hash"]
    original_seal = first["packet"]["delivered_at"]
    assert first["chronology"]["classification"] == "PRE_LOCK_VERIFIED"
    # A later export is a new delivery occurrence, not a rewrite of the original
    # scientific computation/check/delivery clocks and not actual participant entry.
    c.clock = lambda: (start + timedelta(hours=2)).isoformat()
    later = c.export(initial["work_order_id"], tmp_path / "later-export.json")
    assert later["chronology"]["classification"] == "PRE_LOCK_VERIFIED"
    assert later["chronology"]["exported_after_lock"] is True
    assert (
        later["packet"]["package_hash"] == original_hash
        and later["packet"]["delivered_at"] == original_seal
    )
    confidence = deepcopy(request["questions"][0]["confidence"])
    confidence["quantum"] = "5"
    state = c.status(initial["work_order_id"])
    c.correct(
        initial["work_order_id"],
        {
            "scope": "Q01",
            "changes": {"confidence": confidence},
            "reason": "Synthetic later calculation/reverification of explicit confidence quantum",
            "evidence_refs": ["synthetic-postlock-verification-case"],
        },
        expected_revision=state["revision"],
        event_id="late-verification-input",
    )
    checked = AutomaticDriver(c, ReplayHost(f["host_outputs"])).run(
        initial["work_order_id"], output=tmp_path / "postlock.json"
    )
    assert checked["status"] == "PROPOSAL_CONDITIONAL"
    assert checked["export"]["chronology"]["classification"] == "POST_LOCK_ANALYSIS"
    assert checked["export"]["packet"]["delivered_at"] != original_seal
    import json

    preserved = json.loads((tmp_path / "original.json").read_text())
    assert (
        preserved["packet"]["package_hash"] == original_hash
        and preserved["packet"]["delivered_at"] == original_seal
    )
    assert preserved["packet"]["approval_ref"] is None
