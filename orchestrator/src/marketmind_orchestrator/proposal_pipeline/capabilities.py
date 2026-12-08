"""Explicit host discovery contracts. Host assertions are never provider attestation."""

from __future__ import annotations
from datetime import timedelta
import hashlib
import os
from pathlib import Path
import secrets
import tempfile
from .contracts import canonical, digest, exact_keys, instant, now


def capability_challenge(*, clock=now):
    issued = clock()
    return {
        "schema_version": 1,
        "challenge_nonce": secrets.token_hex(24),
        "issued_at": issued,
        "expires_at": (instant(issued) + timedelta(minutes=15)).isoformat(),
        "provider_attestation": False,
        "inference_started": False,
    }


def validate_capability_manifest(
    manifest,
    *,
    expected_nonce=None,
    at=None,
    required_operations=(),
    require_isolation=False,
):
    fields = {
        "schema_version",
        "host_id",
        "host_kind",
        "host_session_ref",
        "issued_at",
        "expires_at",
        "nonce",
        "tools",
        "filesystem",
        "research",
        "compute",
        "delegation",
        "context_isolation",
        "usage",
        "origin",
        "manifest_hash",
    }
    exact_keys(manifest, fields, fields)
    if (
        type(manifest["schema_version"]) is not int
        or manifest["schema_version"] != 1
        or manifest["host_kind"] not in {"CODEX", "WORK", "OTHER"}
    ):
        raise ValueError("Unknown host manifest/version")
    if not all(
        isinstance(manifest[k], str) and manifest[k]
        for k in ("host_id", "host_session_ref", "nonce")
    ):
        raise ValueError("Opaque host/session/challenge identities required")
    if expected_nonce is not None and manifest["nonce"] != expected_nonce:
        raise ValueError("Capability challenge mismatch")
    issued, expires, current = (
        instant(manifest["issued_at"]),
        instant(manifest["expires_at"]),
        instant(at or now()),
    )
    if not issued <= current < expires or expires - issued > timedelta(hours=1):
        raise ValueError("Capability manifest expired/future/unbounded")
    if (
        digest({k: v for k, v in manifest.items() if k != "manifest_hash"})
        != manifest["manifest_hash"]
    ):
        raise ValueError("Capability manifest content hash mismatch")
    if not isinstance(manifest["tools"], list):
        raise ValueError("Exact host operation inventory required")
    operations = {}
    unavailable = []
    for tool in manifest["tools"]:
        exact_keys(
            tool,
            {
                "operation_id",
                "semantic_version",
                "schema_hash",
                "allowed_scope",
                "discovery_evidence_refs",
                "status",
            },
            {
                "operation_id",
                "semantic_version",
                "schema_hash",
                "allowed_scope",
                "discovery_evidence_refs",
                "status",
            },
        )
        identity = tool["operation_id"]
        if not isinstance(identity, str) or not identity or identity in operations:
            raise ValueError("Duplicate/unknown operation identity")
        if tool["status"] not in {"AVAILABLE", "UNAVAILABLE", "UNKNOWN"}:
            raise ValueError("Unknown operation capability status")
        if tool["status"] == "AVAILABLE" and not (
            tool["discovery_evidence_refs"]
            and tool["allowed_scope"]
            and tool["schema_hash"]
            and tool["semantic_version"]
        ):
            raise ValueError(
                "Available operation lacks discovery/schema/scope evidence"
            )
        operations[identity] = tool
        if tool["status"] != "AVAILABLE":
            unavailable.append(identity)
    fs = manifest["filesystem"]
    exact_keys(
        fs,
        {
            "read_roots",
            "write_roots",
            "symlink_policy",
            "probe_evidence_refs",
            "status",
        },
        {
            "read_roots",
            "write_roots",
            "symlink_policy",
            "probe_evidence_refs",
            "status",
        },
    )
    if (
        fs["status"] not in {"AVAILABLE", "UNAVAILABLE", "UNKNOWN"}
        or fs["symlink_policy"] != "REJECT_UNTRUSTED_TRAVERSAL"
    ):
        raise ValueError("Unenforced filesystem policy")
    for root in [*fs["read_roots"], *fs["write_roots"]]:
        if (
            not isinstance(root, str)
            or not Path(root).is_absolute()
            or ".." in Path(root).parts
        ):
            raise ValueError("Exact granted absolute root required")
    if fs["status"] == "AVAILABLE" and not fs["probe_evidence_refs"]:
        raise ValueError("Filesystem access lacks actual probe")
    for key in ("research", "compute", "delegation", "usage", "origin"):
        if not isinstance(manifest[key], dict):
            raise ValueError("Typed host capability subrecord required")
    isolation = manifest["context_isolation"]
    exact_keys(
        isolation,
        {
            "status",
            "view_delivery_mechanism",
            "fresh_context_evidence_refs",
            "tool_scope_evidence_refs",
        },
        {
            "status",
            "view_delivery_mechanism",
            "fresh_context_evidence_refs",
            "tool_scope_evidence_refs",
        },
    )
    if isolation["status"] not in {
        "PAYOUT_BLIND_ENFORCED",
        "NOT_ENFORCEABLE",
        "UNKNOWN",
    }:
        raise ValueError("Unknown isolation capability")
    enforced = isolation["status"] == "PAYOUT_BLIND_ENFORCED"
    if enforced and not (
        isolation["view_delivery_mechanism"] == "SCOPED_TOOL_GATEWAY"
        and isolation["fresh_context_evidence_refs"]
        and isolation["tool_scope_evidence_refs"]
    ):
        raise ValueError(
            "Fresh-context/tool isolation cannot be asserted without evidence"
        )
    usage = manifest["usage"]
    exact_keys(
        usage,
        {
            "requests_observable",
            "tokens_observable",
            "hard_token_enforcement",
            "provider_usage_ref",
            "input_tokens",
            "output_tokens",
            "unknown_fields",
        },
        {
            "requests_observable",
            "tokens_observable",
            "hard_token_enforcement",
            "input_tokens",
            "output_tokens",
            "unknown_fields",
        },
    )
    if any(
        type(usage[k]) is not bool
        for k in ("requests_observable", "tokens_observable", "hard_token_enforcement")
    ):
        raise ValueError("Boolean usage capabilities required")
    if not usage["tokens_observable"] and any(
        usage[k] is not None for k in ("input_tokens", "output_tokens")
    ):
        raise ValueError("Unobserved tokens must stay UNKNOWN")
    # This release has no registered provider hard-token quota enforcement adapter.
    if usage["hard_token_enforcement"]:
        raise ValueError("HARD_TOKEN_ENFORCEMENT_ADAPTER_UNAVAILABLE")
    missing = sorted(
        set(required_operations)
        - {k for k, v in operations.items() if v["status"] == "AVAILABLE"}
    )
    return {
        "manifest_hash": manifest["manifest_hash"],
        "available_operations": sorted(
            k for k, v in operations.items() if v["status"] == "AVAILABLE"
        ),
        "missing_operations": missing,
        "admitted": not missing and (not require_isolation or enforced),
        "isolation_verified": enforced,
        "filesystem_status": fs["status"],
        "tokens_observable": usage["tokens_observable"],
        "authority_ceiling": "PROPOSAL_ONLY",
        "provider_attestation": False,
    }


def probe_granted_scratch(root, *, authority_ref):
    """Probe only the explicitly granted scratch root, without ambient discovery."""
    path = Path(root)
    if (
        not authority_ref
        or not path.is_absolute()
        or ".." in path.parts
        or any(p.is_symlink() for p in (path, *path.parents))
    ):
        raise ValueError("Explicit nonsymlink scratch authority required")
    if not path.is_dir():
        raise ValueError("Granted scratch root must already exist")
    payload = secrets.token_bytes(32)
    fd, name = tempfile.mkstemp(dir=path, prefix="marketmind-capability-")
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        observed = Path(name).read_bytes()
        if observed != payload:
            raise ValueError("Scratch probe roundtrip mismatch")
    finally:
        Path(name).unlink(missing_ok=True)
    return {
        "probe_id": "scratch_read_write_v1",
        "root": str(path),
        "authority_ref": authority_ref,
        "checked_at": now(),
        "bytes": len(payload),
        "roundtrip_sha256": hashlib.sha256(payload).hexdigest(),
        "success": True,
        "scope_claim": "THIS_GRANTED_ROOT_ONLY",
        "credentials_read": False,
        "inference_started": False,
    }
