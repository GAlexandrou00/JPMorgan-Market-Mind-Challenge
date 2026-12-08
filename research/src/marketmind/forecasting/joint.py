"""Payout-blind, marginal-preserving dependence recipes and precision diagnostics.

The exact finite payoff engine remains ``marketmind.return_first``. This module
fits/samples physical copulas only. Named stresses have no invented frequencies.
All imports are side-effect free; NumPy/SciPy are lazy analysis dependencies.
"""

from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
from math import ceil, log, sqrt, isfinite
from typing import Mapping, Callable


def _seed(ref, stream="fit"):
    return int.from_bytes(
        sha256((str(ref) + ":" + stream).encode()).digest()[:8], "big"
    )


def _aware(value):
    if isinstance(value, str):
        value = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if (
        not isinstance(value, datetime)
        or value.tzinfo is None
        or value.utcoffset() is None
    ):
        raise ValueError("Timezone-aware evidence clock required")
    return value


def validate_correlation(matrix, *, fitted=False):
    """Permit recorded roundoff repair only; reject material indefiniteness."""
    import numpy as np

    a = np.asarray(matrix, dtype=float)
    if (
        a.ndim != 2
        or a.shape[0] != a.shape[1]
        or not len(a)
        or not np.isfinite(a).all()
        or not np.allclose(a, a.T, atol=1e-12, rtol=0)
        or not np.allclose(np.diag(a), 1, atol=1e-12, rtol=0)
    ):
        raise ValueError("Symmetric unit-diagonal finite correlation required")
    eig, v = np.linalg.eigh(a)
    if eig[0] < -1e-10:
        raise ValueError("Materially indefinite supplied correlation")
    repaired = a
    if eig[0] < 1e-10:
        repaired = (v * np.maximum(eig, 1e-10)) @ v.T
        d = np.sqrt(np.diag(repaired))
        repaired = repaired / d[:, None] / d[None, :]
    norm = float(np.linalg.norm(repaired - a, ord="fro"))
    if fitted and norm > 1e-6:
        raise ValueError("Roundoff repair too large; new covariance estimate required")
    return repaired, {
        "repair_norm": norm,
        "minimum_original_eigenvalue": float(eig[0]),
        "floor": "1e-10",
    }


def randomized_rank_pits(values, seed):
    """Seeded empirical distributional transform; never call midranks exact PITs."""
    import numpy as np
    from scipy.stats import rankdata

    x = np.asarray(values, dtype=float)
    if x.ndim != 2 or not np.isfinite(x).all():
        raise ValueError("Finite complete error vectors required")
    n, k = x.shape
    rng = np.random.Generator(np.random.PCG64(seed))
    u = np.empty_like(x)
    for j in range(k):
        lo = rankdata(x[:, j], method="min") - 1
        hi = rankdata(x[:, j], method="max")
        ties = hi - lo > 1
        u[:, j] = (lo + 0.5) / n
        u[ties, j] = (
            lo[ties] + rng.uniform(size=int(ties.sum())) * (hi[ties] - lo[ties])
        ) / n
    return np.clip(u, 1 / (2 * n), 1 - 1 / (2 * n))


def _heldout_ranks(train, observed, seed):
    import numpy as np

    n = len(train)
    rng = np.random.Generator(np.random.PCG64(seed))
    u = []
    for j in range(train.shape[1]):
        lo = int((train[:, j] < observed[j]).sum())
        ties = int((train[:, j] == observed[j]).sum())
        u.append((lo + (rng.uniform() * ties if ties else 0.5)) / (n + 1))
    return np.clip(u, 1 / (2 * n), 1 - 1 / (2 * n))


def _correlation(z, shrinkage):
    import numpy as np

    if z.shape[1] == 1:
        return np.eye(1)
    r = np.corrcoef(z, rowvar=False)
    r = (1 - shrinkage) * r + shrinkage * np.eye(len(r))
    return validate_correlation(r, fitted=True)[0]


def _copula_logloss(u, r):
    import numpy as np
    from scipy.special import ndtri

    z = ndtri(u)
    sign, det = np.linalg.slogdet(r)
    if sign <= 0:
        raise ValueError("Nonpositive copula determinant")
    return float(0.5 * det + 0.5 * z @ (np.linalg.solve(r, z) - z))


def _energy_loss(u, r, seed, draws=2048):
    import numpy as np
    from scipy.special import ndtr

    rng = np.random.Generator(np.random.PCG64(seed))
    k = len(u)
    l = np.linalg.cholesky(r)
    a = ndtr(rng.standard_normal((draws, k)) @ l.T)
    b = ndtr(rng.standard_normal((draws, k)) @ l.T)
    return float(
        np.linalg.norm(a - u, axis=1).mean()
        - 0.5 * np.linalg.norm(a - b, axis=1).mean()
    )


