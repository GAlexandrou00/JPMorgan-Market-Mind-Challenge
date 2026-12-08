"""Physical copula and numerical validation tests, independent of payouts."""

from datetime import datetime, timedelta, timezone
from dataclasses import asdict
import numpy as np
import pytest
from marketmind.forecasting.joint import (
    validate_correlation,
    randomized_rank_pits,
    fit_gaussian_copula,
    copula_uniforms,
    factor_correlation,
    inverse_marginals,
    finite_inverse,
    marginal_dkw,
    selected_portfolio_precision,
    adaptive_copula_sample,
)


def test_psd_policy_repairs_only_roundoff_and_rejects_bad_matrix():
    a, receipt = validate_correlation([[1, 1], [1, 1]], fitted=True)
    assert receipt["repair_norm"] < 1e-6 and np.linalg.eigvalsh(a)[0] > 0
    with pytest.raises(ValueError, match="indefinite"):
        validate_correlation([[1, 1.01], [1.01, 1]])
    with pytest.raises(ValueError):
        validate_correlation([[1, 0.2], [0.3, 1]])


def test_gaussian_and_t_transform_preserve_uniform_marginals():
    for kind, df in [("gaussian", None), ("student_t", 4), ("student_t", 8)]:
        u, receipt = copula_uniforms(
            [[1, 0.6], [0.6, 1]], 65536, seed=123, kind=kind, df=df
        )
        assert marginal_dkw(u)["passed"]
        assert abs(u[:, 0].mean() - 0.5) < 0.004
        assert receipt["generator"] == "PCG64"


def test_inverse_atoms_and_opposed_pair():
    inv = finite_inverse([0, 3], [0.5, 0.5])
    assert inv(np.array([0, 0.5, 0.50001, 1])).tolist() == [0, 0, 3, 3]
    u, _ = copula_uniforms([[1, -1], [-1, 1]], 65536, seed=8)
    y = inverse_marginals(u, (inv, inv), outcome_spaces=("REPORTED", "REPORTED"))
    assert abs(np.mean(y[:, 0] + y[:, 1]) - 3) < 0.001
    assert np.corrcoef(y.T)[0, 1] < -0.999


def test_reporting_applied_exactly_once_and_factor_covariance():
    calls = []

    def report(x):
        calls.append(len(x))
        return np.round(x)

    u = np.array([[0.1, 0.1], [0.7, 0.7]])
    y = inverse_marginals(
        u,
        (lambda x: x * 2, lambda x: x * 2),
        outcome_spaces=("LATENT", "REPORTED"),
        reporting_maps=(report, report),
    )
    assert calls == [2]
    assert y[:, 1].tolist() == [0.2, 1.4]
    r = factor_correlation([0.5, -0.75, 0])
    assert r[0, 1] == -0.375 and np.allclose(np.diag(r), 1)


