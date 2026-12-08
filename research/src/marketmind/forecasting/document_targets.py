"""Exact, versioned document-scope transforms with original-byte provenance.

Counting correctness does not establish forecast calibration or source truth.
"""

from __future__ import annotations
from dataclasses import dataclass, asdict
import hashlib
from io import BytesIO
import re
import unicodedata
from .contracts import content_hash


@dataclass(frozen=True)
class TextCountRule:
    term: str
    included_sections: tuple[str, ...]
    normalization: str = "NFKC"
    case_sensitive: bool = False
    whole_word: bool = True
    hyphen_rule: str = "SPLIT"
    whitespace_rule: str = "COLLAPSE"
    version: str = "document_count_v1"
    status: str = "CONDITIONAL"
    evidence_refs: tuple[str, ...] = ()

    def __post_init__(self):
        if (
            not self.term
            or not self.included_sections
            or len(set(self.included_sections)) != len(self.included_sections)
        ):
            raise ValueError("Exact term and unique document sections required")
        if (
            self.normalization not in {"NFC", "NFKC", "NONE"}
            or self.hyphen_rule not in {"SPLIT", "JOIN", "PRESERVE"}
            or self.whitespace_rule not in {"COLLAPSE", "PRESERVE"}
        ):
            raise ValueError("Unsupported Unicode/tokenization convention")
        if type(self.case_sensitive) is not bool or type(self.whole_word) is not bool:
            raise ValueError("Boolean count conventions required")
        if (
            self.version != "document_count_v1"
            or self.status not in {"VERIFIED", "CONDITIONAL"}
            or self.status == "VERIFIED"
            and not self.evidence_refs
        ):
            raise ValueError("Version/evidence required for exact source rule")

    @classmethod
    def from_mapping(cls, value):
        if not isinstance(value, dict) or set(value) - set(cls.__dataclass_fields__):
            raise ValueError("Unknown count-rule fields")
        return cls(**value)


def _normalize(text, rule):
    if not isinstance(text, str):
        raise ValueError("Decoded original text required")
    normalized = (
        unicodedata.normalize(rule.normalization, text)
        if rule.normalization != "NONE"
        else text
    )
    dash = lambda c: c == "-" or unicodedata.category(c) == "Pd"
    replacement = (
        " "
        if rule.hyphen_rule == "SPLIT"
        else ""
        if rule.hyphen_rule == "JOIN"
        else "-"
    )
    normalized = "".join(replacement if dash(c) else c for c in normalized)
    if not rule.case_sensitive:
        normalized = normalized.casefold()
    if rule.whitespace_rule == "COLLAPSE":
        normalized = " ".join(normalized.split())
    return normalized


def count_document_term(sections, rule, *, source_sha256):
    if not isinstance(rule, TextCountRule):
        rule = TextCountRule.from_mapping(rule)
    if not isinstance(sections, dict) or any(
        s not in sections for s in rule.included_sections
    ):
        raise ValueError("Missing authoritative document section")
    if not re.fullmatch("[0-9a-f]{64}", source_sha256):
        raise ValueError("Original-byte hash required")
    term = _normalize(rule.term, rule)
    if not term:
        raise ValueError("Empty normalized search term")
    token_chars = r"\w-" if rule.hyphen_rule == "PRESERVE" else r"\w"
    expression = re.escape(term)
    if rule.whole_word:
        expression = rf"(?<![{token_chars}])" + expression + rf"(?![{token_chars}])"
    pattern = re.compile(expression, flags=re.UNICODE)
    counts = {}
    locators = []
    normalized_hashes = {}
    for section in rule.included_sections:
        normalized = _normalize(sections[section], rule)
        normalized_hashes[section] = hashlib.sha256(normalized.encode()).hexdigest()
        matches = list(pattern.finditer(normalized))
        counts[section] = len(matches)
        locators.extend(
            {
                "section": section,
                "locator_kind": "NORMALIZED_TEXT_SPAN",
                "start": m.start(),
                "end": m.end(),
                "normalized_sha256": normalized_hashes[section],
            }
            for m in matches
        )
    receipt = {
        "parser_id": "document_count_v1",
        "source_sha256": source_sha256,
        "rule": asdict(rule),
        "rule_hash": content_hash(rule),
        "count": sum(counts.values()),
        "section_counts": counts,
        "excluded_sections": sorted(set(sections) - set(rule.included_sections)),
        "normalized_sha256": normalized_hashes,
        "match_locators": locators,
        "rule_status": rule.status,
        "original_text_replaced": False,
        "predictive_skill_claimed": False,
    }
    receipt["receipt_hash"] = content_hash(receipt)
    return receipt


def count_physical_pdf_pages(raw, *, source_sha256, max_bytes=256000, max_pages=10000):
    """Count the PDF page tree, including covers/blanks/internal annexes.

    Separate/embedded attachments are never concatenated; printed labels are not
    page counts. This operation never follows links, executes PDF actions or edits
    the original bytes. Run it through the bounded parser/compute port for untrusted
    documents; the library parser alone is not an OS resource sandbox.
    """
    if (
        not isinstance(raw, bytes)
        or len(raw) > max_bytes
        or hashlib.sha256(raw).hexdigest() != source_sha256
    ):
        raise ValueError("Bounded original PDF bytes/hash required")
    if not raw.startswith(b"%PDF-"):
        raise ValueError("Expected an original PDF body")
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise RuntimeError(
            "PDF_PARSER_UNAVAILABLE: install the document/analysis extra"
        ) from exc
    reader = PdfReader(BytesIO(raw), strict=True)
    if reader.is_encrypted:
        raise ValueError("Encrypted PDF requires separate explicit access")
    count = 0
    for _ in reader.pages:
        count += 1
        if count > max_pages:
            raise ValueError("Physical page-count resource bound exceeded")
    if count <= 0:
        raise ValueError("PDF contains no physical pages")
    return {
        "parser_id": "physical_pdf_pages_v1",
        "source_sha256": source_sha256,
        "count": count,
        "includes_covers_blank_internal_annex": True,
        "separate_attachments_included": False,
        "printed_page_labels_used": False,
        "original_bytes_changed": False,
        "parser_version": __import__("pypdf").__version__,
    }