@dataclass(frozen=True)
class CopulaFit:
    question_ids: tuple[str, ...]
    correlation: tuple[tuple[float, ...], ...]
    shrinkage: float
    evidence_class: str
    row_ids: tuple[str, ...]
    exclusions: tuple[dict, ...]
    inner_scores: tuple[dict, ...]
    repair: Mapping
    seed: int
    fit_cutoff: str
    score_kind: str
    status: str
    modeled_subset: tuple[str, ...]
    omitted_questions: tuple[str, ...]


def fit_gaussian_copula(
    series: Mapping[str, list[dict]],
    *,
    cutoff,
    input_hash,
    genuine_continuous_pits=False,
):
    """Join by origin/window and fit only contemporaneous available errors/PITs.

    Each series row contains row_id, origin, available_at, value, window_id,
    block_id, source_hash, vintage_status, target_hash. Missing/late rows and
    constant columns are excluded with reasons. The >=max(30,5k) and two-block
    guards are versioned design thresholds, not general statistical guarantees.
    """
    import numpy as np
    from scipy.special import ndtri

    cutoff = _aware(cutoff)
    qids = tuple(sorted(series))
    maps = {}
    excluded = []
    if not qids:
        raise ValueError("Named dependence series required")
    for qid in qids:
        by = {}
        for row in series[qid]:
            required = {
                "row_id",
                "origin",
                "available_at",
                "value",
                "window_id",
                "block_id",
                "source_hash",
                "vintage_status",
                "target_hash",
            }
            if not required <= set(row):
                raise ValueError("Incomplete error timing/provenance record")
            origin = _aware(row["origin"])
            avail = _aware(row["available_at"])
            key = (origin.astimezone(timezone.utc).isoformat(), row["window_id"])
            if key in by:
                raise ValueError(
                    "Ambiguous duplicate origin/window in dependence series"
                )
            if avail > cutoff or origin >= cutoff:
                excluded.append(
                    {
                        "question_id": qid,
                        "row_id": row["row_id"],
                        "reason": "NOT_AVAILABLE_AT_FIT",
                    }
                )
                continue
            if not row["source_hash"] or not row["target_hash"]:
                raise ValueError("Dependence source and target bindings required")
            value = row["value"]
            if isinstance(value, bool) or not isfinite(float(value)):
                raise ValueError("Finite error/PIT values required")
            by[key] = dict(row, value=float(value))
        maps[qid] = by
    common = set.intersection(*(set(maps[q]) for q in qids))
    keys = sorted(common)
    rows = np.array([[maps[q][key]["value"] for q in qids] for key in keys])
    for qid in qids:
        for key, row in maps[qid].items():
            if key not in common:
                excluded.append(
                    {
                        "question_id": qid,
                        "row_id": row["row_id"],
                        "reason": "UNMATCHED_ORIGIN_WINDOW",
                    }
                )
    if rows.ndim != 2 or not len(rows):
        raise ValueError("No aligned complete dependence vectors")
    keep = [j for j in range(len(qids)) if np.unique(rows[:, j]).size > 1]
    omitted = tuple(qids[j] for j in range(len(qids)) if j not in keep)
    for q in omitted:
        excluded.append({"question_id": q, "reason": "CONSTANT_UNINFORMATIVE_COLUMN"})
    modeled = tuple(qids[j] for j in keep)
    rows = rows[:, keep]
    k = len(modeled)
    n = len(rows)
    if not k or n < max(30, 5 * k):
        raise ValueError("Insufficient aligned dependence history")
    blocks = {tuple(maps[q][key]["block_id"] for q in modeled) for key in keys}
    if len(blocks) < 2:
        raise ValueError("At least two dependence evaluation blocks required")
    if genuine_continuous_pits and ((rows <= 0).any() or (rows >= 1).any()):
        raise ValueError("Genuine continuous PITs must be strictly interior")
    seed = _seed(input_hash)
    grid = (0.25, 0.5, 0.75, 1.0)
    score_kind = (
        "CONTINUOUS_COPULA_LOG_DENSITY"
        if genuine_continuous_pits
        else "PROXY_RANK_UNIFORM_ENERGY_SCORE"
    )
    scores = []
    # All shrinkage settings share the same earlier inner origins (up to forty).
    eligible_before = {
        idx: [
            j
            for j in range(idx)
            if all(
                _aware(maps[q][keys[j]]["available_at"]) <= _aware(keys[idx][0])
                for q in modeled
            )
        ]
        for idx in range(n)
    }
    origins = []
    for idx in range(n):
        if len(eligible_before[idx]) < max(30, 5 * k):
            continue
        if any(np.unique(rows[eligible_before[idx], j]).size < 2 for j in range(k)):
            excluded.append(
                {
                    "row_id": "|".join(maps[q][keys[idx]]["row_id"] for q in modeled),
                    "reason": "INNER_TRAINING_CONSTANT_COLUMN",
                }
            )
            continue
        origins.append(idx)
    origins = origins[-40:]
    losses = {w: [] for w in grid}
    if len(origins) >= 12:
        for idx in origins:
            train = rows[eligible_before[idx]]
            u = (
                train
                if genuine_continuous_pits
                else randomized_rank_pits(train, _seed(input_hash, f"train-{idx}"))
            )
            target = (
                rows[idx]
                if genuine_continuous_pits
                else _heldout_ranks(
                    train, rows[idx], _seed(input_hash, f"target-{idx}")
                )
            )
            z = ndtri(u)
            for w in grid:
                r = _correlation(z, w)
                loss = (
                    _copula_logloss(target, r)
                    if genuine_continuous_pits
                    else _energy_loss(target, r, _seed(input_hash, f"energy-{idx}"))
                )
                losses[w].append(loss)
        means = {w: float(np.mean(losses[w])) for w in grid}
        best = min(grid, key=lambda w: (means[w], -w))
        # Paired moving-block bootstrap SE; identical random indices for settings.
        from .model_validation import moving_block_samples

        groups = [
            "|".join(maps[q][keys[idx]]["block_id"] for q in modeled) for idx in origins
        ]
        eligible = []
        for w in grid:
            diff = np.array(losses[w]) - np.array(losses[best])
            draws, block = moving_block_samples(
                diff, seed=_seed(input_hash, "selector-bootstrap"), groups=groups
            )
            se = float(np.std(draws, ddof=1))
            scores.append(
                {
                    "shrinkage": w,
                    "mean_primary_loss": means[w],
                    "paired_se": se,
                    "block_length": block,
                    "origin_row_ids": [
                        maps[modeled[0]][keys[i]]["row_id"] for i in origins
                    ],
                }
            )
            if means[w] <= means[best] + se + 1e-12:
                eligible.append(w)
        selected = max(eligible)
        status = "FITTED_PRELIMINARY_INNER_SELECTED"
    else:
        selected = 1.0
        status = "SPARSE_NO_TUNING_IDENTITY_FALLBACK"
    u = rows if genuine_continuous_pits else randomized_rank_pits(rows, seed)
    r, repair = validate_correlation(_correlation(ndtri(u), selected), fitted=True)
    vintage = {maps[q][key]["vintage_status"] for q in modeled for key in keys}
    # Inner selection alone is not an untouched outer skill demonstration.
    evidence = (
        "SPARSE_PROVISIONAL"
        if genuine_continuous_pits and vintage == {"VERIFIED_ORIGINAL"}
        else "CURRENT_VINTAGE_PROXY"
    )
    return CopulaFit(
        modeled,
        tuple(tuple(float(x) for x in row) for row in r),
        selected,
        evidence,
        tuple("|".join(maps[q][key]["row_id"] for q in modeled) for key in keys),
        tuple(excluded),
        tuple(scores),
        repair,
        seed,
        cutoff.isoformat(),
        score_kind,
        status,
        modeled,
        omitted,
    )


