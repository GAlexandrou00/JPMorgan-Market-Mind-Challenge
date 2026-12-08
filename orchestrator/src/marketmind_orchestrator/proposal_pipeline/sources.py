"""Bounded source broker wrapping canonical collectors, preserving original bytes.

Native host search remains an explicit host operation. This adapter supplies only
configured public/local collectors; no generic browser, credentials or scheduler.
"""

from __future__ import annotations
import asyncio
from dataclasses import asdict
from datetime import datetime
import hashlib
import json
from pathlib import Path

from .contracts import canonical, digest, now
from .store import scoped_path


class _Inputs:
    def __init__(self, workspace):
        self.workspace = Path(workspace).resolve()

    def resolve_path(self, value, *, write=False):
        # Existing collector reads with write=True solely to use its narrow
        # configured monitoring-input resolver. This adapter still only reads.
        path = Path(value)
        if (
            path.is_absolute()
            or ".." in path.parts
            or not path.parts
            or path.parts[0] != "inputs"
        ):
            raise ValueError("Local acquisition must be under granted inputs directory")
        resolved = scoped_path(self.workspace, self.workspace / path, must_exist=True)
        return str(path), resolved


class SourceBroker:
    def __init__(
        self,
        store,
        *,
        coordinator=None,
        work_order=None,
        fetch=None,
        resolver=None,
        final=False,
    ):
        self.store = store
        self.coordinator = coordinator
        self.work_order = work_order
        self.fetch = fetch
        self.resolver = resolver
        self.final = final
        if (coordinator is None) != (work_order is None):
            raise ValueError(
                "Shared budget coordinator and work order must be supplied together"
            )

    def _prior(self, receipt):
        if not receipt:
            return {}, None
        if receipt.get("status") != "SUCCESS" or not receipt.get("raw_ref"):
            return receipt.get("collector_state", {}), None
        value = self.store.get(receipt["raw_ref"])
        if (
            set(value) != {"encoding", "hex", "raw_sha256", "size_bytes"}
            or value["encoding"] != "hex"
        ):
            raise ValueError("Unknown frozen source schema")
        raw = bytes.fromhex(value["hex"])
        if (
            len(raw) != value["size_bytes"]
            or hashlib.sha256(raw).hexdigest() != value["raw_sha256"]
            or value["raw_sha256"] != receipt["raw_sha256"]
        ):
            raise ValueError("Intact cached original bytes required")
        if len(raw) > 256000:
            raise ValueError("Cached source exceeds admitted cap")
        return receipt.get("collector_state", {}), raw

    async def acquire(self, specification, *, event_id, previous=None):
        """One attempt, including 304, consumes the authorization's shared budget.

        A repeated command event returns the immutable receipt without fetching.
        Retry count/backoff is explicit in previous receipt and never renews budget.
        """
        from marketmind_orchestrator.monitoring.models import Source
        from marketmind_orchestrator.monitoring.collectors import (
            CollectorRegistry,
            http_fetch,
            MAX_BYTES,
        )

        source = Source.model_validate(specification)
        key = digest(
            {
                "event": event_id,
                "source": specification,
                "previous": previous.get("receipt_hash") if previous else None,
            }
        )
        cache = self.store.root / "source-command-results"
        cache.mkdir(exist_ok=True)
        pointer = scoped_path(
            self.store.workspace, cache / (digest(event_id) + ".json")
        )
        if pointer.exists():
            saved = json.loads(pointer.read_text())
            if saved["command_hash"] != key:
                raise ValueError("Conflicting source command event")
            return self.store.get(saved["receipt_ref"])
        attempts = (
            1
            if not previous or previous.get("status") == "SUCCESS"
            else previous.get("attempts", 0) + 1
        )
        if type(attempts) is not int or attempts > 3:
            raise ValueError(
                "Initial source attempt plus two bounded retries exhausted"
            )
        prior, prior_raw = self._prior(previous)
        # This is an explicit acquisition occurrence, including final refreshes.
        # Keep HTTP validators/backoff but do not let an interval-cache shortcut
        # masquerade as a newly checked publisher body.
        prior = dict(prior)
        prior.pop("checked_at", None)
        reservation = None
        if self.coordinator:
            reservation = self.coordinator.reserve_external(
                self.work_order,
                source.source_id,
                max_bytes=MAX_BYTES,
                event_id=event_id + ":reserve",
                final=self.final,
            )
        capture = {}
        checked = now()

        async def fetch(url, headers):
            response = (
                await self.fetch(url, headers)
                if self.fetch
                else await asyncio.to_thread(
                    http_fetch,
                    url,
                    headers,
                    **({"resolver": self.resolver} if self.resolver else {}),
                )
            )
            status, metadata, raw = response
            if not isinstance(raw, bytes) or len(raw) > MAX_BYTES:
                raise ValueError("Oversized/nonbyte raw source")
            if status == 200:
                # Freeze original bytes before the question-specific parser runs.
                record = {
                    "encoding": "hex",
                    "hex": raw.hex(),
                    "raw_sha256": hashlib.sha256(raw).hexdigest(),
                    "size_bytes": len(raw),
                }
                capture.update(raw=raw, raw_ref=self.store.put(record))
            elif status == 304:
                if prior_raw is None:
                    raise ValueError("304 without intact original snapshot")
                capture.update(raw=prior_raw, raw_ref=previous["raw_ref"])
            return response

        try:
            if source.source_type == "local_json":
                _, path = _Inputs(self.store.workspace).resolve_path(source.path)
                raw = path.read_bytes()
                if len(raw) > MAX_BYTES:
                    raise ValueError("Local source too large")
                capture.update(
                    raw=raw,
                    raw_ref=self.store.put(
                        {
                            "encoding": "hex",
                            "hex": raw.hex(),
                            "raw_sha256": hashlib.sha256(raw).hexdigest(),
                            "size_bytes": len(raw),
                        }
                    ),
                )
            registry = CollectorRegistry(
                _Inputs(self.store.workspace),
                fetch=fetch,
                **({"resolver": self.resolver} if self.resolver else {}),
            )
            observed = await registry.collect(source, prior, now=checked)
            public = observed.model_dump(mode="json")
            # A collector interval-cache hit is not a fresh acquisition occurrence.
            if observed.success and not capture:
                public.update(success=False, error="NO_FRESH_ACQUISITION_RECEIPT")
            raw = capture.get("raw", b"")
            receipt = {
                "schema_version": 1,
                "source_id": source.source_id,
                "source_spec_hash": digest(specification),
                "status": "SUCCESS" if public["success"] else "INCOMPLETE",
                "checked_at": checked,
                "raw_ref": capture.get("raw_ref"),
                "raw_sha256": hashlib.sha256(raw).hexdigest() if raw else None,
                "raw_bytes": len(raw),
                "access_scope": "ORIGINAL_BODY" if raw else "UNAVAILABLE",
                "collector_observation": public,
                "attempts": attempts,
                "parsed_value": public.get("value"),
                "acquisition_is_assessment": False,
                "collector_state": {
                    k: public.get(k)
                    for k in (
                        "fingerprint",
                        "value",
                        "published_at",
                        "etag",
                        "last_modified",
                    )
                },
                "budget_reservation": reservation,
            }
            receipt["collector_state"]["checked_at"] = checked
            if public.get("retry_after_seconds"):
                from datetime import timedelta
                from .contracts import instant

                receipt["collector_state"]["next_allowed_at"] = (
                    instant(checked) + timedelta(seconds=public["retry_after_seconds"])
                ).isoformat()
            receipt["receipt_hash"] = digest(receipt)
        except Exception:
            if reservation:
                self.coordinator.finish_external(
                    reservation["reservation_id"],
                    actual_bytes=len(capture.get("raw", b"")),
                    success=False,
                    event_id=event_id + ":finish",
                )
            raise
        if reservation:
            self.coordinator.finish_external(
                reservation["reservation_id"],
                actual_bytes=receipt["raw_bytes"],
                success=receipt["status"] == "SUCCESS",
                event_id=event_id + ":finish",
            )
        ref = self.store.put(receipt)
        # Write-new command pointer. It is recoverable metadata, not accepted evidence.
        raw = canonical({"command_hash": key, "receipt_ref": ref})
        import os, tempfile

        fd, name = tempfile.mkstemp(dir=cache, prefix=".staged-")
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(raw)
                f.flush()
                os.fsync(f.fileno())
            try:
                os.link(name, pointer)
            except FileExistsError:
                if pointer.read_bytes() != raw:
                    raise ValueError("Concurrent source command conflict")
        finally:
            os.unlink(name)
        return receipt