def series(n=60):
    start = datetime(2020, 1, 1, tzinfo=timezone.utc)
    rng = np.random.default_rng(5)
    x = rng.normal(size=(n, 2))
    x[:, 1] = 0.7 * x[:, 0] + 0.7 * x[:, 1]
    return {
        q: [
            {
                "row_id": f"{q}-{i}",
                "origin": (start + timedelta(days=i)).isoformat(),
                "available_at": (start + timedelta(days=i, hours=12)).isoformat(),
                "value": float(x[i, j]),
                "window_id": "ONE_DAY",
                "block_id": str(i // 10),
                "source_hash": "frozen",
                "vintage_status": "CURRENT_VINTAGE_PROXY",
                "target_hash": q,
            }
            for i in range(n)
        ]
        for j, q in enumerate(("Q1", "Q2"))
    }


def test_fit_joins_origins_filters_late_values_and_produces_actual_common_inner_scores():
    s = series()
    cutoff = datetime(2020, 3, 10, tzinfo=timezone.utc)
    a = fit_gaussian_copula(s, cutoff=cutoff, input_hash="fixture")
    assert a.inner_scores and len(a.inner_scores) == 4
    assert all(len(x["origin_row_ids"]) == 30 for x in a.inner_scores)
    assert a.evidence_class == "CURRENT_VINTAGE_PROXY"
    assert a.score_kind == "PROXY_RANK_UNIFORM_ENERGY_SCORE"
    # A giant genuinely future row cannot change earlier fits or selection.
    s["Q1"].append(
        {
            **s["Q1"][-1],
            "row_id": "future1",
            "origin": "2021-01-01T00:00:00Z",
            "available_at": "2021-01-02T00:00:00Z",
            "value": 1e20,
        }
    )
    s["Q2"].append(
        {
            **s["Q2"][-1],
            "row_id": "future2",
            "origin": "2021-01-01T00:00:00Z",
            "available_at": "2021-01-02T00:00:00Z",
            "value": -1e20,
        }
    )
    b = fit_gaussian_copula(s, cutoff=cutoff, input_hash="fixture")
    assert (
        a.correlation == b.correlation
        and a.shrinkage == b.shrinkage
        and a.inner_scores == b.inner_scores
    )


def test_ties_and_missing_origin_fail_honestly_or_are_excluded():
    ranks = randomized_rank_pits(np.array([[1, 0], [1, 1], [1, 2], [2, 3]]), 33)
    assert len(set(ranks[:3, 0])) == 3
    assert np.array_equal(
        ranks, randomized_rank_pits(np.array([[1, 0], [1, 1], [1, 2], [2, 3]]), 33)
    )
    s = series(30)
    s["Q1"].append(dict(s["Q1"][0]))
    with pytest.raises(ValueError, match="duplicate"):
        fit_gaussian_copula(s, cutoff="2020-03-01T00:00:00Z", input_hash="a")
    s = series(30)
    s["Q1"][0]["window_id"] = "WRONG_HORIZON"
    with pytest.raises(ValueError, match="Insufficient"):
        fit_gaussian_copula(s, cutoff="2020-03-01T00:00:00Z", input_hash="a")


def test_inner_predictions_do_not_consume_unavailable_training_targets():
    s = series(60)
    for row in s["Q1"][:40]:
        row["available_at"] = "2020-03-05T00:00:00Z"
    a = fit_gaussian_copula(s, cutoff="2020-03-10T00:00:00Z", input_hash="late")
    assert a.status == "SPARSE_NO_TUNING_IDENTITY_FALLBACK"
    assert not a.inner_scores and a.shrinkage == 1


def test_selected_validation_requires_independent_worlds_and_reports_loose_bound():
    r = np.array([-0.5, 0.5] * 32768)
    out = selected_portfolio_precision(
        r,
        return_bounds=(-1, 3),
        selection_stream="selection",
        validation_stream="validation",
    )
    assert out["status"] == "NUMERICAL_PRECISION_UNRESOLVED"
    assert out["utility_error_bound"] > 0.001
    with pytest.raises(ValueError, match="independent"):
        selected_portfolio_precision(
            r, return_bounds=(-1, 3), selection_stream="same", validation_stream="same"
        )


def test_adaptive_sampler_receipt_does_not_claim_joint_risk_from_marginals():
    values, receipt = adaptive_copula_sample(
        [[1, 0], [0, 1]],
        (finite_inverse([0, 1], [0.5, 0.5]),) * 2,
        outcome_spaces=("REPORTED", "REPORTED"),
        input_hash="test",
    )
    assert values.shape == (65536, 2)
    assert (
        receipt["joint_risk_precision"]
        == "REQUIRES_INDEPENDENT_SELECTED_PORTFOLIO_VALIDATION"
    )
    assert receipt["zero_observed_event_95_upper"] > 0


def test_actual_marginal_cdf_check_catches_wrong_inverse_not_just_uniform_draws():
    from marketmind.forecasting.joint import check_marginal_cdfs

    u, _ = copula_uniforms([[1]], 65536, seed=51)
    inv = finite_inverse([0, 3], [0.5, 0.5])
    cdf = lambda x: np.where(np.asarray(x) < 0, 0, np.where(np.asarray(x) < 3, 0.5, 1))
    y = inverse_marginals(u, (inv,), outcome_spaces=("REPORTED",))
    assert check_marginal_cdfs(y, (cdf,))["passed"]
    assert not check_marginal_cdfs(np.zeros_like(y), (cdf,))["passed"]


@pytest.mark.parametrize("value", [float("nan"), float("inf"), -0.1, 1.1])
def test_nonfinite_or_out_of_domain_marginal_diagnostics_reject(value):
    from marketmind.forecasting.joint import check_marginal_cdfs

    with pytest.raises(ValueError):
        marginal_dkw(np.array([[value]]))
    with pytest.raises(ValueError):
        check_marginal_cdfs(np.array([[0.0]]), (lambda x: np.full_like(x, value),))