def copula_uniforms(correlation, n, *, seed, kind="gaussian", df=None):
    """IID PCG64 Gaussian/t copula draws; t uses its matching CDF."""
    import numpy as np
    from scipy.special import ndtr
    from scipy.stats import t

    if type(n) is not int or n < 1 or type(seed) is not int:
        raise ValueError("Positive sample size and integer seed required")
    r, repair = validate_correlation(correlation)
    rng = np.random.Generator(np.random.PCG64(seed))
    eigen, vectors = np.linalg.eigh(r)
    z = rng.standard_normal((n, len(r))) @ (vectors * np.sqrt(eigen)).T
    if kind == "gaussian":
        u = ndtr(z)
    elif kind == "student_t":
        if df not in {4, 8}:
            raise ValueError("Declared t-copula stress df must be 4 or 8")
        z = z / np.sqrt(rng.chisquare(df, size=n) / df)[:, None]
        u = t.cdf(z, df)
    else:
        raise ValueError("Named supported copula kind required")
    return u, {
        "seed": seed,
        "generator": "PCG64",
        "kind": kind,
        "df": df,
        "repair": repair,
        "n": n,
        "structural_frequency": None
        if kind == "student_t"
        else "NOT_INFERRED_BY_SAMPLER",
    }


def factor_correlation(loadings):
    import numpy as np

    l = np.asarray(loadings, dtype=float)
    if l.ndim != 1 or not len(l) or not np.isfinite(l).all() or (abs(l) > 1).any():
        raise ValueError("Factor loadings in [-1,1] required")
    return np.outer(l, l) + np.diag(1 - l * l)


def inverse_marginals(
    uniforms, inverses: tuple[Callable, ...], *, outcome_spaces, reporting_maps=None
):
    """Map frozen marginals; reporting applies exactly once to LATENT draws."""
    import numpy as np

    u = np.asarray(uniforms, dtype=float)
    if (
        u.ndim != 2
        or u.shape[1] != len(inverses)
        or len(outcome_spaces) != len(inverses)
        or not np.isfinite(u).all()
        or (u < 0).any()
        or (u > 1).any()
    ):
        raise ValueError("Uniform/marginal dimension or probability mismatch")
    out = []
    for j, inverse in enumerate(inverses):
        if outcome_spaces[j] not in {"LATENT", "REPORTED"}:
            raise ValueError("Explicit outcome space required")
        x = np.asarray(inverse(u[:, j]), dtype=float)
        if (
            outcome_spaces[j] == "LATENT"
            and reporting_maps
            and reporting_maps[j] is not None
        ):
            x = np.asarray(reporting_maps[j](x), dtype=float)
        if x.shape != (len(u),) or not np.isfinite(x).all():
            raise ValueError("Invalid marginal inverse result")
        out.append(x)
    return np.column_stack(out)


