"""Core contracts reject unknowns/booleans without manufacturing official facts."""

from datetime import datetime, timezone, timedelta
from decimal import Decimal, localcontext
import pytest
from marketmind.forecasting.contracts import (
    AnswerDomain,
    Claim,
    PayoffContract,
    ResolverSelector,
    RoundMechanics,
    SourceCheck,
    SourceCoverage,
    ScientificTarget,
    ReportingRule,
    ParameterBasis,
    content_hash,
    payoff_contract_from_question,
    round_mechanics_from_mapping,
    strict_from_mapping,
)

T = datetime(2020, 1, 1, tzinfo=timezone.utc)


def payoff():
    return {
        "reference_stake": "1000",
        "bullseye_tolerance": "1",
        "partial_tolerance": "2",
        "bullseye_payout_at_reference_stake": "3000",
        "partial_payout_at_reference_stake": "1500",
        "miss_payout_at_reference_stake": "0",
        "scaling_confirmed": True,
        "scaling_rule": "proportional",
        "scaling_confirmation_source": "fixture-scaling",
        "payout_semantics": "gross",
        "semantics_confirmation_source": "fixture-ledger",
    }


def test_resolver_aliases_are_exact_and_unknown_fields_rejected():
    resolver = ResolverSelector.from_mapping(
        {"publisher": "p", "table": "t", "row": "r", "field": "v"}
    )
    assert resolver.table_id == "t" and resolver.column == "v"
    with pytest.raises(ValueError):
        ResolverSelector.from_mapping({"publisher": "p"})
    with pytest.raises(ValueError):
        ResolverSelector.from_mapping({"publisher": "p", "table": "a", "table_id": "b"})
    with pytest.raises(ValueError):
        ResolverSelector.from_mapping({"publisher": "p", "table": "a", "do_exec": "x"})
    with pytest.raises(ValueError):
        ResolverSelector.from_mapping({"publisher": "p", "table": "a", "row": True})


def test_answer_domain_has_exact_legal_grid_and_unknown_remains_unknown():
    domain = AnswerDomain("-.2", ".2", ".1", status="VERIFIED")
    assert domain.contains(".1") and not domain.contains(".11")
    assert not AnswerDomain(values=("0", "2"), status="CONDITIONAL").contains(1)
    with pytest.raises(ValueError):
        AnswerDomain("0", "1", True)
    with pytest.raises(ValueError):
        AnswerDomain("0", "1", ".1", integer="true")
    with pytest.raises(ValueError):
        AnswerDomain.from_mapping(
            {"minimum": 0, "maximum": 1, "quantum": ".1", "unknown": 1}
        )
    assert AnswerDomain().status == "UNKNOWN"


def test_payoff_unknown_domain_and_unknown_semantics_are_conditional():
    result = payoff_contract_from_question({"payoff": payoff(), "answers": ["0", "1"]})
    assert result.status == "CONDITIONAL"
    assert result.answer_domain.status == "CONDITIONAL"
    assert result.gross_returns["bullseye"] == 3
    assert result.void_rule == "UNKNOWN"
    bad = payoff()
    bad["unrecognised_relative_percent"] = "10"
    with pytest.raises(ValueError):
        payoff_contract_from_question({"payoff": bad, "answers": ["0"]})
    bad = payoff()
    bad["scaling_confirmed"] = "true"
    with pytest.raises(ValueError):
        payoff_contract_from_question({"payoff": bad, "answers": ["0"]})
    unknown = payoff()
    unknown.update(payout_semantics="unknown", semantics_confirmation_source=None)
    assert (
        payoff_contract_from_question(
            {"payoff": unknown, "answers": ["0"]}
        ).gross_returns["bullseye"]
        is None
    )


def test_typed_payoff_bands_reuse_canonical_relative_predicate():
    bands = {
        key: {
            "kind": "RELATIVE",
            "amount": amount,
            "unit": "PERCENT",
            "reference": "ACTUAL",
        }
        for key, amount in [("bullseye", "1"), ("partial", "2")]
    }
    contract = PayoffContract(
        AnswerDomain(values=(1, 2), status="CONDITIONAL"),
        1000,
        bands,
        {"bullseye": 3, "partial_only": "1.5", "miss": 0},
    )
    assert contract.bands["bullseye"].contains("100", "101")
    assert not contract.bands["bullseye"].contains("100", "102")
    bands["bullseye"]["reference"] = "ANSWER"
    with pytest.raises(ValueError):
        PayoffContract(None, 1000, bands, {"bullseye": 3, "partial_only": 1, "miss": 0})


