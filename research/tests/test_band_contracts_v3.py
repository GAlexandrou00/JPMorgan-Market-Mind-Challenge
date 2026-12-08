from dataclasses import replace
from decimal import Decimal as D
import pytest
from marketmind.models import BandDefinition, PayoutDefinition
from marketmind.scoring import (
    classify_outcome,
    distribution_band_probabilities,
    band_intervals,
)
from marketmind.forecasting.distributions import DiscreteDistribution
from marketmind.forecasting.model_families import CountKernelLaw


def payout(bull, partial):
    return PayoutDefinition(
        D(1000), D(0), D(1), D(3000), D(1500), D(0), band_definitions=(bull, partial)
    )


def test_relative_answer_vs_actual_denominator_and_exclusive_boundaries():
    answer = BandDefinition("RELATIVE", "10", "PERCENT", "ANSWER")
    actual = BandDefinition("RELATIVE", ".1", "FRACTION", "ACTUAL")
    assert answer.contains("100", "90") and not actual.contains("100", "90")
    assert actual.contains("100", "111") and not answer.contains("100", "111")
    assert actual.contains("-100", "-111") and not actual.contains("-100", "-90")
    p = payout(
        BandDefinition("ABSOLUTE", "1", upper_inclusive=False),
        BandDefinition("ABSOLUTE", "2"),
    )
    assert classify_outcome(D(0), D(1), p) == "partial_only"
    assert classify_outcome(D(0), D(-1), p) == "bullseye"


def test_relative_actual_intervals_match_independent_exact_predicates():
    for center in ("-2", "0", "2"):
        for ratio in (".1", "1", "2"):
            band = BandDefinition("RELATIVE", ratio, "FRACTION", "ACTUAL")
            intervals = band_intervals(center, band)
            for i in range(-60, 61):
                y = D(i) / 10
                independently = abs(D(center) - y) <= D(ratio) * abs(y)
                interval_hit = any(
                    (lo is None or y > lo or li and y == lo)
                    and (hi is None or y < hi or ui and y == hi)
                    for lo, hi, li, ui in intervals
                )
                assert interval_hit == independently


def test_registered_count_relative_scoring_matches_full_pmf_oracle():
    law = CountKernelLaw((10,), 2.0, (1.0,))
    p = payout(
        BandDefinition("RELATIVE", ".1", "FRACTION", "ACTUAL"),
        BandDefinition("RELATIVE", ".3", "FRACTION", "ACTUAL"),
    )
    result = distribution_band_probabilities(law, "10", p)
    oracle = {e: 0.0 for e in ("bullseye", "partial_only", "miss")}
    for y in range(1000):
        oracle[classify_outcome(D(10), D(y), p)] += law.pmf(y)
    assert tuple(map(float, result)) == pytest.approx(tuple(oracle.values()), abs=1e-12)


def test_open_zero_band_empty_and_malformed_contracts_fail():
    law = CountKernelLaw((0,), 1.0, (1.0,))
    p = payout(
        BandDefinition("ABSOLUTE", "0", lower_inclusive=False),
        BandDefinition("ABSOLUTE", "1"),
    )
    assert distribution_band_probabilities(law, "0", p)[0] == 0
    for args in [
        ("RELATIVE", ".1", "TARGET_UNITS", "ACTUAL"),
        ("RELATIVE", ".1", "FRACTION", None),
        ("ABSOLUTE", True),
    ]:
        with pytest.raises(ValueError):
            BandDefinition(*args)
    with pytest.raises(ValueError):
        BandDefinition.from_mapping(
            {"kind": "ABSOLUTE", "amount": "1", "arbitrary": "ignored"}
        )