def finite_inverse(values, probabilities):
    """Canonical generalized inverse; no atom jitter changes a frozen law."""
    import numpy as np

    values = np.asarray(values, dtype=float)
    p = np.asarray(probabilities, dtype=float)
    if (
        values.ndim != 1
        or p.shape != values.shape
        or not len(values)
        or (np.diff(values) <= 0).any()
        or not np.isfinite(values).all()
        or not np.isfinite(p).all()
        or (p < 0).any()
        or abs(float(p.sum()) - 1) > 1e-12
    ):
        raise ValueError("Ordered complete finite marginal required")
    c = np.cumsum(p)
    c[-1] = 1.0
    return lambda u: values[
        np.minimum(np.searchsorted(c, np.asarray(u), side="left"), len(values) - 1)
    ]


def marginal_dkw(uniforms, *, total_delta=1e-4, looks=5):
    """Simultaneous IID marginal diagnostic with explicit adaptive error spending."""
    import numpy as np

    u = np.asarray(uniforms, dtype=float)
    if (
        u.ndim != 2
        or not len(u)
        or not u.shape[1]
        or not np.isfinite(u).all()
        or (u < 0).any()
        or (u > 1).any()
        or not 0 < total_delta < 1
        or looks < 1
    ):
        raise ValueError("Invalid uniform data or DKW diagnostic policy")
    n, k = u.shape
    epsilon = sqrt(log(2 * k / (total_delta / looks)) / (2 * n))
    errors = []
    for j in range(k):
        x = np.sort(u[:, j])
        errors.append(
            float(
                max(np.max(np.arange(1, n + 1) / n - x), np.max(x - np.arange(n) / n))
            )
        )
    return {
        "epsilon": epsilon,
        "marginal_errors": errors,
        "passed": max(errors) <= epsilon,
        "family_delta": total_delta,
        "look_delta": total_delta / looks,
        "looks": looks,
        "iid_assumption": True,
    }


def check_marginal_cdfs(samples, cdfs, *, total_delta=1e-4, looks=5):
    """Check actual generated outcomes against each frozen (possibly atomic) CDF."""
    import numpy as np

    y = np.asarray(samples, dtype=float)
    if (
        y.ndim != 2
        or not len(y)
        or len(cdfs) != y.shape[1]
        or not np.isfinite(y).all()
        or not 0 < total_delta < 1
        or looks < 1
    ):
        raise ValueError("Invalid marginal validation")
    n, k = y.shape
    epsilon = sqrt(log(2 * k / (total_delta / looks)) / (2 * n))
    errors = []
    for j, cdf in enumerate(cdfs):
        values, counts = np.unique(y[:, j], return_counts=True)
        right = np.cumsum(counts) / n
        left = np.r_[0, right[:-1]]
        expected_right = np.asarray(cdf(values), dtype=float)
        expected_left = np.asarray(cdf(np.nextafter(values, -np.inf)), dtype=float)
        if (
            expected_right.shape != values.shape
            or expected_left.shape != values.shape
            or not np.isfinite(expected_right).all()
            or not np.isfinite(expected_left).all()
            or (expected_right < 0).any()
            or (expected_right > 1).any()
            or (expected_left < 0).any()
            or (expected_left > 1).any()
            or (expected_left > expected_right).any()
            or (np.diff(expected_right) < 0).any()
        ):
            raise ValueError("Invalid frozen marginal CDF")
        errors.append(
            float(
                max(
                    np.max(np.abs(right - expected_right)),
                    np.max(np.abs(left - expected_left)),
                )
            )
        )
    return {
        "epsilon": epsilon,
        "marginal_errors": errors,
        "passed": max(errors) <= epsilon,
        "family_delta": total_delta,
        "look_delta": total_delta / looks,
        "looks": looks,
        "iid_assumption": True,
    }