def test_round_mechanics_unknown_flags_not_zero_false_or_string_boolean():
    unknown = round_mechanics_from_mapping({})
    assert unknown.bankroll is unknown.cash_retained is unknown.full_deployment is None
    with pytest.raises(ValueError):
        round_mechanics_from_mapping(
            {"bankroll": "10", "cash_retained": "false", "full_deployment": False}
        )
    with pytest.raises(ValueError):
        RoundMechanics("10", True, False, stake_quantum=True)
    with pytest.raises(ValueError):
        RoundMechanics("10", True, False, stake_quantum=2, commitments={"q": 3})
    with pytest.raises(ValueError):
        RoundMechanics("10", True, False, commitments={"q": 11})
    with pytest.raises(ValueError):
        RoundMechanics("10", True, False, lock_at=T, lock_status="KNOWN")
    with pytest.raises(ValueError):
        round_mechanics_from_mapping(
            {
                "bankroll": 10,
                "cash_retained": True,
                "full_deployment": False,
                "paid_backend": "yes",
            }
        )


def test_claim_and_coverage_require_actual_checks_and_preserve_unknowns():
    claim = Claim(
        "c", "OBSERVATION", "3", "pp", "q", ("source:span",), status="TRANSCRIBED"
    )
    assert claim.available_at is None
    with pytest.raises(ValueError):
        Claim("c", "OBSERVATION", True, "pp", "q")
    with pytest.raises(ValueError):
        Claim("c", "JUDGMENT", ".65", "probability", "q")
    with pytest.raises(ValueError):
        Claim("c", "OBSERVATION", "3", "pp", "q", status="VERIFIED")
    check = SourceCheck("s", "SUCCESS", T, "snapshot")
    coverage = SourceCoverage("plan", ("s",), (check,), T, T, T, {"parser": True})
    assert coverage.complete
    assert not SourceCoverage(
        "plan", ("s",), (check,), T, T, T, {"parser": None}
    ).complete
    assert not SourceCoverage("plan", (), (), T, T, T, {}).complete
    with pytest.raises(ValueError):
        SourceCheck("s", "SUCCESS", T, None)
    with pytest.raises(ValueError):
        SourceCoverage(
            "plan",
            ("s",),
            (check,),
            T + timedelta(seconds=1),
            T + timedelta(seconds=2),
            T,
            {},
        )


def test_high_precision_scientific_hash_does_not_round_at_ambient_28_digits():
    a = Decimal("1.00000000000000000000000000000000000001")
    b = Decimal("1.00000000000000000000000000000000000002")
    assert content_hash(a) != content_hash(b)
    assert content_hash(Decimal("1.00")) == content_hash(Decimal("1"))
    with pytest.raises(ValueError):
        ParameterBasis(
            "x", "m", True, "u", "scale", "JUDGMENT", rationale="Not a numeric input"
        )


def test_calendar_boolean_horizon_and_unregistered_verified_reporting_fail():
    with pytest.raises(ValueError):
        ReportingRule("OTHER", status="VERIFIED")
    with pytest.raises(ValueError):
        ReportingRule("ROUND", Decimal(1), tie_rule="UNKNOWN", status="VERIFIED")
    target = dict(
        competition_id="c",
        round_id="r",
        question_id="q",
        definition_version="v",
        variable_id="v",
        expression_AST={"op": "identity", "args": [{"component": "v", "unit": "u"}]},
        resolver_selector={"publisher": "p", "series": "s"},
        physical_unit="u",
        information_cutoff=T,
        reporting_rule=ReportingRule("CONTINUOUS"),
        calendar={"timezone": "UTC", "session_count": True},
    )
    with pytest.raises(ValueError):
        ScientificTarget(**target)


def test_exact_target_unit_scale_is_not_inferred_from_similar_numeric_display():
    from marketmind.forecasting.contracts import (
        validate_target_units,
        unit_conversion_factor,
    )

    ast = {"op": "identity", "args": [{"component": "yield", "unit": "percent"}]}
    assert unit_conversion_factor("percent", "bps") == 100
    with pytest.raises(ValueError, match="scale"):
        validate_target_units(ast, "bps", 1)
    validate_target_units(ast, "bps", 100)
    ratio = {
        "op": "ratio",
        "args": [
            {"component": "n", "unit": "count"},
            {"component": "d", "unit": "count"},
        ],
    }
    with pytest.raises(ValueError):
        validate_target_units(ratio, "percent", 1)
    validate_target_units(ratio, "percent", 100)
    with pytest.raises(ValueError):
        strict_from_mapping(Claim, {"claim_id": "only-one-field"})


def test_release_assessment_clock_is_separate_from_source_information_cutoff():
    from marketmind.forecasting.contracts import (
        ReleaseUseReceipt,
        require_release_coverage,
    )

    cutoff = T.replace(hour=9)
    receipt = ReleaseUseReceipt(
        "release",
        "target",
        cutoff,
        "KNOWN",
        "snapshot",
        "ACQUIRED",
        "CRITICAL",
        "USED_INPUT",
        ("claim",),
        ("feature",),
        "Impact assessed from frozen09:00 information",
        "independent-review",
        T.replace(hour=9, minute=15),
    )
    require_release_coverage(
        [receipt], cutoff, "target", assessed_by=T.replace(hour=9, minute=20)
    )
    with pytest.raises(ValueError):
        require_release_coverage(
            [receipt], cutoff, "target", assessed_by=T.replace(hour=9, minute=10)
        )
