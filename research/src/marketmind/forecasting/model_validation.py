"""Proper-law scoring and the chronological inner one-SE selector (v3 V1–V3).

Historical predictions contain immutable law recipes; outer targets never select
settings. Retrospective redesign is explicitly exploratory rather than held-out.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime
from math import ceil, isfinite, log, sqrt
from typing import Any, Mapping
from ..models import decimal, timestamp
from .contracts import SelectionReceipt, content_hash
from .model_families import (
    fit_empirical,
    fit_count,
    fit_dirichlet,
    fit_location_scale,
    law_from_recipe,
    law_recipe,
)
from .distributions import DiscreteDistribution


def probability_mass(law, actual, quantum=None):
    if isinstance(law, DiscreteDistribution):
        y = decimal(actual)
        return float(sum(w for v, w in zip(law.values, law.weights) if v == y))
    if hasattr(law, "pmf"):
        return float(law.pmf(actual))
    if quantum is None:
        raise ValueError("Discrete reported quantum required")
    y, q = decimal(actual), decimal(quantum)
    if q <= 0:
        raise ValueError("Positive reporting quantum required")
    return float(law.probability_between(y - q / 2, y + q / 2))


def proper_loss(law, actual, *, kind, reporting_quantum=None):
    y = float(decimal(actual))
    if kind == "LOG_MASS":
        if isinstance(law, DiscreteDistribution):
            mass = sum(
                (w for v, w in zip(law.values, law.weights) if v == decimal(actual)),
                decimal(0),
            )
            return float(-mass.ln()) if mass > 0 else float("inf")
        if (
            reporting_quantum is None
            and hasattr(law, "pmf")
            and hasattr(law, "log_probability_between")
        ):
            return -law.log_probability_between(decimal(actual), decimal(actual))
        if hasattr(law, "log_probability_between") and reporting_quantum is not None:
            q = decimal(reporting_quantum)
            return -law.log_probability_between(
                decimal(actual) - q / 2, decimal(actual) + q / 2
            )
        p = probability_mass(law, actual, reporting_quantum)
        return -log(p) if p > 0 else float("inf")
    if kind == "LOG_DENSITY":
        if not hasattr(law, "pdf"):
            raise ValueError("Law has no continuous density")
        density = law.pdf(y)
        return -log(density) if density > 0 else float("inf")
    if kind == "BRIER":
        if not isinstance(law, DiscreteDistribution):
            raise ValueError("Finite categories required")
        values = set(law.values)
        return sum(
            (
                float(sum(w for v, w in zip(law.values, law.weights) if v == value))
                - (value == decimal(actual))
            )
            ** 2
            for value in values
        )
    if kind in {"CRPS", "RPS"}:
        if isinstance(law, DiscreteDistribution):
            values = list(map(float, law.values))
            weights = list(map(float, law.weights))
            if kind == "CRPS":
                return sum(p * abs(x - y) for x, p in zip(values, weights)) - 0.5 * sum(
                    p * q * abs(x - z)
                    for x, p in zip(values, weights)
                    for z, q in zip(values, weights)
                )
            support = sorted(set(law.values))
            return sum(
                (float(law.cdf(k)) - (decimal(actual) <= k)) ** 2 for k in support[:-1]
            )
        if kind == "RPS":
            raise ValueError("RPS requires exact reported grid")
        from scipy.integrate import quad

        left, e1 = quad(lambda x: law.cdf(x) ** 2, float("-inf"), y, epsabs=1e-7)
        right, e2 = quad(lambda x: law.sf(x) ** 2, y, float("inf"), epsabs=1e-7)
        if e1 + e2 > 1e-6 * max(1, left + right):
            raise ValueError("CRPS numerical integration unresolved")
        return left + right
    raise ValueError("Unknown proper loss")


def interval_score(lower, upper, actual, alpha):
    lo, hi, y, a = map(float, map(decimal, (lower, upper, actual, alpha)))
    if lo > hi or not 0 < a < 1:
        raise ValueError("Invalid interval score")
    return hi - lo + (2 / a) * (lo - y) * (y < lo) + (2 / a) * (y - hi) * (y > hi)


def moving_block_samples(values, *, seed, horizon=1, replicates=1000, groups=None):
    import numpy as np

    a = np.asarray(values, dtype=float)
    if a.ndim != 1 or not len(a) or not np.all(np.isfinite(a)):
        raise ValueError("Finite nonempty losses required")
    n = len(a)
    length = min(n, max(horizon, ceil(n ** (1 / 3))))
    rng = np.random.Generator(np.random.PCG64(seed))
    group = tuple(groups) if groups is not None else tuple([0] * n)
    if len(group) != n:
        raise ValueError("Aligned source/regime groups required")
    starts = [i for i in range(n - length + 1) if len(set(group[i : i + length])) == 1]
    if not starts:
        # Never join a source discontinuity merely to attain nominal block length.
        runs = []
        start = 0
        for j in range(1, n + 1):
            if j == n or group[j] != group[start]:
                runs.append((start, j))
                start = j
        length = min(length, max(b - a for a, b in runs))
        starts = [
            i for i in range(n - length + 1) if len(set(group[i : i + length])) == 1
        ]
    draws = []
    for _ in range(replicates):
        indices = np.concatenate(
            [
                np.arange(s, s + length)
                for s in rng.choice(starts, size=ceil(n / length))
            ]
        )[:n]
        draws.append(float(a[indices].mean()))
    return np.asarray(draws), length


def one_se_select(losses, *, complexity_order, seed, horizon=1, groups=None):
    import numpy as np

    order = tuple(complexity_order)
    if set(order) != set(losses) or len(order) != len(set(order)):
        raise ValueError("Complete deterministic complexity order required")
    arrays = {k: np.asarray(v, dtype=float) for k, v in losses.items()}
    lengths = {len(v) for v in arrays.values()}
    if len(lengths) != 1 or next(iter(lengths)) < 12:
        raise ValueError("At least twelve common inner targets required")
    eligible = [k for k in order if np.all(np.isfinite(arrays[k]))]
    if not eligible:
        raise ValueError("No finite proper-loss candidate")
    best = min(eligible, key=lambda k: (float(arrays[k].mean()), order.index(k)))
    comparisons = {}
    retained = []
    for k in eligible:
        diff = arrays[k] - arrays[best]
        draws, block = moving_block_samples(
            diff, seed=seed, horizon=horizon, groups=groups
        )
        se = float(np.std(draws, ddof=1))
        mean = float(diff.mean())
        kept = mean <= se + 1e-14
        comparisons[k] = {
            "mean_loss": float(arrays[k].mean()),
            "paired_difference": mean,
            "paired_bootstrap_se": se,
            "block_length": block,
            "retained": kept,
        }
        if kept:
            retained.append(k)
    return next(k for k in order if k in retained), comparisons


@dataclass(frozen=True)
class ForecastCase:
    case_id: str
    origin: datetime
    target_available_at: datetime
    actual: str
    baseline: str = "0"
    features: tuple[float, ...] = ()
    scale_feature: float | None = None
    block_id: str = "default"
    availability_status: str = "KNOWN"
    vintage_evidence: str = "CURRENT_VINTAGE_PROXY"
    target_definition_hash: str | None = None
    resolver_id: str | None = None
    horizon_id: str | None = None
    target_vintage: str | None = None
    target_time: datetime | None = None

    def __post_init__(self):
        object.__setattr__(self, "origin", timestamp(self.origin))
        object.__setattr__(
            self, "target_available_at", timestamp(self.target_available_at)
        )
        decimal(self.actual)
        decimal(self.baseline)
        if self.target_available_at <= self.origin:
            raise ValueError("Forecast target must resolve after its origin")
        if self.availability_status not in {"KNOWN", "UNKNOWN"}:
            raise ValueError("Invalid availability status")
        if any(not isfinite(x) for x in self.features):
            raise ValueError("Invalid case feature")
        if self.scale_feature is not None and (
            not isfinite(self.scale_feature) or self.scale_feature <= 0
        ):
            raise ValueError("Positive prior-observable scale feature")
        if self.target_time is not None:
            object.__setattr__(self, "target_time", timestamp(self.target_time))
            if not self.origin < self.target_time <= self.target_available_at:
                raise ValueError("Target observation/availability clocks disagree")


@dataclass(frozen=True)
class RecipeSetting:
    model_id: str
    engine: str = "E"
    settings: Mapping[str, Any] = field(default_factory=dict)
    baseline: bool = True
    min_train: int = 2
    window: int | None = None
    feature_count: int = 0

    @property
    def complexity(self):
        return (
            not self.baseline,
            self.feature_count,
            self.settings.get("gamma", 0) != 0,
            self.settings.get("tau", 0.25),
            -(self.window or 10**12),
            -self.settings.get("bandwidth_factor", 0.25),
            self.settings.get("block_length", 1),
            self.model_id,
        )


def _predict(recipe, train, current, *, reporting_quantum, inner_origins):
    if recipe.window is not None:
        if len(train) < recipe.window:
            raise ValueError("Incomplete setting window")
        train = train[-recipe.window :]
    if len(train) < recipe.min_train:
        raise ValueError("Insufficient training cases")
    inputs = dict(recipe.settings)
    if recipe.engine in {"E", "L"}:
        responses = [decimal(c.actual) - decimal(c.baseline) for c in train]
        inputs.update(
            baseline=current.baseline,
            reporting_quantum=reporting_quantum,
            inner_origins=inner_origins,
        )
        if recipe.feature_count:
            inputs.update(
                center_features=[c.features[: recipe.feature_count] for c in train],
                current_features=current.features[: recipe.feature_count],
            )
        if inputs.pop("conditional_scale", False):
            if current.scale_feature is None or any(
                c.scale_feature is None for c in train
            ):
                raise ValueError("Missing prior-observable scale feature")
            inputs.update(
                scale_values=[c.scale_feature for c in train],
                current_scale=current.scale_feature,
            )
        if recipe.engine == "L" and any(
            v is not None for v in inputs.get("support", (None, None))
        ):
            inputs["training_levels"] = [c.actual for c in train]
        fit = {"E": fit_empirical, "L": fit_location_scale}[recipe.engine](
            responses, **inputs
        )
    elif recipe.engine == "D":
        fit = fit_dirichlet(
            [c.actual for c in train], inner_origins=inner_origins, **inputs
        )
    elif recipe.engine == "E2":
        fit = fit_count(
            [c.actual for c in train], inner_origins=inner_origins, **inputs
        )
    else:
        raise ValueError(
            "Nested path candidates require registered functional data runner"
        )
    return fit


def nested_evaluate(
    cases,
    recipes,
    *,
    primary_loss="LOG_DENSITY",
    reporting_quantum=0,
    horizon=1,
    seed=0,
    exploratory=False,
):
    """Whole-selector outer evaluation, with genuine earlier inner predictions.

    Recipe families/settings must be frozen before this call. Unknown timing is
    excluded. Nonfinite candidate losses cannot be silently mass-repaired.
    """
    import numpy as np

    cases = tuple(cases)
    recipes = tuple(recipes)
    if (
        not cases
        or not recipes
        or len({r.model_id for r in recipes}) != len(recipes)
        or len({c.case_id for c in cases}) != len(cases)
    ):
        raise ValueError("Unique nonempty cases/settings required")
    if any(b.origin <= a.origin for a, b in zip(cases, cases[1:])):
        raise ValueError("Chronological origins required")
    order = tuple(r.model_id for r in sorted(recipes, key=lambda r: r.complexity))
    byid = {r.model_id: r for r in recipes}
    baseline = next((r for r in recipes if r.baseline), None)
    if baseline is None:
        raise ValueError("Eligible simple baseline required")
    predictions = {r.model_id: {} for r in recipes}
    exclusions = {}
    outer = []
    # Each fixed-setting historical law is generated before exposing its own target.
    for current in cases:
        train = tuple(
            c
            for c in cases
            if c.origin < current.origin
            and c.target_available_at <= current.origin
            and c.availability_status == "KNOWN"
        )
        for recipe in recipes:
            try:
                fit = _predict(
                    recipe,
                    train,
                    current,
                    reporting_quantum=reporting_quantum,
                    inner_origins=12,
                )
                loss = proper_loss(
                    fit.law,
                    current.actual,
                    kind=primary_loss,
                    reporting_quantum=reporting_quantum or None,
                )
                predictions[recipe.model_id][current.case_id] = {
                    "law": law_recipe(fit.law),
                    "law_hash": content_hash(law_recipe(fit.law)),
                    "loss": loss,
                    "train_ids": [c.case_id for c in train],
                    "origin": current.origin.isoformat(),
                }
            except (ValueError, KeyError) as exc:
                exclusions[f"{current.case_id}:{recipe.model_id}"] = str(exc)
        # Select ONLY on earlier predictions whose targets are already resolved.
        common = [
            c
            for c in cases
            if c.origin < current.origin
            and c.target_available_at <= current.origin
            and c.availability_status == "KNOWN"
            and all(
                c.case_id in predictions[r.model_id]
                and isfinite(predictions[r.model_id][c.case_id]["loss"])
                for r in recipes
            )
        ][-40:]
        if len(common) < 12:
            continue
        lossmap = {
            r.model_id: [predictions[r.model_id][c.case_id]["loss"] for c in common]
            for r in recipes
        }
        selected, comparison = one_se_select(
            lossmap,
            complexity_order=order,
            seed=seed,
            horizon=horizon,
            groups=[c.block_id for c in common],
        )
        if current.case_id not in predictions[selected]:
            continue
        outer.append(
            {
                "case_id": current.case_id,
                "origin": current.origin.isoformat(),
                "selected": selected,
                "law_hash": predictions[selected][current.case_id]["law_hash"],
                "law": predictions[selected][current.case_id]["law"],
                "primary_loss": predictions[selected][current.case_id]["loss"],
                "inner_ids": [c.case_id for c in common],
                "comparison": comparison,
                "actual": current.actual,
            }
        )
    status = (
        "EXPLORATORY"
        if exploratory
        else ("NESTED_OUTER" if outer else "NO_ELIGIBLE_OUTER_FOLDS")
    )
    means = [row["primary_loss"] for row in outer]
    originals = all(
        c.vintage_evidence == "VERIFIED_ORIGINAL" and c.availability_status == "KNOWN"
        for c in cases
    )
    evidence = (
        "REALTIME_EVALUATED"
        if originals and outer and not exploratory
        else "SPARSE_PROVISIONAL"
        if originals
        else "CURRENT_VINTAGE_PROXY"
    )
    return {
        "selector_version": "one_se_block_v1",
        "preregistration_hash": content_hash(recipes),
        "primary_loss": primary_loss,
        "status": status,
        "evidence_class": evidence,
        "predictions": predictions,
        "outer": outer,
        "exclusions": exclusions,
        "outer_count": len(outer),
        "outer_mean_loss": float(np.mean(means)) if means else None,
        "comparative_support": "PRELIMINARY"
        if len(outer) // max(horizon, ceil(max(1, len(outer)) ** (1 / 3))) < 20
        else "AT_LEAST_20_BLOCKS_NOT_CALIBRATION",
        "complexity_order": order,
    }


def calibration_diagnostics(predictions, *, seed=0):
    """Intervals/PIT on immutable (law, actual, state) triples; atoms randomized."""
    import numpy as np

    rng = np.random.Generator(np.random.PCG64(seed))
    rows = []
    for law, actual, state in predictions:
        y = float(decimal(actual))
        F = float(law.cdf(actual))
        mass = (
            probability_mass(law, actual)
            if isinstance(law, DiscreteDistribution) or hasattr(law, "pmf")
            else law.atom_mass(actual)
        )
        pit = F - mass + float(rng.uniform()) * mass
        intervals = {}
        for level in (0.5, 0.8, 0.9):
            lo, hi = law.quantile((1 - level) / 2), law.quantile((1 + level) / 2)
            intervals[str(level)] = {
                "covered": float(lo) <= y <= float(hi),
                "score": interval_score(lo, hi, y, 1 - level),
            }
        rows.append(
            {
                "pit": pit,
                "interval_pit": [F - mass, F],
                "intervals": intervals,
                "state": state,
            }
        )
    groups = {}
    for state in sorted({r["state"] for r in rows}):
        selected = [r for r in rows if r["state"] == state]
        groups[state] = {
            "n": len(selected),
            "calibration_claim_eligible": len(selected) >= 20,
            "coverage90": sum(r["intervals"]["0.9"]["covered"] for r in selected)
            / len(selected),
        }
    return {
        "rows": rows,
        "groups": groups,
        "seed": seed,
        "claim": "DIAGNOSTICS_NOT_CALIBRATION_CERTIFICATION",
    }


def select_current(
    cases,
    recipes,
    *,
    current_origin,
    current_baseline="0",
    current_features=(),
    current_scale_feature=None,
    primary_loss="LOG_DENSITY",
    reporting_quantum=0,
    horizon=1,
    seed=0,
    exploratory=False,
):
    """Fit today's law using the frozen earlier one-SE procedure, never outer scores.

    Only resolved cases available at current_origin can enter either selection or
    fitting. A short inner history uses the predeclared sparse baseline settings.
    """
    from dataclasses import replace

    cases = tuple(cases)
    recipes = tuple(recipes)
    origin = timestamp(current_origin)
    train = tuple(
        c
        for c in cases
        if c.origin < origin
        and c.target_available_at <= origin
        and c.availability_status == "KNOWN"
    )
    if not train:
        raise ValueError("NO_ELIGIBLE_CURRENT_TRAINING_ROWS")
    evaluation = nested_evaluate(
        train,
        recipes,
        primary_loss=primary_loss,
        reporting_quantum=reporting_quantum,
        horizon=horizon,
        seed=seed,
        exploratory=exploratory,
    )
    predictions = evaluation["predictions"]
    order = evaluation["complexity_order"]
    common = [
        c
        for c in train
        if all(
            c.case_id in predictions[r.model_id]
            and isfinite(predictions[r.model_id][c.case_id]["loss"])
            for r in recipes
        )
    ][-40:]
    comparison = {}
    fallback = len(common) < 12
    if not fallback:
        selected, comparison = one_se_select(
            {
                r.model_id: [predictions[r.model_id][c.case_id]["loss"] for c in common]
                for r in recipes
            },
            complexity_order=order,
            seed=seed,
            horizon=horizon,
            groups=[c.block_id for c in common],
        )
        recipe = next(r for r in recipes if r.model_id == selected)
    else:
        baselines = [
            r
            for r in recipes
            if r.baseline and (r.window is None or r.window <= len(train))
        ]
        if not baselines:
            raise ValueError("NO_ELIGIBLE_SPARSE_BASELINE")
        recipe = min(baselines, key=lambda r: (-(r.window or len(train)), r.complexity))
        settings = dict(recipe.settings)
        if recipe.engine in {"E", "E2"}:
            settings["bandwidth_factor"] = 0.25
        if recipe.engine == "E":
            settings["gamma"] = 0
            settings.pop("conditional_scale", None)
        if recipe.engine == "L":
            settings["tau"] = 0.25
            settings.pop("conditional_scale", None)
        if recipe.engine == "D":
            settings["alpha0"] = 1
        recipe = replace(recipe, settings=settings, feature_count=0)
        selected = recipe.model_id
    current = ForecastCase(
        "__CURRENT__",
        origin,
        origin + __import__("datetime").timedelta(seconds=1),
        "0",
        str(current_baseline),
        tuple(current_features),
        current_scale_feature,
    )
    fit = _predict(
        recipe,
        train,
        current,
        reporting_quantum=reporting_quantum,
        inner_origins=0 if fallback else 12,
    )
    receipt = SelectionReceipt(
        content_hash(recipes),
        origin,
        tuple(c.case_id for c in common),
        tuple(r["case_id"] for r in evaluation["outer"]),
        evaluation["exclusions"],
        primary_loss,
        tuple(order),
        "one_se_block_v1",
        selected,
        {
            "inner_comparison": comparison,
            "fallback_sparse": fallback,
            "training_ids": [c.case_id for c in train],
            "chosen_setting": dict(recipe.settings),
            "outer_count": len(evaluation["outer"]),
        },
        "EXPLORATORY" if exploratory else evaluation["status"],
    )
    return fit, receipt, evaluation


def validation_summaries(evaluation, cases, *, seed=0, horizon=1):
    """Actual PIT/interval and paired proper-loss summaries on common outer rows."""
    import numpy as np

    cases = {c.case_id: c for c in cases}
    outer = evaluation.get("outer", [])
    if not outer:
        return {
            "status": "NO_ELIGIBLE_OUTER_FOLDS",
            "calibration": None,
            "paired_baseline": None,
            "n": 0,
        }
    triples = []
    for row in outer:
        case = cases[row["case_id"]]
        v = case.scale_feature
        state = (
            "LAG_VOL_UNKNOWN"
            if v is None
            else "LAG_VOL_LOW"
            if v < 0.8
            else "LAG_VOL_HIGH"
            if v > 1.2
            else "LAG_VOL_MIDDLE"
        )
        triples.append((law_from_recipe(row["law"]), row["actual"], state))
    calibration = calibration_diagnostics(triples, seed=seed)
    baseline = evaluation["complexity_order"][0]
    predictions = evaluation["predictions"][baseline]
    paired = [
        r
        for r in outer
        if r["case_id"] in predictions and isfinite(predictions[r["case_id"]]["loss"])
    ]
    if paired:
        differences = [
            float(r["primary_loss"]) - float(predictions[r["case_id"]]["loss"])
            for r in paired
        ]
        draws, block = moving_block_samples(
            differences,
            seed=seed,
            horizon=horizon,
            groups=[cases[r["case_id"]].block_id for r in paired],
        )
        comparison = {
            "baseline_id": baseline,
            "same_row_ids": [r["case_id"] for r in paired],
            "mean_selected_minus_baseline": float(np.mean(differences)),
            "block_bootstrap_interval_5_95": np.quantile(draws, [0.05, 0.95]).tolist(),
            "block_bootstrap_se": float(np.std(draws, ddof=1)),
            "block_length": block,
            "assessment_block_count": len(paired) // block,
            "n": len(paired),
            "claim": "PRELIMINARY"
            if len(paired) // block < 20
            else "COMPARATIVE_EVIDENCE_NOT_CALIBRATION",
        }
    else:
        comparison = None
    return {
        "status": evaluation["status"],
        "calibration": calibration,
        "paired_baseline": comparison,
        "n": len(outer),
    }


def point_baseline_evaluation(cases, *, cutoff):
    """Last/mean/median baselines on actual target levels, never residual arrays."""
    from statistics import median
    from .backtesting import error_metrics

    cases = tuple(cases)
    cutoff = timestamp(cutoff)
    if len({c.case_id for c in cases}) != len(cases):
        raise ValueError("Duplicate baseline case identity")
    group = lambda c: (
        c.target_definition_hash,
        c.resolver_id,
        c.horizon_id,
        c.target_vintage,
    )
    keys = [(group(c), c.origin, c.target_time or c.target_available_at) for c in cases]
    if len(set(keys)) != len(keys):
        raise ValueError("Duplicate target/source/horizon/origin baseline case")
    rows = []
    predictions = {key: [] for key in ("last", "mean", "median")}
    actuals = []
    for case in cases:
        if case.target_available_at > cutoff or case.availability_status != "KNOWN":
            continue
        train = sorted(
            (
                c
                for c in cases
                if c.origin < case.origin
                and c.target_available_at <= case.origin
                and c.availability_status == "KNOWN"
                and group(c) == group(case)
            ),
            key=lambda c: (c.target_available_at, c.origin, c.case_id),
        )
        if not train:
            continue
        levels = [decimal(c.actual) for c in train]
        values = {
            "last": levels[-1],
            "mean": sum(levels, decimal(0)) / len(levels),
            "median": median(levels),
        }
        rows.append(
            {
                "case_id": case.case_id,
                "origin": case.origin.isoformat(),
                "target_time": None
                if case.target_time is None
                else case.target_time.isoformat(),
                "actual": str(decimal(case.actual)),
                "train_ids": [c.case_id for c in train],
                "target_source_horizon_key": group(case),
                "predictions": {k: str(v) for k, v in values.items()},
            }
        )
        actuals.append(case.actual)
        for key in predictions:
            predictions[key].append(values[key])
    metrics = (
        {key: error_metrics(actuals, values) for key, values in predictions.items()}
        if rows
        else {}
    )
    return {
        "status": "EXECUTED_LEVEL_BASELINES"
        if rows
        else "NO_ELIGIBLE_LEVEL_BASELINE_FOLDS",
        "rows": rows,
        "metrics": metrics,
        "n": len(rows),
        "prediction_space": "ACTUAL_TARGET_LEVEL",
        "response_errors_not_used_as_levels": True,
        "target_source_horizon_verified": bool(rows)
        and all(
            all(v is not None for v in r["target_source_horizon_key"]) for r in rows
        ),
        "predictive_skill_claimed": False,
    }