def selected_portfolio_precision(
    returns,
    *,
    alpha=0.95,
    lambda_=0.10,
    tau=0.0,
    delta=1e-4,
    candidates=1,
    looks=1,
    return_bounds,
    selection_stream,
    validation_stream,
    tolerance=0.001,
):
    """Fixed-selected-portfolio mean + CVaR bound on independent validation worlds."""
    import numpy as np
    from marketmind.return_first import fractional_cvar

    r = np.asarray(returns, dtype=float)
    if selection_stream == validation_stream:
        raise ValueError("Selection and validation streams must be independent")
    if (
        r.ndim != 1
        or not len(r)
        or not np.isfinite(r).all()
        or not 0 < alpha < 1
        or lambda_ < 0
        or not 0 < delta < 1
        or candidates < 1
        or looks < 1
    ):
        raise ValueError("Invalid numerical validation")
    lo, hi = return_bounds
    if (
        not isfinite(lo)
        or not isfinite(hi)
        or lo > hi
        or (r < lo - 1e-12).any()
        or (r > hi + 1e-12).any()
    ):
        raise ValueError("Return bounds violated")
    spent = delta / (candidates * looks)
    epsilon = sqrt(log(4 / spent) / (2 * len(r)))
    mean_error = (hi - lo) * epsilon
    dmax = max(tau - lo, 0.0)
    cvar_error = dmax * epsilon / (1 - alpha)
    error = mean_error + lambda_ * cvar_error
    return {
        "mean": float(r.mean()),
        "shortfall_cvar": fractional_cvar(
            np.maximum(tau - r, 0), np.full(len(r), 1 / len(r)), alpha
        ),
        "mean_error_bound": mean_error,
        "shortfall_cvar_error_bound": cvar_error,
        "utility_error_bound": error,
        "status": "VERIFIED_NUMERICAL"
        if error <= tolerance
        else "NUMERICAL_PRECISION_UNRESOLVED",
        "family_delta": delta,
        "per_candidate_look_delta": spent,
        "selection_stream": selection_stream,
        "validation_stream": validation_stream,
        "n": len(r),
        "tolerance": tolerance,
    }


def adaptive_copula_sample(
    correlation,
    inverses,
    *,
    outcome_spaces,
    input_hash,
    reporting_maps=None,
    max_draws=1048576,
    start_draws=65536,
    cdfs=None,
):
    """Bounded IID marginal-tested sampler; joint CVaR needs separate validation."""
    if (
        start_draws not in {65536, 131072, 262144, 524288, 1048576}
        or max_draws < start_draws
        or max_draws > 1048576
    ):
        raise ValueError("Sampling bounds outside registered policy")
    n = start_draws
    diagnostics = []
    while True:
        u, receipt = copula_uniforms(
            correlation, n, seed=_seed(input_hash, "selection")
        )
        x = inverse_marginals(
            u,
            tuple(inverses),
            outcome_spaces=outcome_spaces,
            reporting_maps=reporting_maps,
        )
        check = check_marginal_cdfs(x, cdfs) if cdfs is not None else marginal_dkw(u)
        diagnostics.append({"n": n, **check})
        if check["passed"] or n >= max_draws:
            break
        n = min(n * 2, max_draws)
    return x, {
        "sampling": receipt,
        "marginal_diagnostics": diagnostics,
        "status": (
            "MARGINALS_NUMERICALLY_CHECKED"
            if cdfs is not None
            else "UNIFORM_TRANSFORM_CHECKED_MARGINAL_CDFS_UNAVAILABLE"
        )
        if check["passed"]
        else "NUMERICAL_PRECISION_UNRESOLVED",
        "joint_risk_precision": "REQUIRES_INDEPENDENT_SELECTED_PORTFOLIO_VALIDATION",
        "zero_observed_event_95_upper": 1 - 0.05 ** (1 / n),
    }


def compile_payoff_partition(law_recipe, answer, payoff):
    """Exact F^-1(U)→canonical-tier map without approximating physical values.

    Finite atoms are classified by the canonical Decimal predicate. Analytic
    laws use exact event preimages: F(lo-) < U <= F(hi), adjusted for evidenced
    endpoint inclusion. This is physical quantile coupling, never payoff-rank
    coupling. Original complete laws remain authoritative outside this view.
    """
    from decimal import Decimal, localcontext
    from marketmind.models import PayoutDefinition, decimal
    from marketmind.scoring import (
        classify_outcome,
        bands_for_payout,
        band_intervals,
        _atom,
    )
    from .proposal import resolve_law
    from .distributions import DiscreteDistribution
    from .law_store import content_hash

    law = resolve_law(law_recipe)
    payout = PayoutDefinition.from_mapping(payoff)
    if isinstance(law, DiscreteDistribution):
        ordered = sorted(zip(law.values, law.weights))
        cuts = []
        events = []
        total = Decimal(0)
        with localcontext() as context:
            context.prec = max(80, max(-p.as_tuple().exponent for _, p in ordered) + 20)
            for value, probability in ordered:
                if not probability:
                    continue
                total += probability
                cuts.append(str(total))
                events.append(
                    ("bullseye", "partial_only", "miss").index(
                        classify_outcome(answer, value, payout)
                    )
                )
        return {
            "kind": "EXACT_FINITE_INVERSE_AND_CANONICAL_PREDICATE",
            "cuts": cuts,
            "events": events,
            "law_hash": content_hash(law_recipe),
            "positive_atoms": len(cuts),
            "full_law_retained": True,
        }
    bands = []
    for band in bands_for_payout(payout):
        intervals = []
        for lo, hi, li, ui in band_intervals(answer, band):
            low = (
                Decimal(0)
                if lo is None
                else decimal(str(law.cdf(lo))) - (_atom(law, lo) if li else Decimal(0))
            )
            high = (
                Decimal(1)
                if hi is None
                else decimal(str(law.cdf(hi)))
                - (_atom(law, hi) if not ui else Decimal(0))
            )
            if low < 0 and low >= Decimal("-1e-12"):
                low = Decimal(0)
            if high > 1 and high <= 1 + Decimal("1e-12"):
                high = Decimal(1)
            if not 0 <= low <= high <= 1:
                raise ValueError("Invalid physical inverse event preimage")
            intervals.append([str(low), str(high)])
        bands.append(intervals)
    return {
        "kind": "EXACT_CDF_EVENT_PREIMAGE",
        "bands": bands,
        "law_hash": content_hash(law_recipe),
        "full_law_retained": True,
        "proof": "U in (F(lower-),F(upper)] iff canonical inverse outcome lies in event",
    }


