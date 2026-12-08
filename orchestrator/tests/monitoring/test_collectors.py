import asyncio
import json
from datetime import timedelta
import pytest
from marketmind_orchestrator.monitoring.collectors import (
    CollectorRegistry,
    safe_destination,
    extract,
    MAX_BYTES,
    http_fetch,
)
from marketmind_orchestrator.monitoring.models import Source, clock
from .conftest import run


def public_dns(host, port, **kwargs):
    return [(2, 1, 6, "", ("93.184.216.34", port))]


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1/a",
        "https://localhost/a",
        "https://10.0.0.1/a",
        "http://169.254.169.254/a",
        "file:///etc/passwd",
        "ftp://example.invalid",
        "https://user:pass@example.invalid",
        "https://example.invalid:8080/a",
        "https://[::1]/a",
    ],
)
def test_ssrf_destinations_rejected(url):
    def resolver(host, port, **kwargs):
        return [
            (
                2,
                1,
                6,
                "",
                (host if host[0].isdigit() or ":" in host else "127.0.0.1", port),
            )
        ]

    with pytest.raises(ValueError):
        safe_destination(url, resolver=resolver)


def test_mixed_dns_and_dns_pinning():
    with pytest.raises(ValueError):
        safe_destination(
            "https://example.invalid",
            resolver=lambda *a, **k: [
                (2, 1, 6, "", ("93.184.216.34", 443)),
                (2, 1, 6, "", ("10.0.0.1", 443)),
            ],
        )
    parsed, address = safe_destination(
        "https://example.invalid/path", resolver=public_dns
    )
    assert address == "93.184.216.34" and parsed.hostname == "example.invalid"


@pytest.mark.parametrize(
    "body,status,content_type,expected",
    [
        (b'{"value":2}', 200, "application/json", True),
        (b"bad", 200, "application/json", False),
        (b"{}", 200, "application/json", False),
        (b'{"value":2}', 200, "text/html", False),
        (b"x" * (MAX_BYTES + 1), 200, "application/json", False),
        (b"", 429, "application/json", False),
        (b"", 500, "text/plain", False),
    ],
)
def test_http_observations(monitor, body, status, content_type, expected):
    async def fetch(url, headers):
        return status, {"content-type": content_type, "retry-after": "120"}, body

    collector = CollectorRegistry(monitor.repo, fetch=fetch, resolver=public_dns)
    source = Source(
        source_id="json",
        source_type="json",
        url="https://example.invalid/data",
        pointer=["value"],
    )
    result = run(collector.collect(source))
    assert result.success == expected
    if not expected:
        assert result.error
    if status == 429:
        assert result.retry_after_seconds == 120


def test_etag_304_unchanged_and_freshness(monitor):
    calls = []

    async def fetch(url, headers):
        calls.append(headers)
        return (
            (200, {"content-type": "application/json", "etag": "v1"}, b'{"value":2}')
            if len(calls) == 1
            else (304, {}, b"")
        )

    collector = CollectorRegistry(monitor.repo, fetch=fetch, resolver=public_dns)
    source = Source(
        source_id="json",
        source_type="json",
        url="https://example.invalid",
        pointer=["value"],
        min_interval_seconds=1,
    )
    first = run(collector.collect(source))
    previous = dict(
        value=first.value,
        fingerprint=first.fingerprint,
        etag=first.etag,
        checked_at=(clock() - timedelta(seconds=5)).isoformat(),
    )
    second = run(collector.collect(source, previous))
    assert (
        second.success and second.unchanged and second.fingerprint == first.fingerprint
    )
    assert calls[-1] == {"If-None-Match": "v1"}
    source.freshness_seconds = 60
    assert not run(collector.collect(source, previous)).success


@pytest.mark.parametrize(
    "kind,raw,column",
    [
        ("text", b"Known value", None),
        ("csv", b"value\n2\n", "value"),
        (
            "rss",
            b"<rss><channel><item><title>Release</title><link>https://example.invalid</link></item></channel></rss>",
            None,
        ),
        (
            "atom",
            b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Release</title><id>release</id></entry></feed>',
            None,
        ),
    ],
)
def test_small_supported_formats(kind, raw, column):
    source = Source(
        source_id="format",
        source_type=kind,
        url="https://example.invalid",
        csv_column=column,
    )
    value, published = extract(
        source,
        raw,
        "text/plain"
        if kind == "text"
        else "text/csv"
        if kind == "csv"
        else "application/xml",
    )
    assert value and published is None


def test_xml_entities_and_csv_schema_fail():
    with pytest.raises(ValueError):
        extract(
            Source(source_id="rss", source_type="rss", url="https://example.invalid"),
            b"<!DOCTYPE x><rss/>",
            "application/xml",
        )
    with pytest.raises(ValueError):
        extract(
            Source(
                source_id="csv",
                source_type="csv",
                url="https://example.invalid",
                csv_column="value",
            ),
            b"wrong\n2\n",
            "text/csv",
        )


def test_source_backoff_and_timeout(monitor):
    count = []

    async def fetch(*args):
        count.append(1)
        raise TimeoutError("Private diagnostic must not persist")

    source = Source(source_id="json", source_type="json", url="https://example.invalid")
    c = CollectorRegistry(monitor.repo, fetch=fetch, resolver=public_dns)
    result = run(c.collect(source))
    assert not result.success and "Private" not in result.error
    paused = run(
        c.collect(
            source, dict(next_allowed_at=(clock() + timedelta(minutes=2)).isoformat())
        )
    )
    assert not paused.success and paused.error == "SOURCE_BACKOFF" and len(count) == 1


def test_redirect_private_destination_refused(monkeypatch):
    class Response:
        status = 302

        def getheaders(self):
            return [("Location", "http://127.0.0.1/private")]

    class Connection:
        def __init__(self, *a, **k):
            pass

        def request(self, *a, **k):
            pass

        def getresponse(self):
            return Response()

        def close(self):
            pass

    monkeypatch.setattr(
        "marketmind_orchestrator.monitoring.collectors.PinnedHTTPS", Connection
    )

    def resolver(host, port, **kwargs):
        return (
            public_dns(host, port)
            if host == "example.invalid"
            else [(2, 1, 6, "", ("127.0.0.1", port))]
        )

    with pytest.raises(ValueError):
        http_fetch("https://example.invalid", {}, resolver=resolver)
