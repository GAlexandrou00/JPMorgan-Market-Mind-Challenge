"""Source-model verification catches changed tails, omitted stresses and assumptions."""

from copy import deepcopy
from decimal import Decimal as D
import pytest
from marketmind.forecasting.research_reproduction import verify_source_output
from marketmind.forecasting.round_package import score_law


def model():
    return {
        "question_id": "Q01",
        "outcomes": [
            {"value": "0", "probability": 0.8},
            {"value": "100", "probability": 0.2},
        ],
        "variants": [
            {
                "name": "tail",
                "outcomes": [
                    {"value": "0", "probability": 0.4},
                    {"value": "100", "probability": 0.6},
                ],
            }
        ],
        "candidate_answers": ["0.0", "0.1"],
        "assumptions": {"weight": "judgment"},
    }


def test_complete_model_and_equivalent_decimal_grid():
    original = model()
    actual = deepcopy(original)
    actual["candidate_answers"] = ["0.00", "0.10"]
    result = verify_source_output(original, actual)
    assert result["laws_compared"] == 2 and result["candidate_count"] == 2


@pytest.mark.parametrize("change", ["tail", "stress", "assumptions", "grid", "mass"])
def test_bad_reproduction_fails(change):
    original = model()
    actual = deepcopy(original)
    if change == "tail":
        actual["outcomes"] = [{"value": "0", "probability": 1}]
    if change == "stress":
        actual["variants"] = []
    if change == "assumptions":
        actual["assumptions"]["weight"] = "different"
    if change == "grid":
        actual["candidate_answers"] = ["0.0"]
    if change == "mass":
        actual["outcomes"][0]["probability"] = 0.7
    with pytest.raises(ValueError):
        verify_source_output(original, actual)


def test_full_dynamic_range_tail_scoring(payout):
    # Serialized positive probabilities can span hundreds of decimal places.
    tiny = D("1e-100")
    from decimal import localcontext

    with localcontext() as ctx:
        ctx.prec = 130
        rest = str(1 - tiny)
    law = {
        "type": "discrete",
        "nodes": [
            {"value": "3.1", "weight": rest},
            {"value": "1000", "weight": str(tiny)},
        ],
    }
    result = score_law(law, D("3.1"), payout)
    assert result["probabilities"]["miss"] == tiny
    assert result["probabilities"]["partial_only"] == 0
