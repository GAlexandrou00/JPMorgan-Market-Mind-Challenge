from marketmind_orchestrator.proposal_pipeline.cli import bounded_delivery
from marketmind_orchestrator.proposal_pipeline.contracts import canonical, digest
from marketmind_orchestrator.proposal_pipeline.store import ProposalStore


def test_export_prints_readable_calculated_view_and_exact_file_manifest(tmp_path):
    envelope = {
        "packet": {"candidate_rows": ["large frozen candidate calculation"] * 10000},
        "status": "PROPOSAL_CONDITIONAL",
        "accepted_package_ref": "a" * 64,
        "readable_markdown": "| Q01 | 4 | 75 | 2500 |",
        "chronology": {"classification": "LOCK_OR_CLOCK_UNKNOWN"},
    }
    result = bounded_delivery(
        {"status": "PROPOSAL_CONDITIONAL", "export": envelope},
        action="replay",
        output=tmp_path / "proposal.json",
    )
    assert len(canonical(result)) < 128 * 1024
    assert result["readable_markdown"] == envelope["readable_markdown"]
    assert result["export_manifest"]["canonical_sha256"] == digest(envelope)
    assert "candidate_rows" not in str(result)


def test_large_status_is_stored_whole_and_delivered_as_hash_reference(tmp_path):
    store = ProposalStore(tmp_path / "state", tmp_path)
    store.initialize()
    status = {
        "status": "ACTIVE",
        "work_order_id": "w",
        "tasks": [
            {"task_id": str(i), "parents": ["x" * 100] * 100} for i in range(100)
        ],
        "question_ids": ["Q01"],
    }
    result = bounded_delivery(status, action="status", store=store)
    assert len(canonical(result)) < 8192 and not result["complete_representation"]
    assert store.get(result["artifact_ref"]) == status
