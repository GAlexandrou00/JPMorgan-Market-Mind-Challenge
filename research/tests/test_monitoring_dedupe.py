"""Checks URL/text normalization and information fingerprint identity."""

import pytest
from marketmind.monitoring.dedupe import (
    canonical_url,
    normalize_text,
    information_fingerprint,
)


def test_url_canonicalization_retains_meaning_and_removes_tracking():
    assert (
        canonical_url("HTTPS://Example.com:443/news?b=2&utm_source=a&a=1#part")
        == "https://example.com/news?a=1&b=2"
    )
    assert canonical_url("https://example.com/?id=1") != canonical_url(
        "https://example.com/?id=2"
    )
    assert canonical_url("https://example.com/A") != canonical_url(
        "https://example.com/a"
    )
    assert normalize_text("  HELLO\nＷorld  ") == "hello world"


def test_information_identity_is_distinct_from_record_id_and_url():
    a = information_fingerprint(
        event_id="reviewed-announcement", url="https://a.example"
    )
    b = information_fingerprint(
        event_id="reviewed-announcement", url="https://b.example"
    )
    assert a == b and len(a) == 64
    assert information_fingerprint(
        source="OFFICIAL", headline=" New Release "
    ) == information_fingerprint(source="official", headline="new release")
    assert information_fingerprint(
        source="official", source_record_id="series", content_hash="a" * 64
    ) != information_fingerprint(
        source="official", source_record_id="series", content_hash="b" * 64
    )
    assert information_fingerprint(
        url="https://a.example", headline="one"
    ) != information_fingerprint(url="https://a.example", headline="two")
    assert information_fingerprint(
        headline="release", published_at="2020-01-01T12:00:00Z"
    ) == information_fingerprint(
        headline="release", published_at="2020-01-01T13:00:00+01:00"
    )


@pytest.mark.parametrize(
    "url",
    [
        "ftp://example.com",
        "not a url",
        "https://user:secret@example.com",
        "https:///missing",
    ],
)
def test_invalid_urls(url):
    with pytest.raises(ValueError):
        canonical_url(url)


@pytest.mark.parametrize(
    "kwargs",
    [
        {},
        {"event_id": ""},
        {"source_record_id": "id"},
        {"published_at": "2020-01-01"},
        {"content_hash": "bad"},
    ],
)
def test_invalid_fingerprint_inputs(kwargs):
    with pytest.raises(ValueError):
        information_fingerprint(**kwargs)
