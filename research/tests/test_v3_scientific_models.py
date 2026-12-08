"""Independent recipe identities and adversarial chronological/scientific cases."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from math import log, sqrt
import json
import pytest

from marketmind.forecasting.contracts import (
    CapturedField,
    ParameterBasis,
    ReleaseUseReceipt,
    ReportingRule,
    ScientificTarget,
    VintageEvidence,
    content_hash,
    evaluate_expression,
    require_release_coverage,
    scientific_computation_key,
    strict_from_mapping,
    validate_parameter_registry,
)
from marketmind.forecasting.datasets import (
    ObservationRow,
    ExternalForecastRow,
    eligible_rows,
    freeze_dataset,
    paired_revisions,
)
from marketmind.forecasting.model_families import (
    CountKernelLaw,
    StudentMixtureLaw,
    fit_count,
    fit_dirichlet,
    fit_empirical,
    fit_location_scale,
    fit_path,
    law_from_recipe,
    law_recipe,
    reference_scale,
    block_bootstrap_sensitivity,
)
from marketmind.forecasting.model_registry import (
    ModelCard,
    admissible_windows,
    eligibility,
    fit_card,
    validate_candidate_set,
)
from marketmind.forecasting.model_validation import (
    ForecastCase,
    RecipeSetting,
    nested_evaluate,
    proper_loss,
    one_se_select,
    interval_score,
    calibration_diagnostics,
)
from marketmind.forecasting.distributions import DiscreteDistribution

UTC = timezone.utc
T = datetime(2020, 1, 1, tzinfo=UTC)


def test_nig_intercept_predictive_matches_separate_closed_form():
    y = [-2, -1, 0, 1, 2] * 6
    n = len(y)
    fit = fit_location_scale(y)
    # Independently scalar conjugate posterior: m=0 by symmetry, V=1/(n+1/4).
    scale = reference_scale(y)
    an = 3 + n / 2
    bn = 2 + sum((r / scale) ** 2 for r in y) / 2
    center_var = scale**2 * bn / (an - 1) / (n + 0.25)
    obs_var = scale**2 * bn / (an - 1)
    mu, var = fit.law.moments()
    assert mu == pytest.approx(0, abs=1e-14)
    assert var == pytest.approx(obs_var + center_var, rel=1e-13)
    assert fit.diagnostics["variance_components"][0][
        "center_variance"
    ] == pytest.approx(center_var)
    assert var != pytest.approx(obs_var + 2 * center_var)
    assert fit.law.dfs == (36.0,)


def test_gamma_zero_and_scale_mixture_integrates_once():
    y = [-2, -1, 0, 1, 2] * 12
    ordinary = fit_location_scale(y)
    mixture = fit_location_scale(y, scale_values=[1] * len(y), current_scale=1)
    assert mixture.law.weights == pytest.approx((0.5, 0.25, 0.25))
    assert mixture.law.moments() == pytest.approx(ordinary.law.moments())
    assert len(mixture.parameters["posteriors"]) == 3


def test_empirical_full_tails_support_and_degenerate_history():
    fit = fit_empirical([-2, -1, 0, 1, 2])
    assert fit.law.sf(10000) > 0
    assert fit.law.cdf(-10000) > 0
    assert fit.law.moments()[0] == pytest.approx(0)
    with pytest.raises(ValueError, match="NEEDS_PRIOR_SCALE"):
        fit_empirical([1, 1, 1])
    rounded = fit_empirical([1, 1, 1], reporting_quantum=".1")
    assert rounded.parameters["s_ref"] == 0.1
    bounded = fit_empirical([-2, -1, 0, 1, 2], support=(0, None))
    assert bounded.law.cdf(-1) == 0
    assert bounded.law.removed_mass == pytest.approx(0.5)
    assert bounded.diagnostics["support_review_required"]
    assert bounded.law.cdf(1) + bounded.law.sf(1) == pytest.approx(1)


def test_whole_mixture_support_conditioning_not_component_conditioning():
    from scipy.stats import t

    law = StudentMixtureLaw((1.0, -1.0), (0.4, 0.4), (5.0, 5.0), (0.5, 0.5), (0, None))
    raw_tail = 0.5 * t.sf(0, 5, loc=1, scale=0.4) + 0.5 * t.sf(0, 5, loc=-1, scale=0.4)
    expected = (
        0.5 * t.sf(1, 5, loc=1, scale=0.4) + 0.5 * t.sf(1, 5, loc=-1, scale=0.4)
    ) / raw_tail
    assert law.sf(1) == pytest.approx(expected)


def test_count_law_analytic_normalization_and_unseen_tail():
    law = fit_count([70, 88, 94, 93, 81]).law
    assert sum(law.pmf(k) for k in range(1000)) + law.sf(999) == pytest.approx(
        1, abs=1e-13
    )
    assert law.pmf(100) > 0
    assert law.sf(1000) > 0
    assert (
        law.logsf(10000) < -1000
    )  # complete analytic tail retained beyond float range
    finite = CountKernelLaw((2, 5), 2.0, (0.4, 0.6), 8)
    assert sum(finite.pmf(k) for k in range(9)) == pytest.approx(1, abs=1e-14)
    assert finite.sf(8) == 0
    assert law.probability_between(80, 90) == pytest.approx(
        sum(law.pmf(k) for k in range(80, 91))
    )
    assert law.quantile(0.5) in range(70, 95)


def test_dirichlet_unseen_categories_and_joint_parameter_uncertainty():
    fit = fit_dirichlet([2, 2, 2], support=range(4))
    assert fit.law.weights == tuple(map(Decimal, [".0625", ".0625", ".8125", ".0625"]))
    assert fit.parameters["posterior"] == ["0.25", "0.25", "3.25", "0.25"]
    with pytest.raises(ValueError):
        fit_dirichlet([4], support=range(4))
    with pytest.raises(ValueError):
        fit_dirichlet([1], support=range(4), alpha0=5)


def test_reporting_mass_not_density_and_coarse_logit_guard():
    fit = fit_empirical([-1, 0, 1], reporting_quantum="1")
    mass = fit.law.probability_between(Decimal("-.5"), Decimal(".5"))
    assert proper_loss(
        fit.law, "0", kind="LOG_MASS", reporting_quantum="1"
    ) == pytest.approx(-log(mass))
    with pytest.raises(ValueError, match="COARSE_REPORTING"):
        fit_location_scale([-0.1, 0, 0.1] * 20, reporting_quantum=".1")
    with pytest.raises(ValueError, match="COARSE_REPORTING"):
        fit_location_scale(
            [0.98, 0.99, 0.985] * 20,
            support=(0, 1),
            transform="LOGIT",
            reporting_quantum=".01",
        )
    with pytest.raises(ValueError, match="infinite moments"):
        fit_location_scale(list(range(60)), transform="LOG")


def test_censor_atoms_differ_from_conditional_support():
    c = StudentMixtureLaw((0.0,), (1.0,), (5.0,), (1.0,), (0, 1), "CENSOR")
    t = StudentMixtureLaw((0.0,), (1.0,), (5.0,), (1.0,), (0, 1), "CONDITION")
    assert c.atom_mass(0) == 0.5
    assert c.probability_between(0, 0) == 0.5
    assert t.probability_between(0, 0) == 0
    assert c.probability_between(0, 1) == pytest.approx(1)
    assert t.probability_between(0, 1) == pytest.approx(1)


def test_outside_support_explicit_intercept_fallback():
    xs = [[float(i)] for i in range(60)]
    fit = fit_location_scale(
        [(-1) ** i for i in range(60)], center_features=xs, current_features=[1000]
    )
    assert fit.diagnostics["outside_support"]
    assert fit.diagnostics["fallback"] == "INTERCEPT_GAMMA_ZERO"
    assert fit.parameters["posteriors"][0]["gamma"] == 0


def test_unknown_availability_and_future_forecasts_remain_separate():
    row = ObservationRow(
        "a",
        "s",
        "v",
        T,
        T,
        T,
        T + timedelta(days=2),
        "first",
        "a" * 64,
        "2",
        "u",
        "r",
        VintageEvidence.PUBLISHER_CLAIM,
        "KNOWN",
    )
    forecast = ExternalForecastRow(
        "f",
        "vendor",
        T,
        T,
        T + timedelta(days=20),
        "first",
        T,
        "20d",
        "3",
        "u",
        "mean",
        "b" * 64,
        VintageEvidence.VERIFIED_ORIGINAL,
        "KNOWN",
    )
    assert eligible_rows([row], T + timedelta(days=1))[0] == ()
    assert eligible_rows([forecast], T)[0] == (forecast,)
    selected, manifest = freeze_dataset(
        [row], target_hash="t", origin=T + timedelta(days=3)
    )
    assert manifest.evidence_class.value == "CURRENT_VINTAGE_PROXY"
    assert manifest.vintage_counts["PUBLISHER_CLAIM"] == 1
    with pytest.raises(ValueError, match="Duplicate"):
        eligible_rows([row, row], T)
    with pytest.raises(ValueError):
        paired_revisions({"a": 1}, {"b": 2}, stage_pair=("first", "second"))


def test_critical_release_requires_actual_claim_channel_not_keyword():
    receipt = ReleaseUseReceipt(
        "cpi",
        "target",
        T,
        "KNOWN",
        "source",
        "ACQUIRED",
        "CRITICAL",
        "UNASSESSED",
        ("CPI 3.2%",),
        (),
        "downloaded matching keywords",
        "reviewer",
        T,
    )
    with pytest.raises(ValueError, match="Critical releases"):
        require_release_coverage([receipt], T, "target")
    from dataclasses import replace

    used = replace(
        receipt,
        disposition="USED_INPUT",
        affected_feature_or_branch_refs=("current_cpi_feature",),
    )
    require_release_coverage([used], T, "target")
    with pytest.raises(ValueError):
        require_release_coverage([used], T, "different-target")


def test_influential_parameters_and_duplicate_uncertainty_fail():
    basis = ParameterBasis(
        "weight",
        "model",
        ".65",
        "probability",
        "scenario",
        "JUDGMENT",
        rationale="Predeclared illustrative scenario",
    )
    validate_parameter_registry(["weight"], [basis])
    with pytest.raises(ValueError):
        validate_parameter_registry(["weight", "scale"], [basis])
    with pytest.raises(ValueError):
        validate_parameter_registry(["weight"], [basis], ["macro", "macro"])
    with pytest.raises(ValueError):
        ParameterBasis(
            "weight",
            "m",
            ".65",
            "p",
            "scenario",
            "ESTIMATED",
            rationale="No fitting rows",
        )


def test_target_ast_dimension_and_scientific_cache_identity():
    expr = {
        "op": "signed_difference",
        "args": [{"component": "a", "unit": "bps"}, {"component": "b", "unit": "bps"}],
    }
    assert evaluate_expression(expr, {"a": "3.2", "b": "2.1"}) == Decimal("1.1")
    target = ScientificTarget(
        "c",
        "r",
        "q",
        "v",
        "spread",
        expr,
        {"publisher": "p", "series": "s"},
        "bps",
        T,
        ReportingRule("CONTINUOUS"),
    )
    key = lambda t, rows: scientific_computation_key(
        target=t,
        rows=rows,
        transforms=["identity"],
        parameters={},
        protocol="v1",
        code="c",
        environment="e",
        seed=0,
    )
    assert key(target, [1]) != key(target, [2])
    with pytest.raises(ValueError):
        strict_from_mapping(ReportingRule, {"kind": "CONTINUOUS", "payout": "2"})
    with pytest.raises(ValueError):
        evaluate_expression(
            {"op": "ratio", "args": [{"component": "a"}, {"component": "b"}]},
            {"a": 1, "b": 0},
        )


def test_proper_scores_against_hand_derived_finite_oracle():
    law = DiscreteDistribution.from_weights([0, 1], [".25", ".75"])
    assert proper_loss(law, 0, kind="BRIER") == pytest.approx(1.125)
    assert proper_loss(law, 0, kind="RPS") == pytest.approx(0.5625)
    assert proper_loss(law, 0, kind="CRPS") == pytest.approx(0.5625)
    assert interval_score(0, 1, 2, 0.2) == pytest.approx(11)
    impossible = DiscreteDistribution.from_weights([1], [1])
    assert proper_loss(impossible, 0, kind="LOG_MASS") == float("inf")


def test_one_se_simple_baseline_selected_and_common_folds_required():
    chosen, checks = one_se_select(
        {"complex": [1] * 12, "base": [1] * 12},
        complexity_order=("base", "complex"),
        seed=3,
    )
    assert chosen == "base"
    with pytest.raises(ValueError):
        one_se_select({"a": [1] * 11}, complexity_order=("a",), seed=0)


def test_nested_honest_earlier_predictions_future_change_invariant():
    cases = [
        ForecastCase(
            str(i),
            T + timedelta(days=i),
            T + timedelta(days=i, hours=12),
            str((i % 5) - 2),
        )
        for i in range(30)
    ]
    recipes = [
        RecipeSetting("base", "E", {"bandwidth_factor": 0.25}),
        RecipeSetting("smooth", "E", {"bandwidth_factor": 0.5}, False),
    ]
    before = nested_evaluate(
        cases, recipes, reporting_quantum="0.1", primary_loss="LOG_MASS", seed=3
    )
    from dataclasses import replace

    after = nested_evaluate(
        cases[:-1] + [replace(cases[-1], actual="999999")],
        recipes,
        reporting_quantum="0.1",
        primary_loss="LOG_MASS",
        seed=3,
    )
    assert before["outer_count"] > 0
    assert before["predictions"]["base"]["20"] == after["predictions"]["base"]["20"]
    assert before["outer"][:-1] == after["outer"][:-1]
    for row in before["outer"]:
        assert row["case_id"] not in row["inner_ids"]
        for rid in row["inner_ids"]:
            assert (
                cases[int(rid)].target_available_at <= cases[int(row["case_id"])].origin
            )


def test_registered_recipe_round_trip_and_unknown_engine():
    recipe = {
        "type": "registered_recipe",
        "engine": "D",
        "version": 1,
        "inputs": {"observations": [0, 1, 1], "support": [0, 1, 2]},
    }
    law = law_from_recipe(recipe)
    assert law_from_recipe(law_recipe(law)) == law
    with pytest.raises(ValueError):
        law_from_recipe({**recipe, "engine": "exec"})
    with pytest.raises(ValueError):
        law_from_recipe({**recipe, "version": True})


def test_eight_adapters_and_frozen_parameter_basis():
    assert admissible_windows("monthly", 4) == ("all",)
    assert admissible_windows("monthly", 70) == (36, 60)
    card = ModelCard(
        "release",
        "F1",
        "E",
        "t",
        "monthly",
        "consensus",
        "actual-consensus",
        reporting_quantum=".1",
    )
    metadata = {
        "target_hash": "t",
        "exact_definition": True,
        "matched_forecaster": True,
        "matched_horizon": True,
        "matched_vintage": True,
    }
    fit = fit_card(
        card,
        [-1, 0, 1],
        metadata=metadata,
        manifest_hash="m",
        row_ids=["a", "b", "c"],
        fit_origin=T,
    )
    assert set(fit.parameters) == {r["parameter_id"] for r in fit.parameter_basis}
    assert fit.parameter_basis
    assert eligibility(card, rows=[1], metadata={})["eligible"] is False
    with pytest.raises(ValueError):
        validate_candidate_set([card] * 5)


def test_p_coherent_synchronized_blocks_and_tail_limit():
    # 50 one-session targets; two path vectors give a tractable exact one-block law.
    import numpy as np

    close = np.exp(np.arange(51) * 0.001)
    data = np.column_stack((close, close * 1.01, close * 0.99, close * 1.002))
    fit = fit_path(data, horizon=1, current_close=2, functional="RANGE")
    assert fit.diagnostics["exact"]
    assert not fit.diagnostics["central_eligible"]
    assert fit.diagnostics["tail_support_review"]
    assert all(v > 0 for v in fit.law.values)
    bad = data.copy()
    bad[0, 2] = 100
    with pytest.raises(ValueError, match="Incoherent"):
        fit_path(bad, horizon=1, current_close=2)
    with pytest.raises(ValueError, match="resolution"):
        fit_path(data, horizon=1, current_close=2, source_resolution="DAILY_CLOSE")


def test_reporting_preimages_negative_ties_and_band_cells():
    from marketmind.forecasting.model_families import ReportedLaw, apply_reporting

    latent = StudentMixtureLaw((0.0,), (1.0,), (5.0,), (1.0,))
    reported = ReportedLaw(latent, Decimal("1"))
    # R=0 captures the entire [-.5,+.5] publication cell, not a point density.
    from scipy.stats import t

    assert reported.pmf(0) == pytest.approx(t.cdf(0.5, 5) - t.cdf(-0.5, 5))
    assert reported.probability_between(Decimal("-.2"), Decimal(".2")) == reported.pmf(
        0
    )
    assert reported.probability_between(Decimal(".1"), Decimal(".9")) == 0
    atomlaw = DiscreteDistribution.from_weights(
        ["-.5", ".5", "1.5"], [".2", ".3", ".5"]
    )
    halfup = ReportedLaw(atomlaw, Decimal(1), tie_rule="HALF_UP")
    even = ReportedLaw(atomlaw, Decimal(1), tie_rule="HALF_EVEN")
    assert halfup.pmf(-1) == pytest.approx(0.2)
    assert halfup.pmf(0) == 0
    assert halfup.pmf(1) == pytest.approx(0.3)
    assert halfup.pmf(2) == pytest.approx(0.5)
    assert even.pmf(0) == pytest.approx(0.5)
    assert even.pmf(2) == pytest.approx(0.5)
    trunc = ReportedLaw(atomlaw, Decimal(1), kind="TRUNCATE")
    assert trunc.pmf(0) == pytest.approx(0.5)
    assert trunc.pmf(1) == pytest.approx(0.5)
    assert law_from_recipe(law_recipe(reported)).pmf(0) == reported.pmf(0)
    assert (
        apply_reporting(
            reported, {"kind": "ROUND", "quantum": "1"}, outcome_space="REPORTED"
        )
        is reported
    )


def test_conditional_tree_local_sums_and_total_variance():
    from marketmind.forecasting.model_families import compile_scenario_tree

    law = lambda x: {"kind": "finite_v1", "values": [str(x)], "weights": ["1"]}
    tree = {
        "children": [
            {"probability": ".3", "law": law(0)},
            {
                "probability": ".7",
                "children": [
                    {"probability": ".5", "law": law(2)},
                    {"probability": ".5", "law": law(4)},
                ],
            },
        ]
    }
    mixture, leaves = compile_scenario_tree(tree)
    assert mixture.moments() == pytest.approx((2.1, 2.59))
    assert [r["probability"] for r in leaves] == ["0.3", "0.35", "0.35"]
    assert mixture.probability_between(0, 4) == pytest.approx(1)
    assert law_from_recipe(law_recipe(mixture)).moments() == pytest.approx(
        mixture.moments()
    )
    tree["children"][1]["children"][0]["probability"] = ".6"
    with pytest.raises(ValueError, match="locally"):
        compile_scenario_tree(tree)


def test_semantic_hash_ignores_acquisition_but_preserves_component_clocks():
    from marketmind.forecasting.contracts import semantic_target_projection

    x = {
        "expression_AST": {"op": "identity", "args": [{"component": "c"}]},
        "resolver_selector": {
            "publisher": "p",
            "series": "s",
            "evidence_refs": ["old"],
        },
        "information_cutoff": T,
        "exact_wording_ref": "old",
    }
    y = {
        **x,
        "exact_wording_ref": "new",
        "resolver_selector": {**x["resolver_selector"], "evidence_refs": ["new"]},
    }
    assert content_hash(semantic_target_projection(x)) == content_hash(
        semantic_target_projection(y)
    )
    y["information_cutoff"] = T + timedelta(seconds=1)
    assert content_hash(semantic_target_projection(x)) != content_hash(
        semantic_target_projection(y)
    )


def test_current_selector_fits_selected_setting_and_never_future_actual():
    from marketmind.forecasting.model_validation import (
        select_current,
        validation_summaries,
    )
    from dataclasses import replace

    cases = [
        ForecastCase(
            str(i),
            T + timedelta(days=i),
            T + timedelta(days=i, hours=12),
            str((i % 5) - 2),
        )
        for i in range(32)
    ]
    recipes = [
        RecipeSetting("base", "E", {"bandwidth_factor": 0.25}),
        RecipeSetting("smooth", "E", {"bandwidth_factor": 0.5}, False),
    ]
    fit, receipt, evaluation = select_current(
        cases,
        recipes,
        current_origin=T + timedelta(days=31),
        reporting_quantum=".1",
        primary_loss="LOG_MASS",
        seed=2,
    )
    # Case 31 is unresolved at the current origin; changing its outcome is irrelevant.
    changed = cases[:-1] + [replace(cases[-1], actual="999999")]
    fit2, receipt2, _ = select_current(
        changed,
        recipes,
        current_origin=T + timedelta(days=31),
        reporting_quantum=".1",
        primary_loss="LOG_MASS",
        seed=2,
    )
    assert fit.fit_hash == fit2.fit_hash
    assert receipt == receipt2
    assert (
        fit.parameters["bandwidth_factor"]
        == receipt.metric_summaries["chosen_setting"]["bandwidth_factor"]
    )
    assert "31" not in receipt.metric_summaries["training_ids"]
    summary = validation_summaries(evaluation, cases, seed=2)
    assert summary["calibration"]["rows"]
    assert summary["paired_baseline"]["n"] == len(evaluation["outer"])
    assert summary["paired_baseline"]["same_row_ids"] == [
        r["case_id"] for r in evaluation["outer"]
    ]


def test_sparse_current_selector_uses_fixed_baseline_without_tuned_claim():
    from marketmind.forecasting.model_validation import select_current

    cases = [
        ForecastCase(
            str(i), T + timedelta(days=i), T + timedelta(days=i, hours=12), str(i % 3)
        )
        for i in range(8)
    ]
    fit, receipt, evaluation = select_current(
        cases,
        [RecipeSetting("base", "E", {"bandwidth_factor": 0.5})],
        current_origin=T + timedelta(days=10),
        reporting_quantum=".1",
    )
    assert receipt.metric_summaries["fallback_sparse"]
    assert fit.parameters["bandwidth_factor"] == 0.25
    assert receipt.evaluation_status == "NO_ELIGIBLE_OUTER_FOLDS"


def test_all_analytic_laws_decode_decimal_string_transport():
    def transport(x):
        if isinstance(x, float):
            return str(x)
        if isinstance(x, dict):
            return {k: transport(v) for k, v in x.items()}
        if isinstance(x, (list, tuple)):
            return [transport(v) for v in x]
        return x

    laws = [
        fit_count([1, 2, 3]).law,
        fit_empirical([-1, 0, 1]).law,
        fit_location_scale([-1, 0, 1] * 20).law,
    ]
    for law in laws:
        original = law_recipe(law)
        restored = law_from_recipe(transport(original))
        assert restored.probability_between("0", "2") == pytest.approx(
            law.probability_between("0", "2")
        )
        assert restored.quantile(".5") == pytest.approx(law.quantile(".5"))
    with pytest.raises(ValueError, match="underflow"):
        CountKernelLaw((0,), 1, ("1e-10000",))


def test_bounded_level_changes_need_original_training_levels_for_censor_guard():
    changes = [-1, 0, 1] * 20
    with pytest.raises(ValueError, match="TRAINING_LEVELS_REQUIRED"):
        fit_location_scale(changes, baseline=100, support=(0, None))
    fit = fit_location_scale(
        changes, baseline=100, support=(0, None), training_levels=[20] * 60
    )
    assert fit.law.quantile(0.5) == pytest.approx(100)
    with pytest.raises(ValueError, match="Censored training"):
        fit_location_scale(
            changes, baseline=100, support=(0, None), training_levels=[0] + [20] * 59
        )


def test_close_only_path_and_prior_twenty_rms_are_executable():
    import numpy as np

    closes = np.exp(np.cumsum(np.sin(np.arange(80)) * 0.01))
    fit = fit_path(
        closes,
        horizon=1,
        current_close=closes[-1],
        source_resolution="DAILY_CLOSE",
        target_resolution="DAILY_CLOSE",
        functional="CLOSING_LEVEL",
        gamma=1,
        inner_origins=12,
    )
    assert fit.diagnostics["volatility_feature_mode"] == "DERIVED_PRIOR_20_RMS"
    expected = max(np.sqrt(np.mean(np.diff(np.log(closes))[-20:] ** 2)), 1e-4)
    assert fit.parameters["current_volatility"] == pytest.approx([expected])
    assert fit.diagnostics["blocks"] == 59
    assert fit.diagnostics["tail_support_review"]
    with pytest.raises(ValueError, match="extrema"):
        fit_path(
            closes,
            horizon=1,
            current_close=closes[-1],
            source_resolution="DAILY_CLOSE",
            target_resolution="DAILY_CLOSE",
            functional="RANGE",
        )


def test_analytic_contract_rejects_boolean_data_and_preserves_tiny_mixture_branch():
    from marketmind.forecasting.model_families import MixtureLaw

    with pytest.raises(ValueError, match="Boolean"):
        fit_location_scale(
            [-1, 0, 1] * 20, center_features=[[True]] * 60, current_features=[True]
        )
    with pytest.raises(ValueError, match="Boolean"):
        fit_path(
            [True] * 80,
            horizon=1,
            current_close=1,
            source_resolution="DAILY_CLOSE",
            target_resolution="DAILY_CLOSE",
            functional="CLOSING_LEVEL",
        )
    central = DiscreteDistribution.from_weights([0], [1])
    tail = DiscreteDistribution.from_weights([100], [1])
    from decimal import localcontext

    with localcontext() as ctx:
        ctx.prec = 10020
        tiny = Decimal("1e-10000")
        law = MixtureLaw((central, tail), (1 - tiny, tiny))
    assert law.probability_between(100, 100) == tiny
    assert law.log_probability_between(100, 100) == pytest.approx(float(tiny.ln()))


def test_censored_log_mass_includes_endpoint_atom():
    law = StudentMixtureLaw((0.0,), (1.0,), (5.0,), (1.0,), (0, 1), "CENSOR")
    assert law.log_probability_between(0, 0) == pytest.approx(log(0.5))
    assert fit_location_scale(
        [0.3, 0.5, 0.7] * 20, support=("0", "1"), transform="LOGIT"
    ).law.cdf(".5") == pytest.approx(0.5)


def test_sparse_frequency_window_is_largest_admitted_not_unbounded_history():
    card = ModelCard(
        "baseline",
        "F2",
        "E",
        "t",
        "monthly",
        "last stock",
        "signed changes",
        reporting_quantum=".1",
    )
    metadata = {
        "target_hash": "t",
        "exact_definition": True,
        "same_perimeter": True,
        "matched_horizon": True,
    }
    values = [(i % 7) - 3 for i in range(200)]
    fit = fit_card(
        card,
        values,
        metadata=metadata,
        manifest_hash="m",
        row_ids=[str(i) for i in range(200)],
        fit_origin=T,
    )
    assert fit.diagnostics["raw_n"] == 200
    assert fit.diagnostics["usable_n"] == 120
    assert fit.diagnostics["window_excluded_row_ids"] == [str(i) for i in range(80)]
    center = next(r for r in fit.parameter_basis if r["parameter_id"] == "centers")
    assert center["data_manifest_and_rows"] == ("m", *[str(i) for i in range(80, 200)])


def test_count_far_cell_positive_mass_crosses_canonical_scorer_without_underflow():
    from marketmind.models import PayoutDefinition, BandDefinition
    from marketmind.scoring import distribution_band_probabilities

    law = CountKernelLaw((0,), 1.0, (1.0,))
    assert (
        law.probability_between(1000, 1000) == 0
    )  # ordinary float diagnostics expose their range
    exact = law.decimal_probability_between(1000, 1000)
    assert exact > 0 and exact < Decimal("1e-434")
    payout = PayoutDefinition(
        Decimal(1), Decimal(0), Decimal(1), Decimal(3), Decimal(1), Decimal(0)
    )
    bull, partial, miss = distribution_band_probabilities(law, 1000, payout)
    assert (
        bull > 0
        and abs(bull / exact - 1) < Decimal("1e-26")
        and partial > 0
        and miss > 0
    )
    # Open endpoint subtraction uses the same stable singleton mass.
    payout = PayoutDefinition(
        Decimal(1),
        Decimal(0),
        Decimal(1),
        Decimal(3),
        Decimal(1),
        Decimal(0),
        band_definitions=(
            BandDefinition("ABSOLUTE", Decimal(0)),
            BandDefinition(
                "ABSOLUTE", Decimal(1), lower_inclusive=False, upper_inclusive=False
            ),
        ),
    )
    bull, partial, miss = distribution_band_probabilities(law, 1000, payout)
    assert bull > 0 and partial == 0
    # A gap between two distant modes cannot use subtracting rounded whole CDFs.
    bimodal = CountKernelLaw((0, 2000), 1.0, (0.5, 0.5))
    assert bimodal.decimal_probability_between(1000, 1000) > 0


def test_log_mass_without_explicit_quantum_preserves_rare_count_and_finite_atoms():
    from marketmind.forecasting.model_validation import proper_loss
    from marketmind.forecasting.distributions import DiscreteDistribution

    count = CountKernelLaw((0,), 1.0, (1.0,))
    assert proper_loss(count, 1000, kind="LOG_MASS") == pytest.approx(
        1000.4586751453871
    )
    finite = DiscreteDistribution.from_weights([0, 1000], [1, "1e-435"], normalize=True)
    assert proper_loss(finite, 1000, kind="LOG_MASS") == pytest.approx(
        435 * __import__("math").log(10)
    )
