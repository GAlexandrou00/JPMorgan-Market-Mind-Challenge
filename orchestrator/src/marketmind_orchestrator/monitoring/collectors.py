"""Small deterministic collectors with bounded, DNS-pinned HTTP and no scraper."""

import asyncio
import csv
from decimal import Decimal
import hashlib
import http.client
import io
import ipaddress
import json
import socket
import ssl
from urllib.parse import urlsplit, urljoin
from xml.etree import ElementTree
from datetime import timedelta
from email.utils import parsedate_to_datetime
from .models import SourceObservation, utc, clock
from marketmind_orchestrator.runtime.store import canonical
from marketmind_orchestrator.model_implementation.artifacts import reject_secrets

MAX_BYTES = 256_000


def safe_destination(url, *, resolver=socket.getaddrinfo):
    parsed = urlsplit(url)
    if (
        parsed.scheme not in {"http", "https"}
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.fragment
    ):
        raise ValueError("Unsafe collector URL")
    if parsed.port and parsed.port not in {80, 443}:
        raise ValueError("Collector port must be HTTP(S) standard port")
    if parsed.hostname.lower() == "localhost" or parsed.hostname.lower().endswith(
        (".localhost", ".local")
    ):
        raise ValueError("Local destinations are forbidden")
    addresses = resolver(
        parsed.hostname,
        parsed.port or (443 if parsed.scheme == "https" else 80),
        type=socket.SOCK_STREAM,
    )
    ips = sorted({str(ipaddress.ip_address(row[4][0])) for row in addresses})
    if not ips or any(not ipaddress.ip_address(ip).is_global for ip in ips):
        raise ValueError("Non-public collector destination")
    return parsed, ips[0]


class PinnedHTTPS(http.client.HTTPSConnection):
    def __init__(self, host, port, address):
        super().__init__(host, port, timeout=15, context=ssl.create_default_context())
        self.address = address

    def connect(self):
        self.sock = self._context.wrap_socket(
            socket.create_connection((self.address, self.port), self.timeout),
            server_hostname=self.host,
        )


def http_fetch(url, headers, *, resolver=socket.getaddrinfo):
    for redirects in range(4):
        parsed, address = safe_destination(url, resolver=resolver)
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
        connection = (
            PinnedHTTPS(parsed.hostname, port, address)
            if parsed.scheme == "https"
            else http.client.HTTPConnection(address, port, timeout=15)
        )
        try:
            request_headers = dict(headers) | {
                "Host": parsed.netloc,
                "User-Agent": "MarketMind-Monitor/1.0",
            }
            connection.request(
                "GET",
                (parsed.path or "/") + ("?" + parsed.query if parsed.query else ""),
                headers=request_headers,
            )
            response = connection.getresponse()
            metadata = {k.lower(): v for k, v in response.getheaders()}
            if response.status in {301, 302, 303, 307, 308}:
                if redirects == 3 or not metadata.get("location"):
                    raise ValueError("Collector redirect limit")
                url = urljoin(url, metadata["location"])
                # Validator headers belong to the original resource only.
                headers = {}
                continue
            if int(metadata.get("content-length", "0")) > MAX_BYTES:
                raise ValueError("Source response exceeds size limit")
            content = response.read(MAX_BYTES + 1)
            if len(content) > MAX_BYTES:
                raise ValueError("Source response exceeds size limit")
            return response.status, metadata, content
        finally:
            connection.close()
    raise ValueError("Collector redirect limit")


def extract(source, raw, content_type):
    if len(raw) > MAX_BYTES:
        raise ValueError("Source response exceeds size limit")
    text = raw.decode("utf-8-sig")
    if source.source_type in {"json", "local_json"}:
        if source.source_type == "json" and "json" not in content_type:
            raise ValueError("Expected JSON content type")
        value = json.loads(
            text,
            parse_float=Decimal,
            parse_constant=lambda x: (_ for _ in ()).throw(
                ValueError("Nonfinite value")
            ),
        )
        published = None
        if source.published_pointer:
            published = value
            for key in source.published_pointer:
                published = published[key]
            published = utc(published)
        for key in source.pointer:
            value = value[key]
        return value, published
    if source.source_type == "csv":
        if not any(x in content_type for x in ("csv", "text/plain", "octet-stream")):
            raise ValueError("Expected CSV content type")
        rows = list(csv.DictReader(io.StringIO(text)))
        if not rows or any(source.csv_column not in r for r in rows):
            raise ValueError("CSV source schema changed")
        return [r[source.csv_column] for r in rows], None
    if source.source_type in {"rss", "atom"}:
        if (
            not any(x in content_type for x in ("xml", "rss", "atom"))
            or "<!DOCTYPE" in text.upper()
            or "<!ENTITY" in text.upper()
        ):
            raise ValueError("Unsafe or unexpected XML feed")
        root = ElementTree.fromstring(text)
        rows = []
        for item in list(root.findall(".//item")) + list(
            root.findall(".//{http://www.w3.org/2005/Atom}entry")
        ):
            rows.append(
                {
                    node.tag.split("}")[-1]: node.text or node.attrib.get("href", "")
                    for node in item
                    if node.tag.split("}")[-1]
                    in {"title", "link", "guid", "id", "pubDate", "updated", "summary"}
                }
            )
        if not rows:
            raise ValueError("Feed schema changed or empty coverage")
        return rows, None
    if not content_type.startswith("text/"):
        raise ValueError("Expected text content type")
    return text.strip(), None