def validate_sampled_recipe(recipe, opportunities):
    from decimal import Decimal
    from .law_store import content_hash

    required = {
        "schema_version",
        "kind",
        "question_ids",
        "correlation",
        "marginals",
        "input_hash",
        "basis",
        "seed",
        "start_draws",
        "max_validation_draws",
        "selection_delta",
        "validation_delta",
        "copula_kind",
        "df",
    }
    if (
        not isinstance(recipe, dict)
        or set(recipe) != required
        or recipe["schema_version"] != 1
        or recipe["kind"] != "PHYSICAL_COPULA_V1"
    ):
        raise ValueError("Unregistered sampled physical joint recipe")
    ids = [q.question_id for q in opportunities]
    if (
        recipe["question_ids"] != ids
        or [m["question_id"] for m in recipe["marginals"]] != ids
    ):
        raise ValueError(
            "Sampled physical joint must bind the exact ordered opportunity vector"
        )
    if recipe["basis"] not in {
        "ELIGIBLE_FITTED_GAUSSIAN",
        "PREDECLARED_FACTOR_STRESS",
        "PREDECLARED_T_COPULA_STRESS",
    }:
        raise ValueError(
            "Physical dependence needs fitted eligibility or a named predeclared stress"
        )
    if recipe["copula_kind"] not in {"gaussian", "student_t"} or (
        recipe["copula_kind"] == "student_t"
    ) != (recipe["basis"] == "PREDECLARED_T_COPULA_STRESS"):
        raise ValueError("Physical copula kind/basis mismatch")
    if (
        recipe["copula_kind"] == "student_t"
        and recipe["df"] not in {4, 8}
        or recipe["copula_kind"] == "gaussian"
        and recipe["df"] is not None
    ):
        raise ValueError("Unregistered physical copula degrees of freedom")
    validate_correlation(recipe["correlation"])
    if len(recipe["correlation"]) != len(ids):
        raise ValueError("Physical copula dimension mismatch")
    if recipe["start_draws"] != 65536 or recipe["max_validation_draws"] not in {
        65536,
        131072,
        262144,
        524288,
        1048576,
    }:
        raise ValueError("Sample sizes outside registered D5 policy")
    if type(recipe["seed"]) is not int or not recipe["input_hash"]:
        raise ValueError("Frozen seed/input identity required")
    for key in ("selection_delta", "validation_delta"):
        if isinstance(recipe[key], bool) or not 0 < float(recipe[key]) <= 1e-4:
            raise ValueError("Invalid independent error-family allocation")
    for q, m in zip(opportunities, recipe["marginals"]):
        if set(m) != {
            "question_id",
            "outcome_law",
            "outcome_law_hash",
            "law_package_hash",
            "publication_branch",
            "probability_denominator",
            "answer",
            "payoff",
            "analysis_hash",
            "void_probability",
            "void_gross_return",
        }:
            raise ValueError("Incomplete frozen sampled marginal")
        if (
            content_hash(m["outcome_law"]) != m["outcome_law_hash"]
            or not m["analysis_hash"]
        ):
            raise ValueError("Stale sampled law/analysis binding")
        from .publication import predictive_package_hash

        branch = m["publication_branch"]
        if predictive_package_hash(m["outcome_law"], branch) != m["law_package_hash"]:
            raise ValueError("Stale physical law/publication package binding")
        conditional = branch.get("void_probability") is None
        if m["probability_denominator"] != (
            "GIVEN_VALID_RESOLUTION" if conditional else "UNCONDITIONAL"
        ):
            raise ValueError(
                "Unknown void mass cannot become an unconditional sampled law"
            )
        if (
            conditional
            and Decimal(str(m["void_probability"])) != 0
            or not conditional
            and Decimal(str(m["void_probability"]))
            != Decimal(branch["void_probability"])
        ):
            raise ValueError("Publication branch and sampling void mass disagree")
        void = Decimal(str(m["void_probability"]))
        if (
            not 0 <= void <= 1
            or len(q.probabilities) == 4
            and void != q.probabilities[3]
        ):
            raise ValueError("Sampled void marginal mismatch")
        from marketmind.models import PayoutDefinition
        from marketmind.scoring import (
            distribution_band_probabilities,
            displayed_payouts,
        )
        from .proposal import resolve_law

        payout = PayoutDefinition.from_mapping(m["payoff"])
        if payout.payout_semantics not in {"gross", "profit"}:
            raise ValueError(
                "Sampled payoff semantics must be an explicit evidenced/conditional case"
            )
        conditional = distribution_band_probabilities(
            resolve_law(m["outcome_law"]), m["answer"], payout
        )
        expected = tuple(p * (1 - void) for p in conditional) + (void,)
        actual = tuple(q.probabilities) + (Decimal(0),) * (4 - len(q.probabilities))
        if any(abs(a - b) > Decimal("1e-12") for a, b in zip(expected, actual)):
            raise ValueError(
                "Frozen physical law does not reproduce canonical payoff marginal"
            )
        rewards = displayed_payouts(payout, payout.reference_stake)
        gross = tuple(r / payout.reference_stake for r in rewards)
        if payout.payout_semantics == "profit":
            gross = (gross[0] + 1, gross[1] + 1, gross[2])
        if (
            gross != q.gross_per_coin[:3]
            or len(q.gross_per_coin) == 4
            and Decimal(str(m["void_gross_return"])) != q.gross_per_coin[3]
        ):
            raise ValueError("Sampled physical payoff/accounting mismatch")
    return recipe


