"""Complete immutable payloads behind bounded proposal receipts and host views.

Only trusted code resolves these exact hash references. No reference contains a
filesystem path, executable name, or permission. Raw and scientific provenance
remain distinct from a bounded preview.
"""

from __future__ import annotations
from copy import deepcopy
from pathlib import Path
from .contracts import canonical, digest, exact_keys

TAG = "MARKETMIND_IMMUTABLE_PAYLOAD"
FIELDS = {
    "artifact_type",
    "schema_version",
    "kind",
    "content_sha256",
    "canonical_bytes",
    "payload_ref",
    "summary",
    "complete_representation",
}
LAW_TYPES = {"discrete", "continuous_mixture", "registered_recipe"}
LAW_KINDS = {
    "finite_v1",
    "student_mixture_v1",
    "count_kernel_v1",
    "reported_v1",
    "complete_mixture_v1",
}
MAX_CANONICAL_BYTES = 64 * 1024 * 1024


def is_reference(value):
    return isinstance(value, dict) and value.get("artifact_type") == TAG


def is_complete_law(value):
    if not isinstance(value, dict) or value.get("complete_representation") is False:
        return False
    kind = value.get("type")
    if kind == "discrete":
        return isinstance(value.get("nodes"), list)
    if kind == "continuous_mixture":
        return isinstance(value.get("components"), list)
    if kind == "registered_recipe":
        return {"engine", "version", "inputs"} <= set(value)
    return value.get("kind") in LAW_KINDS


class ArtifactTransport:
    def __init__(self, store, *, large_json_bytes=16 * 1024):
        self.store = store
        self.threshold = large_json_bytes
        if (
            type(large_json_bytes) is not int
            or not 512 <= large_json_bytes <= 32 * 1024
        ):
            raise ValueError("Invalid compact-view threshold")

    def _reference(self, kind, value):
        raw = canonical(value)
        if len(raw) > MAX_CANONICAL_BYTES:
            raise ValueError("Immutable payload exceeds admitted size")
        if kind == "LAW":
            from marketmind.forecasting.law_store import LawStore

            laws = LawStore((self.store.root / "laws").absolute())
            ref = laws.put(value)
            summary = laws.view(ref)
            content = ref["canonical_sha256"]
            size = ref["raw_bytes"]
        else:
            ref = self.store.put(value, limit=MAX_CANONICAL_BYTES)
            content = ref
            size = len(raw)
            summary = {
                "value_type": type(value).__name__,
                "item_count": len(value)
                if isinstance(value, (dict, list, str))
                else None,
                "complete_representation": False,
                "limitations": [
                    "Hash reference; trusted computation resolves complete immutable payload."
                ],
            }
        return {
            "artifact_type": TAG,
            "schema_version": 1,
            "kind": kind,
            "content_sha256": content,
            "canonical_bytes": size,
            "payload_ref": ref,
            "summary": summary,
            "complete_representation": False,
        }

    def compact(self, value, *, _root=True, _key=None):
        if is_reference(value):
            self.validate_reference(value)
            return deepcopy(value)
        if isinstance(value, dict):
            if is_complete_law(value):
                return self._reference("LAW", value)
            if _key == "raw":
                return self._reference("RAW", value)
            # Law codec refs, calculation/vector hashes and readiness scalars stay
            # visible. Only bulky values move, preserving the parent schema.
            output = {k: self.compact(v, _root=False, _key=k) for k, v in value.items()}
            if not _root and len(canonical(output)) > self.threshold:
                return self._reference("JSON", output)
            return output
        if isinstance(value, list):
            if len(canonical(value)) > self.threshold:
                return self._reference("JSON", self.compact_items(value))
            return [self.compact(v, _root=False) for v in value]
        if isinstance(value, str) and (
            _key == "raw" or len(value.encode()) > self.threshold
        ):
            return self._reference("RAW" if _key == "raw" else "JSON", value)
        return value

    def compact_items(self, value):
        return [self.compact(v, _root=False) for v in value]

    @staticmethod
    def validate_reference(ref):
        exact_keys(ref, FIELDS, FIELDS)
        if (
            ref["schema_version"] != 1
            or ref["kind"] not in {"LAW", "RAW", "JSON"}
            or ref["complete_representation"] is not False
        ):
            raise ValueError("Unknown immutable payload reference schema")
        h = ref["content_sha256"]
        if (
            not isinstance(h, str)
            or len(h) != 64
            or any(c not in "0123456789abcdef" for c in h)
        ):
            raise ValueError("Invalid immutable content hash")
        if (
            type(ref["canonical_bytes"]) is not int
            or not 0 < ref["canonical_bytes"] <= MAX_CANONICAL_BYTES
        ):
            raise ValueError("Payload size outside admitted bound")
        if ref["kind"] != "LAW" and ref["payload_ref"] != h:
            raise ValueError("Immutable payload/content identity mismatch")

    def resolve(
        self, value, *, max_total_bytes=MAX_CANONICAL_BYTES, _budget=None, _depth=0
    ):
        if _depth > 64:
            raise ValueError("Immutable reference depth exceeded")
        budget = [max_total_bytes] if _budget is None else _budget
        if is_reference(value):
            self.validate_reference(value)
            size = value["canonical_bytes"]
            budget[0] -= size
            if budget[0] < 0:
                raise ValueError("Resolved payload byte budget exceeded")
            if value["kind"] == "LAW":
                from marketmind.forecasting.law_store import LawStore

                decoded = LawStore((self.store.root / "laws").absolute()).get(
                    value["payload_ref"]
                )
            else:
                decoded = self.store.get(
                    value["payload_ref"], limit=MAX_CANONICAL_BYTES
                )
            raw = canonical(decoded)
            if len(raw) != size or digest(decoded) != value["content_sha256"]:
                raise ValueError("Resolved immutable content hash/size mismatch")
            return self.resolve(decoded, _budget=budget, _depth=_depth + 1)
        if isinstance(value, dict):
            return {
                k: self.resolve(v, _budget=budget, _depth=_depth + 1)
                for k, v in value.items()
            }
        if isinstance(value, list):
            return [self.resolve(v, _budget=budget, _depth=_depth + 1) for v in value]
        return deepcopy(value)

    def view(self, reference, *, offset=0, limit=20, max_bytes=8192):
        """An explicit bounded view; never a replacement for complete computation."""
        self.validate_reference(reference)
        if (
            type(offset) is not int
            or offset < 0
            or type(limit) is not int
            or not 1 <= limit <= 100
        ):
            raise ValueError("Invalid bounded view window")
        value = self.resolve(reference)
        if isinstance(value, list):
            part = value[offset : offset + limit]
        elif isinstance(value, dict):
            part = {k: value[k] for k in sorted(value)[offset : offset + limit]}
        elif isinstance(value, str):
            part = value[offset : offset + limit]
        else:
            part = value
        out = {
            "reference": reference,
            "offset": offset,
            "limit": limit,
            "value": part,
            "complete_representation": False,
        }
        if len(canonical(out)) > max_bytes:
            raise ValueError(
                "Requested reference view exceeds delivery byte budget; narrow window"
            )
        return out