class CollectorRegistry:
    def __init__(self, repo, *, fetch=None, resolver=socket.getaddrinfo):
        self.repo, self.fetch, self.resolver = repo, fetch, resolver

    async def collect(self, source, previous=None, *, now=None):
        previous = previous or {}
        checked = utc(now or clock())
        common = dict(
            source_id=source.source_id,
            checked_at=checked,
            source_url=source.url or source.path,
        )
        if previous.get("next_allowed_at") and checked < utc(
            previous["next_allowed_at"]
        ):
            return SourceObservation(
                **common,
                success=False,
                error="SOURCE_BACKOFF",
                retry_after_seconds=max(
                    1, int((utc(previous["next_allowed_at"]) - checked).total_seconds())
                ),
            )
        if (
            previous.get("fingerprint")
            and not previous.get("failures")
            and not source.freshness_seconds
            and previous.get("checked_at")
            and checked
            < utc(previous["checked_at"])
            + timedelta(seconds=source.min_interval_seconds)
        ):
            return SourceObservation(
                **common,
                success=True,
                unchanged=True,
                value=previous.get("value"),
                fingerprint=previous.get("fingerprint"),
                etag=previous.get("etag"),
                last_modified=previous.get("last_modified"),
            )
        try:
            if source.source_type == "local_json":
                _, path = self.repo.resolve_path(source.path, write=True)
                if path.stat().st_size > MAX_BYTES:
                    raise ValueError("Local source exceeds size limit")
                status, headers, raw = (
                    200,
                    {"content-type": "application/json"},
                    path.read_bytes(),
                )
            else:
                safe_destination(source.url, resolver=self.resolver)
                validators = {
                    k: v
                    for k, v in [
                        ("If-None-Match", previous.get("etag")),
                        ("If-Modified-Since", previous.get("last_modified")),
                    ]
                    if v
                }
                if self.fetch:
                    status, headers, raw = await self.fetch(source.url, validators)
                else:
                    status, headers, raw = await asyncio.to_thread(
                        http_fetch, source.url, validators, resolver=self.resolver
                    )
            if status == 304:
                if not previous.get("fingerprint"):
                    raise ValueError("304 without a validated previous observation")
                published = (
                    utc(previous["published_at"])
                    if previous.get("published_at")
                    else None
                )
                if source.freshness_seconds and (
                    published is None
                    or checked - published > timedelta(seconds=source.freshness_seconds)
                ):
                    raise ValueError("Cached source freshness cannot be established")
                return SourceObservation(
                    **common,
                    success=True,
                    unchanged=True,
                    status_code=304,
                    value=previous.get("value"),
                    fingerprint=previous["fingerprint"],
                    published_at=published,
                    etag=previous.get("etag"),
                    last_modified=previous.get("last_modified"),
                )
            if status != 200:
                retry = 0
                if status in {429, 500, 502, 503, 504}:
                    retry = min(3600, 60 * 2 ** min(previous.get("failures", 0), 5))
                    value = headers.get("retry-after", "")
                    if value.isdigit():
                        retry = min(86400, max(retry, int(value)))
                    elif value:
                        try:
                            retry = min(
                                86400,
                                max(
                                    retry,
                                    int(
                                        (
                                            utc(parsedate_to_datetime(value)) - checked
                                        ).total_seconds()
                                    ),
                                ),
                            )
                        except ValueError:
                            pass
                return SourceObservation(
                    **common,
                    success=False,
                    status_code=status,
                    error="HTTP_SOURCE_FAILED",
                    retry_after_seconds=retry or None,
                )
            value, published = extract(source, raw, headers.get("content-type", ""))
            # Preserve exact noninteger JSON values as strings across the
            # forecasting adapter's Decimal parser and private JSON spool.
            value = json.loads(canonical(value))
            if len(canonical(value).encode()) > 16000:
                raise ValueError("Configure a compact source extraction")
            reject_secrets(canonical(value))
            if published and published > checked:
                raise ValueError("Publication timestamp is in the future")
            if source.freshness_seconds and (
                published is None
                or checked - published > timedelta(seconds=source.freshness_seconds)
            ):
                raise ValueError("Source freshness cannot be established")
            fingerprint = hashlib.sha256(
                canonical(
                    [source.source_id, source.url or source.path, published, value]
                ).encode()
            ).hexdigest()
            return SourceObservation(
                **common,
                success=True,
                status_code=200,
                value=value,
                published_at=published,
                raw_fingerprint=hashlib.sha256(raw).hexdigest(),
                fingerprint=fingerprint,
                unchanged=fingerprint == previous.get("fingerprint"),
                etag=headers.get("etag"),
                last_modified=headers.get("last-modified"),
            )
        except (
            ValueError,
            KeyError,
            IndexError,
            TypeError,
            OSError,
            ElementTree.ParseError,
            http.client.HTTPException,
        ):
            return SourceObservation(
                **common,
                success=False,
                error="SOURCE_SCHEMA_OR_FETCH_FAILED",
                retry_after_seconds=60,
            )