def physical_payoff_draws(
    recipe, opportunities, n, *, stream="selection", compiled=None
):
    """Draw one physical copula world per row, then map its exact payoff cells."""
    import numpy as np
    from .law_store import content_hash

    recipe = validate_sampled_recipe(recipe, opportunities)
    if (
        type(n) is not int
        or not 1 <= n <= 1048576
        or stream not in {"selection", "validation"}
    ):
        raise ValueError("Unadmitted draw request")
    specs = recipe["marginals"]
    compiled = compiled or [
        compile_payoff_partition(m["outcome_law"], m["answer"], m["payoff"])
        for m in specs
    ]
    uniforms, sampling = copula_uniforms(
        recipe["correlation"],
        n,
        seed=_seed(recipe["seed"], stream),
        kind=recipe["copula_kind"],
        df=recipe["df"],
    )
    void_rng = np.random.Generator(
        np.random.PCG64(_seed(recipe["seed"], stream + "-void"))
    )
    voids = void_rng.uniform(size=uniforms.shape)
    events = np.full(uniforms.shape, 2, dtype=np.int8)
    lost_resolution = 0
    for j, (q, m, partition) in enumerate(zip(opportunities, specs, compiled)):
        if partition["law_hash"] != m["outcome_law_hash"]:
            raise ValueError("Compiled physical marginal drift")
        u = uniforms[:, j]
        if partition["kind"] == "EXACT_FINITE_INVERSE_AND_CANONICAL_PREDICATE":
            cuts = np.asarray(partition["cuts"], dtype=float)
            cuts[-1] = 1.0
            lost_resolution += int(np.sum(np.diff(np.r_[0.0, cuts]) == 0))
            indices = np.minimum(np.searchsorted(cuts, u, side="left"), len(cuts) - 1)
            events[:, j] = np.asarray(partition["events"], dtype=np.int8)[indices]
        else:
            memberships = []
            for ranges in partition["bands"]:
                mask = np.zeros(n, dtype=bool)
                for lower, upper in ranges:
                    mask |= (u > float(lower)) & (u <= float(upper))
                memberships.append(mask)
            events[:, j] = np.where(memberships[0], 0, np.where(memberships[1], 1, 2))
        events[voids[:, j] < float(m["void_probability"]), j] = 3
    returns = np.empty(uniforms.shape, dtype=float)
    for j, q in enumerate(opportunities):
        returns[:, j] = np.asarray(q.gross_per_coin, dtype=float)[events[:, j]]
    return (
        events,
        returns,
        {
            "sampling": sampling,
            "stream": stream,
            "n": n,
            "recipe_hash": content_hash(recipe),
            "physical_uniform_dkw": marginal_dkw(
                uniforms,
                total_delta=float(recipe["selection_delta"]) / 2
                if stream == "selection"
                else float(recipe["validation_delta"]) / 2,
            ),
            "mapping": "EXACT_PHYSICAL_INVERSE_CDF_PREIMAGE_THEN_CANONICAL_TIER",
            "payoff_rank_coupling": False,
            "void_coupling": "INDEPENDENT_PUBLICATION_INDICATORS_CONDITIONAL_ON_DECLARED_VOID_MARGINALS",
            "unreachable_sub_float_cdf_cells": lost_resolution,
            "complete_laws_trimmed": False,
            "unobserved_event_95_upper": 1 - 0.05 ** (1 / n),
        },
    )


