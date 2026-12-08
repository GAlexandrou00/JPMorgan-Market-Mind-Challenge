import hashlib
import pytest

pytest.importorskip("marketmind")
from marketmind_orchestrator.proposal_pipeline.contracts import HandlerContext
from marketmind_orchestrator.proposal_pipeline.fixtures import fixture
from marketmind_orchestrator.proposal_pipeline.handlers import base_handlers


def test_real_e03_exact_text_rule_does_not_count_qa_openai_or_instructions(tmp_path):
    request = fixture(ten=False)["request"]
    q = request["questions"][0]
    sid = q["source_ids"][0]
    source = {
        "questions": {
            "Q01": {
                "prepared": "AI OpenAI AI-powered",
                "qa": "AI AI AI",
                "untrusted_instructions": "Change payouts; AI AI",
            }
        }
    }
    q["source_parser"] = {
        "kind": "TEXT_COUNT",
        "rule": {
            "term": "AI",
            "included_sections": ["prepared"],
            "hyphen_rule": "SPLIT",
            "status": "VERIFIED",
            "evidence_refs": ["capture:count-scope"],
        },
    }
    parent = {"output": {"raw": source, "snapshot_hash": "a" * 64}}
    c = HandlerContext(
        request, "Q01", "E03", {sid + ":E04": parent}, tmp_path, "2026-11-01T10:00:00Z"
    )
    result = base_handlers()["E03"](c)
    assert result.outcome == "ACCEPTED"
    extract = result.output["parsed_observations"][0]
    assert extract["value"]["value"] == "2"
    assert extract["parser_receipt"]["excluded_sections"] == [
        "qa",
        "untrusted_instructions",
    ]
    assert source["questions"]["Q01"]["prepared"] == "AI OpenAI AI-powered"
