import hashlib
from io import BytesIO
import pytest
from marketmind.forecasting.document_targets import (
    TextCountRule,
    count_document_term,
    count_physical_pdf_pages,
)


def test_exact_scope_unicode_standalone_hyphen_and_case():
    sections = {
        "prepared": "ＡＩ AI OpenAI artificial intelligence AI-powered ai",
        "qa": "AI AI AI",
        "tables": "AI",
    }
    rule = TextCountRule(
        "AI",
        ("prepared",),
        normalization="NFKC",
        case_sensitive=False,
        whole_word=True,
        hyphen_rule="SPLIT",
    )
    r = count_document_term(sections, rule, source_sha256="a" * 64)
    assert r["count"] == 4 and r["section_counts"] == {"prepared": 4}
    assert r["excluded_sections"] == ["qa", "tables"]
    assert all(m["section"] == "prepared" for m in r["match_locators"])
    preserve = TextCountRule("AI", ("prepared",), hyphen_rule="PRESERVE")
    assert count_document_term(sections, preserve, source_sha256="a" * 64)["count"] == 3
    case = TextCountRule("AI", ("prepared",), case_sensitive=True)
    assert count_document_term(sections, case, source_sha256="a" * 64)["count"] == 3
    with pytest.raises(ValueError):
        count_document_term(
            sections, TextCountRule("AI", ("missing",)), source_sha256="a" * 64
        )


def test_first_original_pdf_page_tree_includes_blank_and_annex_excludes_attachment():
    pypdf = pytest.importorskip("pypdf")
    # In-memory synthetic parser fixture; no authored user artifact or output file.
    writer = pypdf.PdfWriter()
    for _ in range(4):
        writer.add_blank_page(width=72, height=72)
    writer.add_metadata(
        {"/Title": "Cover, blank, content, internal annex; printed label 99"}
    )
    attachment = pypdf.PdfWriter()
    attachment.add_blank_page(width=72, height=72)
    attached = BytesIO()
    attachment.write(attached)
    writer.add_attachment("separate-annex.pdf", attached.getvalue())
    stream = BytesIO()
    writer.write(stream)
    raw = stream.getvalue()
    digest = hashlib.sha256(raw).hexdigest()
    result = count_physical_pdf_pages(raw, source_sha256=digest)
    assert result["count"] == 4 and result["separate_attachments_included"] is False
    with pytest.raises(ValueError):
        count_physical_pdf_pages(raw, source_sha256="0" * 64)
    assert hashlib.sha256(raw).hexdigest() == digest