def sampled_physical_joint(recipe, opportunities, *, deadline=None):
    """Merge payoff-equivalent sampled worlds with prespecified error spending."""
    import numpy as np
    import time

    n = recipe["start_draws"]
    checks = []
    compiled = [
        compile_payoff_partition(m["outcome_law"], m["answer"], m["payoff"])
        for m in recipe["marginals"]
    ]
    cells = sum(len(set(q.gross_per_coin)) for q in opportunities)
    while True:
        if deadline is not None and time.monotonic() >= deadline:
            raise ValueError("NUMERICAL_PRECISION_UNRESOLVED_SELECTION_DEADLINE")
        events, returns, receipt = physical_payoff_draws(
            recipe, opportunities, n, compiled=compiled
        )
        delta = float(recipe["selection_delta"]) / 2 / 5
        tolerance = sqrt(log(2 * cells / delta) / (2 * n))
        errors = []
        for j, q in enumerate(opportunities):
            for value in set(q.gross_per_coin):
                target = float(
                    sum(
                        p
                        for p, g in zip(q.probabilities, q.gross_per_coin)
                        if g == value
                    )
                )
                errors.append(
                    abs(float(np.mean(returns[:, j] == float(value))) - target)
                )
        passed = (
            max(errors, default=0) <= tolerance
            and receipt["physical_uniform_dkw"]["passed"]
        )
        checks.append(
            {
                "n": n,
                "maximum_marginal_error": max(errors, default=0),
                "tolerance": tolerance,
                "physical_cdf_passed": receipt["physical_uniform_dkw"]["passed"],
                "passed": passed,
            }
        )
        if passed:
            break
        if n >= 1048576:
            raise ValueError(
                "NUMERICAL_PRECISION_UNRESOLVED_MARGINAL_DIAGNOSTICS_AT_CAP"
            )
        n *= 2
    gross, counts = np.unique(returns, axis=0, return_counts=True)
    probabilities = counts.astype(float) / n
    metadata = {
        "kind": "IID_SAMPLED_PHYSICAL_COPULA_V1",
        "sample_size": n,
        "sample_counts": counts.tolist(),
        "marginal_tolerance": tolerance,
        "marginal_cell_count": cells,
        "family_delta": float(recipe["selection_delta"]) / 2,
        "looks": 5,
        "maximum_marginal_error": max(errors, default=0),
        "recipe_hash": receipt["recipe_hash"],
        "sampling_receipt": receipt,
        "look_diagnostics": checks,
        "mean_authority": "CANONICAL_FROZEN_MARGINALS",
        "validation_stream_required": True,
    }
    return (probabilities, gross, metadata)


def validate_selected_physical_portfolio(
    recipe, opportunities, constraints, stakes, policy, *, deadline=None
):
    """Freeze stakes; independently validate them with D8 conservative bounds."""
    import numpy as np
    import time
    from decimal import Decimal

    compiled = [
        compile_payoff_partition(m["outcome_law"], m["answer"], m["payoff"])
        for m in recipe["marginals"]
    ]
    xs = np.asarray([float(Decimal(str(stakes[q.question_id]))) for q in opportunities])
    bank = float(constraints.bankroll)
    retained = bank - float(xs.sum()) if constraints.cash_retained else 0.0
    support = [
        tuple(g for g, p in zip(q.gross_per_coin, q.probabilities) if p > 0)
        for q in opportunities
    ]
    low = (retained + sum(float(min(g)) * x for g, x in zip(support, xs))) / bank - 1
    high = (retained + sum(float(max(g)) * x for g, x in zip(support, xs))) / bank - 1
    n = 65536
    checks = []
    while True:
        if deadline is not None and time.monotonic() >= deadline:
            return {
                "status": "NUMERICAL_PRECISION_UNRESOLVED",
                "reason": "GLOBAL_COMPUTE_DEADLINE",
                "checks": checks,
                "selected_stakes_frozen": True,
                "selection_validation_streams_independent": True,
            }
        _, returns, sampling = physical_payoff_draws(
            recipe, opportunities, n, stream="validation", compiled=compiled
        )
        r = (retained + returns @ xs) / bank - 1
        check = selected_portfolio_precision(
            r,
            alpha=float(policy.alpha),
            lambda_=float(policy.lambda_),
            tau=float(policy.tau),
            delta=float(recipe["validation_delta"]) / 2,
            looks=5,
            return_bounds=(low, high),
            selection_stream=str(_seed(recipe["seed"], "selection")),
            validation_stream=str(_seed(recipe["seed"], "validation")),
        )
        checks.append({"n": n, "precision": check, "sampling": sampling})
        if (
            check["status"] == "VERIFIED_NUMERICAL"
            or n >= recipe["max_validation_draws"]
        ):
            break
        n = min(n * 2, recipe["max_validation_draws"])
    return {
        "status": check["status"],
        "checks": checks,
        "selected_stakes_frozen": True,
        "selection_validation_streams_independent": True,
        "utility_error_bound": check["utility_error_bound"],
        "tolerance": 0.001,
        "table_optimum_is_not_population_optimum": True,
    }
