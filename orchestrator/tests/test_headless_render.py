import pytest
from marketmind_orchestrator.proposal_pipeline.render import render_proposal_markdown


def test_renderer_copies_cells_and_keeps_unavailable_question():
    row = {
        "question_id": "Q01",
        "answer": "2",
        "unit": "count",
        "calculation_hash": "calc",
        "probabilities": {
            "bullseye": ".57",
            "partial_only": ".22",
            "miss": ".21",
            "void": "0",
        },
        "confidence": {"value": "79"},
        "stake": "2500",
        "status": "CONDITIONAL",
    }
    missing = {
        "question_id": "Q02",
        "answer": None,
        "stake": None,
        "status": "INCOMPLETE",
    }
    envelope = {
        "status": "PROPOSAL_CONDITIONAL",
        "adapter": "REPLAY",
        "accepted_package_ref": "packet",
        "packet": {
            "questions": [row, missing],
            "portfolio": {
                "stakes": {"Q01": "2500"},
                "opportunity_scope": "RESTRICTED_USABLE_QUESTIONS",
                "allocation": {},
            },
            "missing_opportunities": ["Q02"],
        },
    }
    text = render_proposal_markdown(envelope)
    assert "| Q01 | 2 | count | 57.00% | 22.00% | 21.00% | 0.00% | 79 | 2500 |" in text
    assert "| Q02 | —" in text and "PROPOSED_NOT_ENTERED" in text
    row["stake"] = "2499"
    with pytest.raises(ValueError, match="portfolio"):
        render_proposal_markdown(envelope)
