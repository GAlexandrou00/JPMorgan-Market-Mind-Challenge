"""Normalizes deterministic identity signals and creates information fingerprints."""

import hashlib
import json
import re
import unicodedata
from datetime import timezone
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from ..models import timestamp


def normalize_text(text):
    if not isinstance(text, str):
        raise ValueError("Text must be a string")
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def canonical_url(url):
    """Drop fragments and known tracking parameters; retain meaningful query values.

    Does not equate http/https or www hosts; path case and trailing slash matter.
    """
    if not isinstance(url, str):
        raise ValueError("URL must be a string")
    parsed = urlsplit(url.strip())
    if (
        parsed.scheme.lower() not in {"http", "https"}
        or not parsed.hostname
        or parsed.username
        or parsed.password
    ):
        raise ValueError("An HTTP(S) URL without embedded credentials is required")
    host = parsed.hostname.lower()
    if ":" in host:
        host = "[" + host + "]"
    port = parsed.port
    if port and not (
        parsed.scheme.lower() == "https"
        and port == 443
        or parsed.scheme.lower() == "http"
        and port == 80
    ):
        host += f":{port}"
    query = [
        (key, value)
        for key, value in parse_qsl(parsed.query, keep_blank_values=True)
        if not key.lower().startswith("utm_") and key.lower() not in {"fbclid", "gclid"}
    ]
    return urlunsplit(
        (parsed.scheme.lower(), host, parsed.path or "/", urlencode(sorted(query)), "")
    )


def information_fingerprint(
    *,
    event_id=None,
    source_record_id=None,
    source=None,
    headline=None,
    published_at=None,
    url=None,
    content_hash=None,
):
    """Prefer reviewed event identity, then source record identity, then content signals.

    An explicit shared event_id deduplicates syndication across URLs. Content changes
    yield different fallback fingerprints. These signals do not establish independence.
    """

    def nonempty(value):
        return isinstance(value, str) and bool(value.strip())

    if event_id is not None:
        if not nonempty(event_id):
            raise ValueError("Event identifier must be nonempty")
        fields = {"event_id": event_id.strip()}
    elif source_record_id is not None:
        if not nonempty(source_record_id) or not nonempty(source):
            raise ValueError("Source and record identifier required together")
        fields = {
            "source": normalize_text(source),
            "record_id": source_record_id.strip(),
        }
        if content_hash is not None:
            fields["content_hash"] = content_hash
    else:
        fields = {}
        for key, value in (("source", source), ("headline", headline)):
            if value is not None:
                fields[key] = normalize_text(value)
        if url is not None:
            fields["url"] = canonical_url(url)
        if published_at is not None:
            fields["published_at"] = (
                timestamp(published_at).astimezone(timezone.utc).isoformat()
            )
        if content_hash is not None:
            fields["content_hash"] = content_hash
        if not any(fields.values()):
            raise ValueError("At least one meaningful identity signal required")
    if content_hash is not None and (
        not isinstance(content_hash, str)
        or not re.fullmatch(r"[0-9a-fA-F]{64}", content_hash)
    ):
        raise ValueError("Content hash must be a SHA256 hex digest")
    if "content_hash" in fields:
        fields["content_hash"] = fields["content_hash"].lower()
    return hashlib.sha256(
        json.dumps(fields, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
