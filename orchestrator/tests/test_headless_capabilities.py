from copy import deepcopy
import pytest
from marketmind_orchestrator.proposal_pipeline.capabilities import (
    capability_challenge,
    validate_capability_manifest,
    probe_granted_scratch,
)
from marketmind_orchestrator.proposal_pipeline.contracts import digest


def manifest(tmp_path):
    cap = {
        "schema_version": 1,
        "host_id": "opaque",
        "host_kind": "CODEX",
        "host_session_ref": "session",
        "issued_at": "2026-11-01T10:00:00Z",
        "expires_at": "2026-11-01T10:15:00Z",
        "nonce": "challenge",
        "tools": [
            dict(
                operation_id="read_view",
                semantic_version="1",
                schema_hash="schema",
                allowed_scope="current-view",
                discovery_evidence_refs=["actual-inventory"],
                status="AVAILABLE",
            )
        ],
        "filesystem": {
            "read_roots": [str(tmp_path)],
            "write_roots": [str(tmp_path)],
            "symlink_policy": "REJECT_UNTRUSTED_TRAVERSAL",
            "probe_evidence_refs": ["scratch-probe"],
            "status": "AVAILABLE",
        },
        "research": {"status": "UNKNOWN"},
        "compute": {"status": "AVAILABLE"},
        "delegation": {"status": "UNKNOWN"},
        "context_isolation": {
            "status": "NOT_ENFORCEABLE",
            "view_delivery_mechanism": None,
            "fresh_context_evidence_refs": [],
            "tool_scope_evidence_refs": [],
        },
        "usage": {
            "requests_observable": True,
            "tokens_observable": False,
            "hard_token_enforcement": False,
            "input_tokens": None,
            "output_tokens": None,
            "unknown_fields": ["tokens"],
        },
        "origin": {"host_assertion": True, "provider_attestation": False},
    }
    cap["manifest_hash"] = digest(cap)
    return cap


def test_discovery_hash_expiry_and_real_scope_no_invented_isolation(tmp_path):
    cap = manifest(tmp_path)
    result = validate_capability_manifest(
        cap,
        expected_nonce="challenge",
        at="2026-11-01T10:05:00Z",
        required_operations=["read_view"],
    )
    assert result["admitted"] and not result["isolation_verified"]
    assert not validate_capability_manifest(
        cap, at="2026-11-01T10:05:00Z", require_isolation=True
    )["admitted"]
    with pytest.raises(ValueError):
        validate_capability_manifest(
            cap, expected_nonce="wrong", at="2026-11-01T10:05:00Z"
        )
    with pytest.raises(ValueError, match="expired"):
        validate_capability_manifest(cap, at="2026-11-01T10:15:00Z")
    cap["tools"][0]["operation_id"] = "shell"
    with pytest.raises(ValueError, match="hash"):
        validate_capability_manifest(cap, at="2026-11-01T10:05:00Z")


def test_unobserved_tokens_and_bare_isolation_assertions_rejected(tmp_path):
    cap = manifest(tmp_path)
    cap["usage"]["input_tokens"] = 123
    cap["manifest_hash"] = digest(
        {k: v for k, v in cap.items() if k != "manifest_hash"}
    )
    with pytest.raises(ValueError, match="UNKNOWN"):
        validate_capability_manifest(cap, at="2026-11-01T10:05:00Z")
    cap = manifest(tmp_path)
    cap["context_isolation"]["status"] = "PAYOUT_BLIND_ENFORCED"
    cap["manifest_hash"] = digest(
        {k: v for k, v in cap.items() if k != "manifest_hash"}
    )
    with pytest.raises(ValueError, match="evidence"):
        validate_capability_manifest(cap, at="2026-11-01T10:05:00Z")


def test_actual_scratch_probe_stays_in_granted_root(tmp_path):
    before = set(tmp_path.iterdir())
    r = probe_granted_scratch(tmp_path, authority_ref="participant-granted-root")
    assert (
        r["success"]
        and r["credentials_read"] is False
        and set(tmp_path.iterdir()) == before
    )
    with pytest.raises(ValueError):
        probe_granted_scratch(tmp_path / ".." / "escape", authority_ref="granted")
