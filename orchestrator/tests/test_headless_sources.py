import asyncio
from pathlib import Path
import socket
import pytest
from marketmind_orchestrator.proposal_pipeline.sources import SourceBroker
from marketmind_orchestrator.proposal_pipeline.store import ProposalStore


def resolver(*args, **kwargs):
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("8.8.8.8", 443))]


def broker(tmp_path, fetch):
    store = ProposalStore(tmp_path / "private", tmp_path)
    store.initialize()
    return SourceBroker(store, fetch=fetch, resolver=resolver)


def spec():
    return dict(
        source_id="primary",
        source_type="json",
        url="https://official.example/data",
        pointer=["rate"],
        published_pointer=["published"],
        min_interval_seconds=1,
    )


def test_original_body_frozen_before_extraction_and_event_idempotent(tmp_path):
    calls = []

    async def fetch(url, headers):
        calls.append(headers)
        return (
            200,
            {"content-type": "application/json"},
            b'{"rate":2.5,"published":"2026-10-01T10:00:00Z","unused":"preserve original"}',
        )

    b = broker(tmp_path, fetch)
    first = asyncio.run(b.acquire(spec(), event_id="same"))
    assert first["status"] == "SUCCESS" and first["parsed_value"] == "2.5"
    frozen = b.store.get(first["raw_ref"])
    assert b"unused" in bytes.fromhex(frozen["hex"])
    assert asyncio.run(b.acquire(spec(), event_id="same")) == first and len(calls) == 1
    with pytest.raises(ValueError):
        asyncio.run(b.acquire(spec() | {"pointer": []}, event_id="same"))


def test_304_requires_intact_original_not_just_collector_fingerprint(tmp_path):
    async def fetch(url, headers):
        return 304, {}, b""

    b = broker(tmp_path, fetch)
    r = asyncio.run(b.acquire(spec(), event_id="no-cache"))
    assert r["status"] == "INCOMPLETE" and r["raw_ref"] is None
    with pytest.raises(ValueError):
        asyncio.run(
            b.acquire(
                spec(),
                event_id="bad-cache",
                previous={
                    "status": "SUCCESS",
                    "raw_ref": "0" * 64,
                    "raw_sha256": "1" * 64,
                },
            )
        )


def test_source_failure_stays_incomplete_and_retries_bounded(tmp_path):
    async def fetch(url, headers):
        return 503, {}, b""

    b = broker(tmp_path, fetch)
    previous = None
    for i in range(3):
        previous = asyncio.run(b.acquire(spec(), event_id=str(i), previous=previous))
        assert previous["status"] == "INCOMPLETE"
    with pytest.raises(ValueError, match="retries"):
        asyncio.run(b.acquire(spec(), event_id="four", previous=previous))


def test_local_sources_stay_in_granted_inputs(tmp_path):
    b = broker(tmp_path, None)
    (tmp_path / "inputs").mkdir()
    (tmp_path / "inputs/value.json").write_text('{"value":1}')
    r = asyncio.run(
        b.acquire(
            dict(source_id="local", source_type="local_json", path="inputs/value.json"),
            event_id="local",
        )
    )
    assert r["status"] == "SUCCESS"
    with pytest.raises(ValueError):
        asyncio.run(
            b.acquire(
                dict(
                    source_id="escape", source_type="local_json", path="../outside.json"
                ),
                event_id="escape",
            )
        )


def test_304_roundtrip_uses_frozen_full_body_and_new_occurrence(tmp_path):
    count = 0

    async def fetch(url, headers):
        nonlocal count
        count += 1
        if count == 1:
            return (
                200,
                {"content-type": "application/json", "etag": "v1"},
                b'{"rate":2.5,"published":"2026-10-01T10:00:00Z"}',
            )
        assert headers == {"If-None-Match": "v1"}
        return 304, {}, b""

    b = broker(tmp_path, fetch)
    first = asyncio.run(b.acquire(spec(), event_id="first"))
    second = asyncio.run(b.acquire(spec(), event_id="new-occurrence", previous=first))
    assert (
        second["status"] == "SUCCESS"
        and second["raw_sha256"] == first["raw_sha256"]
        and count == 2
    )
    assert second["checked_at"] != first["checked_at"]


def test_actual_shared_budget_reservation_before_source_attachment(tmp_path):
    pytest.importorskip("marketmind")
    from marketmind_orchestrator.proposal_pipeline.coordinator import ProposalCoordinator
    from marketmind_orchestrator.proposal_pipeline.registry import StepRegistry
    from marketmind_orchestrator.proposal_pipeline.fixtures import fixture
    from marketmind_orchestrator.proposal_pipeline.factory import default_manifest
    from marketmind_orchestrator.proposal_pipeline.acquisition import collect_source
    import json

    request = fixture(ten=False)["request"]
    source_id = request["questions"][0]["source_ids"][0]
    request["sources"][source_id].update(
        raw=None, status="MISSING", collector_spec=spec() | {"source_id": source_id}
    )
    c = ProposalCoordinator(
        tmp_path / "state",
        tmp_path,
        StepRegistry(json.loads(default_manifest().read_text()), {}),
    )
    work = c.create(request, event_id="start")["work_order_id"]
    calls = []

    async def fetch(url, headers):
        state = c.status(work)
        assert state["reserved"]["external_fetches"] == 1
        calls.append(url)
        return (
            200,
            {"content-type": "application/json"},
            b'{"rate":2.5,"published":"2026-10-01T10:00:00Z"}',
        )

    result = asyncio.run(
        collect_source(
            c, work, source_id, event_id="acquire", fetch=fetch, resolver=resolver
        )
    )
    assert result["status"] == "CORRECTION_ACCEPTED"
    assert c.status(work)["usage"]["external_fetches"] == 1
    assert (
        asyncio.run(
            collect_source(
                c, work, source_id, event_id="acquire", fetch=fetch, resolver=resolver
            )
        )
        == result
    )
    assert len(calls) == 1
