"""Immutable complete laws with bounded, lossless transport (v3 F10).

Hashes identify bytes, never source truth. No codec executes code or resolves paths.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import tempfile
import zlib

CODEC = "canonical-json-zlib-v1"
MAX_LAW_BYTES = 64 * 1024 * 1024
MAX_VIEW_BYTES = 128 * 1024


def canonical_bytes(value):
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


def content_hash(value):
    return hashlib.sha256(canonical_bytes(value)).hexdigest()


def _strict_json(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("Duplicate JSON key")
            result[key] = value
        return result

    return json.loads(
        raw,
        object_pairs_hook=pairs,
        parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)),
    )


def validate_complete_law(law):
    from .round_package import validate_law

    if not isinstance(law, dict):
        raise ValueError("Law must be an object")
    if law.get("type") in {"discrete", "continuous_mixture"}:
        validate_law(law)
        if law["type"] == "discrete":
            from ..models import decimal

            values = [decimal(n["value"]) for n in law["nodes"]]
            if len(set(values)) != len(values):
                raise ValueError("Duplicate ambiguous physical atoms")
    elif law.get("kind") in {
        "finite_v1",
        "student_mixture_v1",
        "count_kernel_v1",
        "reported_v1",
        "complete_mixture_v1",
    }:
        from .model_families import law_from_recipe

        law_from_recipe(law)
    elif law.get("type") == "registered_recipe":
        # Registry is code owned; arbitrary imports/expressions are never laws.
        if (
            set(law) != {"type", "engine", "version", "inputs"}
            or law["engine"] not in {"E", "E2", "L", "D", "P"}
            or law["version"] != 1
        ):
            raise ValueError("Unregistered law recipe")
        if not isinstance(law["inputs"], dict):
            raise ValueError("Missing scientific recipe inputs")
    else:
        raise ValueError("Unsupported complete law representation")
    return law


class LawStore:
    def __init__(self, root, *, max_decompressed_bytes=MAX_LAW_BYTES):
        self.root = Path(root)
        if not self.root.is_absolute() or any(
            p.is_symlink() for p in (self.root, *self.root.parents)
        ):
            raise ValueError("Explicit nonsymlink law root required")
        self.limit = max_decompressed_bytes
        if type(self.limit) is not int or not 0 < self.limit <= MAX_LAW_BYTES:
            raise ValueError("Invalid decompression bound")

    def put(self, law):
        validate_complete_law(law)
        raw = canonical_bytes(law)
        if len(raw) > self.limit:
            raise ValueError("Complete law exceeds admitted storage limit")
        digest = hashlib.sha256(raw).hexdigest()
        stored = zlib.compress(raw, level=9)
        self.root.mkdir(parents=True, exist_ok=True)
        path = self.root / (digest + ".zlib")
        if path.is_symlink():
            raise ValueError("Symlink law object")
        if path.exists():
            if path.read_bytes() != stored:
                raise ValueError("Immutable law collision")
        else:
            fd, temporary = tempfile.mkstemp(dir=self.root, prefix=".law-")
            try:
                with os.fdopen(fd, "wb") as stream:
                    stream.write(stored)
                    stream.flush()
                    os.fsync(stream.fileno())
                # link is write-new and cannot overwrite a racing immutable object.
                try:
                    os.link(temporary, path)
                except FileExistsError:
                    if path.is_symlink() or path.read_bytes() != stored:
                        raise ValueError("Immutable law collision")
                directory = os.open(self.root, os.O_RDONLY)
                try:
                    os.fsync(directory)
                finally:
                    os.close(directory)
            finally:
                os.unlink(temporary)
        return dict(
            codec=CODEC,
            canonical_sha256=digest,
            stored_sha256=hashlib.sha256(stored).hexdigest(),
            raw_bytes=len(raw),
            stored_bytes=len(stored),
            format="application/json",
        )

    def get(self, ref):
        required = {
            "codec",
            "canonical_sha256",
            "stored_sha256",
            "raw_bytes",
            "stored_bytes",
            "format",
        }
        if (
            set(ref) != required
            or ref["codec"] != CODEC
            or ref["format"] != "application/json"
        ):
            raise ValueError("Unknown law codec/reference fields")
        digest = ref["canonical_sha256"]
        if (
            not isinstance(digest, str)
            or len(digest) != 64
            or any(c not in "0123456789abcdef" for c in digest)
        ):
            raise ValueError("Invalid content hash")
        if type(ref["raw_bytes"]) is not int or not 0 < ref["raw_bytes"] <= self.limit:
            raise ValueError("Decompression size exceeds bound")
        path = self.root / (digest + ".zlib")
        if path.is_symlink() or path.stat().st_size > self.limit:
            raise ValueError("Invalid stored law")
        stored = path.read_bytes()
        if (
            len(stored) != ref["stored_bytes"]
            or hashlib.sha256(stored).hexdigest() != ref["stored_sha256"]
        ):
            raise ValueError("Stored-byte hash mismatch")
        decoder = zlib.decompressobj()
        raw = decoder.decompress(stored, self.limit + 1)
        if (
            len(raw) > self.limit
            or decoder.unconsumed_tail
            or not decoder.eof
            or decoder.unused_data
        ):
            raise ValueError("Unbounded, truncated or trailing compressed law")
        if len(raw) != ref["raw_bytes"] or hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError("Canonical law hash/size mismatch")
        return validate_complete_law(_strict_json(raw))

    def view(self, ref):
        law = self.get(ref)
        result = {
            "law_ref": ref,
            "complete_representation": False,
            "type": law.get("type", law.get("kind")),
            "critical_evidence_refs": [],
            "limitations": [
                "Summary only; computation resolves complete canonical law."
            ],
        }
        if law.get("type") == "discrete":
            from ..models import decimal

            nodes = law["nodes"]
            result.update(
                atom_count=len(nodes),
                support_min=str(min(decimal(n["value"]) for n in nodes)),
                support_max=str(max(decimal(n["value"]) for n in nodes)),
                total_mass=str(
                    sum((decimal(n["weight"]) for n in nodes), start=decimal("0"))
                ),
            )
        if len(canonical_bytes(result)) > MAX_VIEW_BYTES:
            raise ValueError("Bounded view exceeded")
        return result
