"""Executable E/L/D/P recipes from design v3; no contest fields enter fitting.

Analytic laws retain complete support. Finite display tables never replace them.
NumPy/SciPy imports are lazy so core imports remain analysis-dependency free.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from decimal import Decimal
from itertools import product
from math import ceil, exp, floor, isfinite, log, sqrt
from typing import Any
from ..models import decimal
from .contracts import content_hash
from .distributions import DiscreteDistribution


def _array(values):
    import numpy as np

    values = tuple(values)
    if any(isinstance(v, bool) for v in values):
        raise ValueError("Boolean is not scientific numeric data")
    result = np.asarray([float(decimal(v)) for v in values], dtype=float)
    if not len(result) or not np.all(np.isfinite(result)):
        raise ValueError("Finite nonempty response data required")
    return result


def _reject_boolean_data(values):
    import numpy as np

    if any(
        isinstance(v, (bool, np.bool_)) for v in np.asarray(values, dtype=object).flat
    ):
        raise ValueError("Boolean is not scientific numeric data")


def reference_scale(responses, *, reporting_quantum=0, floor_scale=1e-6, count=False):
    import numpy as np

    a = _array(responses)
    q, f = float(decimal(reporting_quantum)), float(decimal(floor_scale))
    if q < 0 or f <= 0:
        raise ValueError("Invalid reporting quantum/numerical floor")
    if count:
        q = max(1, q)
    if len(set(a)) < 2:
        if q == 0:
            raise ValueError("NEEDS_PRIOR_SCALE")
        return max(q, f)
    return max(
        1.4826 * float(np.median(abs(a - np.median(a)))),
        0.1 * float(np.std(a, ddof=1)),
        q,
        f,
    )


@dataclass(frozen=True)
class StudentMixtureLaw:
    locations: tuple[float, ...]
    scales: tuple[float, ...]
    dfs: tuple[float, ...]
    weights: tuple[float, ...]
    support: tuple[float | None, float | None] = (None, None)
    support_mode: str = "CONDITION"
    transform: str = "IDENTITY"
    recipe: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        if any(decimal(w) > 0 and float(decimal(w)) == 0 for w in self.weights):
            raise ValueError("Positive Student mixture weight underflow")
        vectors = [
            tuple(float(decimal(x)) for x in v)
            for v in (self.locations, self.scales, self.dfs, self.weights)
        ]
        n = len(vectors[0])
        if not n or any(len(v) != n for v in vectors):
            raise ValueError("Matching mixture vectors required")
        if (
            any(v <= 0 for v in vectors[1] + vectors[2])
            or any(w < 0 for w in vectors[3])
            or abs(sum(vectors[3]) - 1) > 1e-12
        ):
            raise ValueError("Invalid Student mixture")
        for name, v in zip(("locations", "scales", "dfs", "weights"), vectors):
            object.__setattr__(self, name, v)
        if self.support_mode not in {"CONDITION", "CENSOR", "NONE"}:
            raise ValueError("Unknown support operation")
        if self.transform not in {"IDENTITY", "LOGIT"}:
            raise ValueError(
                "Unsupported transform; log-t has infinite positive moments"
            )
        lo, hi = self.support
        if lo is not None:
            lo = float(decimal(lo))
        if hi is not None:
            hi = float(decimal(hi))
        if lo is not None and hi is not None and lo >= hi:
            raise ValueError("Invalid support")
        object.__setattr__(self, "support", (lo, hi))
        if self.transform == "LOGIT" and (lo is None or hi is None):
            raise ValueError("Logit needs bounded support")
        if self.retained_mass <= 0:
            raise ValueError("Empty supported law")

    def _base(self, x, kind):
        from scipy.stats import t

        return sum(
            w * float(getattr(t, kind)(x, df, loc=mu, scale=s))
            for mu, s, df, w in zip(self.locations, self.scales, self.dfs, self.weights)
        )

    def _base_interval(self, lo, hi):
        # Stable survival arithmetic on a right tail; never 1-cdf.
        if lo >= max(self.locations):
            return max(0.0, self._base(lo, "sf") - self._base(hi, "sf"))
        return max(0.0, self._base(hi, "cdf") - self._base(lo, "cdf"))

    @property
    def retained_mass(self):
        if self.transform != "IDENTITY" or self.support_mode != "CONDITION":
            return 1.0
        lo, hi = self.support
        return self._base_interval(
            float("-inf") if lo is None else lo, float("inf") if hi is None else hi
        )

    @property
    def removed_mass(self):
        return max(0.0, 1 - self.retained_mass)

    @property
    def support_review_required(self):
        if self.support_mode == "CENSOR":
            lo, hi = self.support
            return (
                (self._base(lo, "cdf") if lo is not None else 0)
                + (self._base(hi, "sf") if hi is not None else 0)
            ) > 0.01
        return self.removed_mass > 0.05

    def _latent_x(self, x):
        lo, hi = self.support
        return log((x - lo) / (hi - x)) if self.transform == "LOGIT" else x

    def cdf(self, value):
        x = float(decimal(value))
        lo, hi = self.support
        if lo is not None and x < lo:
            return 0.0
        if hi is not None and x >= hi:
            return 1.0
        if self.transform == "LOGIT":
            if x <= lo:
                return 0.0
            return self._base(self._latent_x(x), "cdf")
        if self.support_mode == "CONDITION":
            if lo is not None and x <= lo:
                return 0.0
            return (
                self._base_interval(float("-inf") if lo is None else lo, x)
                / self.retained_mass
            )
        return self._base(x, "cdf")

    def sf(self, value):
        x = float(decimal(value))
        lo, hi = self.support
        if lo is not None and x < lo:
            return 1.0
        if hi is not None and x >= hi:
            return 0.0
        if self.transform == "LOGIT":
            if x <= lo:
                return 1.0
            return self._base(self._latent_x(x), "sf")
        if self.support_mode == "CONDITION":
            if lo is not None and x <= lo:
                return 1.0
            return (
                self._base_interval(x, float("inf") if hi is None else hi)
                / self.retained_mass
            )
        return self._base(x, "sf")

    def atom_mass(self, value):
        if self.transform != "IDENTITY" or self.support_mode != "CENSOR":
            return 0.0
        x = float(decimal(value))
        lo, hi = self.support
        if lo is not None and x == lo:
            return self._base(lo, "cdf")
        if hi is not None and x == hi:
            return self._base(hi, "sf")
        return 0.0

    def probability_between(self, lower, upper, *, inclusive=True):
        lo, hi = float(decimal(lower)), float(decimal(upper))
        if lo > hi:
            raise ValueError("Reversed interval")
        # For endpoint atoms, cdf(lo-) = cdf(lo)-atom(lo).
        result = (
            self.sf(lo) - self.sf(hi)
            if lo >= max(self.locations)
            else self.cdf(hi) - self.cdf(lo)
        )
        if inclusive:
            result += self.atom_mass(lo)
        else:
            result -= self.atom_mass(hi)
        return max(0.0, min(1.0, result))

    def pdf(self, value):
        x = float(decimal(value))
        lo, hi = self.support
        if (lo is not None and x <= lo) or (hi is not None and x >= hi):
            return 0.0
        z = self._latent_x(x)
        jac = (hi - lo) / ((x - lo) * (hi - x)) if self.transform == "LOGIT" else 1.0
        return self._base(z, "pdf") * jac / self.retained_mass

    def log_probability_between(self, lower, upper):
        from scipy.special import logsumexp
        from scipy.stats import t

        lo, hi = float(decimal(lower)), float(decimal(upper))
        if self.support_mode == "CENSOR":
            probability = self.probability_between(lower, upper)
            if probability > 0:
                return log(probability)
        boundlo, boundhi = self.support
        if boundlo is not None:
            lo = max(lo, boundlo)
        if boundhi is not None:
            hi = min(hi, boundhi)
        if lo > hi:
            return float("-inf")
        if self.transform == "LOGIT":
            lo = float("-inf") if lo <= boundlo else self._latent_x(lo)
            hi = float("inf") if hi >= boundhi else self._latent_x(hi)
        terms = []
        for mu, s, df, w in zip(self.locations, self.scales, self.dfs, self.weights):
            if w == 0:
                continue
            if lo >= mu:
                a, b = (
                    float(t.logsf(lo, df, loc=mu, scale=s)),
                    float(t.logsf(hi, df, loc=mu, scale=s)),
                )
            else:
                a, b = (
                    float(t.logcdf(hi, df, loc=mu, scale=s)),
                    float(t.logcdf(lo, df, loc=mu, scale=s)),
                )
            if a == b:
                continue
            terms.append(log(w) + a + log(-__import__("math").expm1(b - a)))
        return (
            float(logsumexp(terms)) - log(self.retained_mass)
            if terms
            else float("-inf")
        )

    def quantile(self, probability):
        from scipy.optimize import brentq

        p = float(decimal(probability))
        lo, hi = self.support
        if not 0 <= p <= 1:
            raise ValueError("Probability outside [0,1]")
        if p == 0:
            return float("-inf") if lo is None else lo
        if p == 1:
            return float("inf") if hi is None else hi
        left = lo if lo is not None else min(self.locations) - max(self.scales)
        right = hi if hi is not None else max(self.locations) + max(self.scales)
        step = max(self.scales)
        while self.cdf(left) > p:
            step *= 2
            left -= step
        step = max(self.scales)
        while self.cdf(right) < p:
            step *= 2
            right += step
        if self.atom_mass(left) and p <= self.cdf(left):
            return left
        return float(brentq(lambda x: self.cdf(x) - p, left, right, xtol=1e-12))

    def moments(self):
        if self.transform == "IDENTITY" and self.support == (None, None):
            if any(df <= 2 for df in self.dfs):
                raise ValueError("Undefined finite variance")
            mean = sum(w * m for w, m in zip(self.weights, self.locations))
            var = sum(
                w * (df * s * s / (df - 2) + (m - mean) ** 2)
                for w, m, s, df in zip(
                    self.weights, self.locations, self.scales, self.dfs
                )
            )
            return mean, var
        from scipy.integrate import quad

        # Bounded/logit and supported t laws have finite moments; report quadrature error.
        a, b = self.support
        a = float("-inf") if a is None else a
        b = float("inf") if b is None else b
        mean, err = quad(lambda x: x * self.pdf(x), a, b, epsabs=1e-9)
        second, err2 = quad(lambda x: x * x * self.pdf(x), a, b, epsabs=1e-8)
        if self.support_mode == "CENSOR":
            for v in self.support:
                if v is not None:
                    mean += v * self.atom_mass(v)
                    second += v * v * self.atom_mass(v)
        if max(err, err2) > 1e-7 * max(1, abs(second)):
            raise ValueError("MOMENT_QUADRATURE_UNRESOLVED")
        return mean, second - mean * mean

    def to_recipe(self):
        return {
            "kind": "student_mixture_v1",
            "locations": list(self.locations),
            "scales": list(self.scales),
            "dfs": list(self.dfs),
            "weights": list(self.weights),
            "support": list(self.support),
            "support_mode": self.support_mode,
            "transform": self.transform,
            "recipe": self.recipe,
        }

    @property
    def law_hash(self):
        return content_hash(self.to_recipe())


@dataclass(frozen=True)
class CountKernelLaw:
    centers: tuple[int, ...]
    scale: float
    weights: tuple[float, ...]
    upper: int | None = None

    def __post_init__(self):
        # Scientific JSON decimals are strings. Validate before converting to the
        # numerical kernel, including positive mass lost to float underflow.
        scale = decimal(self.scale)
        raw_weights = tuple(decimal(w) for w in self.weights)
        if any(w > 0 and float(w) == 0 for w in raw_weights):
            raise ValueError("Positive count-kernel weight underflow")
        object.__setattr__(self, "scale", float(scale))
        object.__setattr__(self, "weights", tuple(float(w) for w in raw_weights))
        if not self.centers or any(type(c) is not int or c < 0 for c in self.centers):
            raise ValueError("Nonnegative integer counts required")
        if (
            len(self.weights) != len(self.centers)
            or any(not isfinite(w) or w < 0 for w in self.weights)
            or abs(sum(self.weights) - 1) > 1e-12
            or not isfinite(self.scale)
            or self.scale <= 0
        ):
            raise ValueError("Invalid count kernel")
        if self.upper is not None and (
            type(self.upper) is not int or self.upper < max(self.centers)
        ):
            raise ValueError("Invalid finite upper count")

    @property
    def rho(self):
        return exp(-1 / self.scale)

    def _normalizer(self, c):
        r = self.rho
        z = 1 - r ** (c + 1) / (1 + r)
        if self.upper is not None:
            z -= r ** (self.upper - c + 1) / (1 + r)
        return z

    def pmf(self, k):
        v = decimal(k)
        if (
            v != v.to_integral_value()
            or v < 0
            or (self.upper is not None and v > self.upper)
        ):
            return 0.0
        k = int(v)
        r = self.rho
        return sum(
            w * (1 - r) / (1 + r) * r ** abs(k - c) / self._normalizer(c)
            for c, w in zip(self.centers, self.weights)
        )

    def sf(self, k):
        k = floor(float(decimal(k)))
        if k < 0:
            return 1.0
        if self.upper is not None and k >= self.upper:
            return 0.0
        r = self.rho
        result = 0.0
        for c, w in zip(self.centers, self.weights):
            # All-integer upper tail, then subtract the finite excluded tail.
            tail = r ** (k + 1 - c) / (1 + r) if k >= c else 1 - r ** (c - k) / (1 + r)
            if self.upper is not None:
                tail -= r ** (self.upper - c + 1) / (1 + r)
            result += w * tail / self._normalizer(c)
        return max(0.0, result)

    def logpmf(self, k):
        from scipy.special import logsumexp

        v = decimal(k)
        if (
            v != v.to_integral_value()
            or v < 0
            or (self.upper is not None and v > self.upper)
        ):
            return float("-inf")
        return float(
            logsumexp(
                [
                    log(w)
                    + log(1 - self.rho)
                    - log(1 + self.rho)
                    - abs(int(v) - c) / self.scale
                    - log(self._normalizer(c))
                    for c, w in zip(self.centers, self.weights)
                    if w > 0
                ]
            )
        )

    def logsf(self, k):
        from scipy.special import logsumexp

        k = floor(float(decimal(k)))
        if k < 0:
            return 0.0
        if self.upper is not None and k >= self.upper:
            return float("-inf")
        terms = []
        for c, w in zip(self.centers, self.weights):
            if not w:
                continue
            if k >= c:
                tail = -(k + 1 - c) / self.scale - log(1 + self.rho)
            else:
                tail = __import__("math").log1p(
                    -exp(-(c - k) / self.scale) / (1 + self.rho)
                )
            if self.upper is not None:
                excluded = -(self.upper - c + 1) / self.scale - log(1 + self.rho)
                tail += log(-__import__("math").expm1(excluded - tail))
            terms.append(log(w) + tail - log(self._normalizer(c)))
        return float(logsumexp(terms))

    def cdf(self, k):
        return 1 - self.sf(k)

    def log_probability_between(self, lower, upper):
        from scipy.special import logsumexp
        from decimal import ROUND_CEILING, ROUND_FLOOR

        lo = max(0, int(decimal(lower).to_integral_value(rounding=ROUND_CEILING)))
        hi = (
            None
            if upper is None
            else int(decimal(upper).to_integral_value(rounding=ROUND_FLOOR))
        )
        if self.upper is not None:
            hi = self.upper if hi is None else min(hi, self.upper)
        if hi is not None and lo > hi:
            return float("-inf")
        terms = []
        lr = -1 / self.scale

        def segment(left, right, center):
            if right is None:
                return (
                    (left - center) * lr
                    - log(1 + self.rho)
                    - log(self._normalizer(center))
                )
            distance = left - center if left >= center else center - right
            return (
                distance * lr
                + log(-__import__("math").expm1((right - left + 1) * lr))
                - log(1 + self.rho)
                - log(self._normalizer(center))
            )

        for center, weight in zip(self.centers, self.weights):
            if not weight:
                continue
            if lo < center and (hi is None or center < hi):
                mass = float(
                    logsumexp(
                        [segment(lo, center, center), segment(center + 1, hi, center)]
                    )
                )
            else:
                mass = segment(lo, hi, center)
            terms.append(log(weight) + mass)
        return float(logsumexp(terms))

    def decimal_probability_between(
        self,
        lower,
        upper,
        *,
        inclusive=True,
        lower_inclusive=None,
        upper_inclusive=None,
    ):
        """Scoring-only stable mass; ordinary simulation methods retain float APIs."""
        from decimal import ROUND_CEILING, ROUND_FLOOR, localcontext

        lo = decimal(lower)
        hi = None if upper is None else decimal(upper)
        if hi is not None and lo > hi:
            raise ValueError("Reversed interval")
        left = lo.to_integral_value(rounding=ROUND_CEILING)
        right = None if hi is None else hi.to_integral_value(rounding=ROUND_FLOOR)
        if (
            not (inclusive if lower_inclusive is None else lower_inclusive)
            and left == lo
        ):
            left += 1
        if (
            right is not None
            and not (inclusive if upper_inclusive is None else upper_inclusive)
            and right == hi
        ):
            right -= 1
        if (
            right is not None
            and (right < left or right < 0)
            or self.upper is not None
            and left > self.upper
        ):
            return Decimal(0)
        lp = self.log_probability_between(left, right)
        if not isfinite(lp):
            raise ValueError("POSITIVE_COUNT_INTERVAL_PRECISION_UNRESOLVED")
        with localcontext() as ctx:
            ctx.prec = 60
            value = Decimal(str(lp)).exp()
        if value == 0:
            raise ValueError("POSITIVE_COUNT_INTERVAL_PRECISION_UNRESOLVED")
        return min(Decimal(1), value)

    def decimal_cdf(self, value):
        return self.decimal_probability_between(0, value)

    def decimal_sf(self, value):
        return self.decimal_probability_between(value, None, lower_inclusive=False)

    def decimal_atom_mass(self, value):
        number = decimal(value)
        if number != number.to_integral_value():
            return Decimal(0)
        return self.decimal_probability_between(number, number)

    def probability_between(self, lower, upper, *, inclusive=True):
        lo, hi = float(decimal(lower)), float(decimal(upper))
        if lo > hi:
            raise ValueError("Reversed interval")
        left = ceil(lo) if inclusive else floor(lo) + 1
        right = floor(hi) if inclusive else ceil(hi) - 1
        return max(0.0, self.sf(left - 1) - self.sf(right)) if right >= left else 0.0

    def quantile(self, p):
        p = float(decimal(p))
        if not 0 <= p <= 1:
            raise ValueError("Invalid probability")
        if p == 1:
            return self.upper if self.upper is not None else float("inf")
        lo, hi = 0, max(self.centers) + 1
        while self.cdf(hi) < p:
            hi *= 2
        while lo < hi:
            mid = (lo + hi) // 2
            if self.cdf(mid) >= p:
                hi = mid
            else:
                lo = mid + 1
        return lo

    def to_recipe(self):
        return {
            "kind": "count_kernel_v1",
            "centers": list(self.centers),
            "scale": self.scale,
            "weights": list(self.weights),
            "upper": self.upper,
        }

    @property
    def law_hash(self):
        return content_hash(self.to_recipe())


@dataclass(frozen=True)
class FitResult:
    engine: str
    law: Any
    parameters: dict[str, Any]
    diagnostics: dict[str, Any]
    evidence_class: str
    parameter_basis: tuple[dict[str, Any], ...] = ()

    @property
    def fit_hash(self):
        return content_hash(
            {
                "engine": self.engine,
                "law": law_recipe(self.law),
                "parameters": self.parameters,
                "diagnostics": self.diagnostics,
                "evidence_class": self.evidence_class,
                "parameter_basis": self.parameter_basis,
            }
        )


def law_recipe(law):
    if isinstance(law, DiscreteDistribution):
        return {
            "kind": "finite_v1",
            "values": [str(x) for x in law.values],
            "weights": [str(x) for x in law.weights],
        }
    return law.to_recipe()


def fit_empirical(
    responses,
    *,
    baseline=0,
    reporting_quantum=0,
    bandwidth_factor=0.25,
    scale_values=None,
    current_scale=1,
    gamma=0,
    support=(None, None),
    floor_scale=1e-6,
    inner_origins=0,
    window=None,
):
    import numpy as np

    if isinstance(gamma, bool) or isinstance(inner_origins, bool):
        raise ValueError("Boolean model setting")
    a = _array(responses)
    raw_n = len(a)
    if window is not None:
        if type(window) is not int or window > len(a) or window < 1:
            raise ValueError("Incomplete fit window")
        a = a[-window:]
    if gamma not in {0, 0.5, 1} or bandwidth_factor not in {0.1, 0.25, 0.5}:
        raise ValueError("Unregistered empirical setting")
    if inner_origins < 12 and (bandwidth_factor != 0.25 or gamma != 0):
        raise ValueError("Insufficient inner history for E tuning")
    v = np.ones(len(a)) if scale_values is None else _array(scale_values)[-len(a) :]
    if len(v) != len(a) or np.any(v <= 0) or float(current_scale) <= 0:
        raise ValueError("Positive aligned scale features required")
    standardized = a / v**gamma
    s = reference_scale(
        standardized, reporting_quantum=reporting_quantum, floor_scale=floor_scale
    )
    current = float(decimal(current_scale)) ** gamma
    h = bandwidth_factor * s * current
    centers = float(decimal(baseline)) + current * standardized
    law = StudentMixtureLaw(
        tuple(centers),
        tuple([h] * len(a)),
        tuple([5.0] * len(a)),
        tuple([1 / len(a)] * len(a)),
        support,
    )
    parameters = {
        "baseline": str(decimal(baseline)),
        "s_ref": s,
        "bandwidth_factor": bandwidth_factor,
        "bandwidth": h,
        "gamma": gamma,
        "window": len(a),
        "df": 5,
        "s_floor": floor_scale,
        "centers": list(law.locations),
        "weights": list(law.weights),
        "support": list(support),
        "support_conditioning": "WHOLE_MIXTURE",
    }
    return FitResult(
        "E",
        law,
        parameters,
        {
            "raw_n": raw_n,
            "usable_n": len(a),
            "effective_n": len(a),
            "removed_support_mass": law.removed_mass,
            "support_review_required": law.support_review_required,
            "degenerate_history": len(set(a)) < 2,
        },
        "SPARSE_PROVISIONAL"
        if inner_origins < 12 or len(a) < 8
        else "CURRENT_VINTAGE_PROXY",
    )


def fit_count(counts, *, bandwidth_factor=0.25, inner_origins=0, upper=None):
    a = _array(counts)
    if any(x < 0 or x != int(x) for x in a):
        raise ValueError("Integer counts required")
    if bandwidth_factor not in {0.1, 0.25, 0.5} or (
        inner_origins < 12 and bandwidth_factor != 0.25
    ):
        raise ValueError("Unregistered/untuned count setting")
    s = reference_scale(a, reporting_quantum=1, count=True)
    h = max(1.0, bandwidth_factor * s)
    law = CountKernelLaw(tuple(map(int, a)), h, tuple([1 / len(a)] * len(a)), upper)
    return FitResult(
        "E2",
        law,
        {
            "s_ref": s,
            "bandwidth": h,
            "bandwidth_factor": bandwidth_factor,
            "centers": list(law.centers),
            "weights": list(law.weights),
            "upper": upper,
            "kernel_rule": "DISCRETE_LAPLACE_NONNEGATIVE_V1",
        },
        {"usable_n": len(a), "infinite_support": upper is None},
        "SPARSE_PROVISIONAL" if inner_origins < 12 else "CURRENT_VINTAGE_PROXY",
    )


def fit_dirichlet(observations, *, support, alpha0=1, prior=None, inner_origins=0):
    if isinstance(alpha0, bool) or isinstance(inner_origins, bool):
        raise ValueError("Boolean prior/tuning count")
    support = tuple(decimal(x) for x in support)
    obs = tuple(decimal(x) for x in observations)
    if (
        not support
        or len(set(support)) != len(support)
        or any(x not in support for x in obs)
    ):
        raise ValueError("Exact declared categorical support required")
    if alpha0 not in {1, 5} or (inner_origins < 12 and alpha0 != 1):
        raise ValueError("Unregistered/untuned Dirichlet concentration")
    q = (
        tuple(decimal(x) for x in prior)
        if prior is not None
        else tuple(Decimal(1) / len(support) for _ in support)
    )
    if (
        len(q) != len(support)
        or any(x <= 0 for x in q)
        or abs(sum(q) - 1) > Decimal("1e-12")
    ):
        raise ValueError("Positive full-support prior required")
    posterior = tuple(
        Decimal(obs.count(x)) + Decimal(alpha0) * qj for x, qj in zip(support, q)
    )
    law = DiscreteDistribution.from_weights(support, posterior, normalize=True)
    return FitResult(
        "D",
        law,
        {
            "alpha0": alpha0,
            "prior": list(map(str, q)),
            "posterior": list(map(str, posterior)),
            "category_support": list(map(str, support)),
        },
        {
            "usable_n": len(obs),
            "unseen_categories": list(map(str, [x for x in support if x not in obs])),
        },
        "SPARSE_PROVISIONAL" if len(obs) < 8 else "CURRENT_VINTAGE_PROXY",
    )


def fit_location_scale(
    responses,
    *,
    center_features=None,
    current_features=None,
    scale_values=None,
    current_scale=1,
    baseline=0,
    reporting_quantum=0,
    tau=0.25,
    inner_origins=0,
    support=(None, None),
    transform="IDENTITY",
    reporting_values=None,
    training_levels=None,
    floor_scale=1e-6,
):
    import numpy as np
    from scipy.linalg import cho_factor, cho_solve
    from scipy.special import gammaln, logsumexp

    if isinstance(tau, bool) or isinstance(inner_origins, bool):
        raise ValueError("Boolean prior/tuning count")
    a = _array(responses)
    n = len(a)
    support = tuple(None if v is None else float(decimal(v)) for v in support)
    if transform not in {"IDENTITY", "LOGIT"}:
        raise ValueError("Positive log-t transform has infinite moments")
    if center_features is not None:
        _reject_boolean_data(center_features)
    if current_features is not None:
        _reject_boolean_data(current_features)
    f = (
        np.empty((n, 0))
        if center_features is None
        else np.asarray(center_features, dtype=float)
    )
    if f.ndim == 1:
        f = f[:, None]
    current = (
        np.empty(0)
        if current_features is None
        else np.asarray(current_features, dtype=float)
    )
    if (
        f.shape[0] != n
        or f.shape[1] > 2
        or current.shape != (f.shape[1],)
        or not np.all(np.isfinite(f))
        or not np.all(np.isfinite(current))
    ):
        raise ValueError("At most two aligned observable center features")
    if tau not in {0.25, 1} or (f.shape[1] and inner_origins < 12 and tau != 0.25):
        raise ValueError("Insufficient tuning history")
    means = f.mean(axis=0) if f.shape[1] else current
    sd = f.std(axis=0, ddof=1) if f.shape[1] else current
    keep = sd > 0
    removed = np.flatnonzero(~keep).tolist()
    f = (f[:, keep] - means[keep]) / sd[keep]
    current = (current[keep] - means[keep]) / sd[keep]
    outside = False
    if f.shape[1]:
        cov = np.atleast_2d(np.cov(f, rowvar=False, ddof=1)) + 0.1 * np.eye(f.shape[1])
        inv = np.linalg.inv(cov)
        outside = bool(
            np.any(current < f.min(axis=0))
            or np.any(current > f.max(axis=0))
            or current @ inv @ current > max(np.einsum("ij,jk,ik->i", f, inv, f))
        )
    if outside:
        fallback = fit_location_scale(
            a,
            baseline=baseline,
            reporting_quantum=reporting_quantum,
            support=support,
            transform=transform,
            reporting_values=reporting_values,
            training_levels=training_levels,
            floor_scale=floor_scale,
        )
        return FitResult(
            "L",
            fallback.law,
            fallback.parameters,
            {
                **fallback.diagnostics,
                "outside_support": True,
                "fallback": "INTERCEPT_GAMMA_ZERO",
                "removed_features": removed,
            },
            fallback.evidence_class,
        )
    X = np.column_stack((np.ones(n), f))
    x = np.r_[1.0, current]
    p = X.shape[1]
    if n < max(30, 10 * p):
        raise ValueError("L_TRAINING_INELIGIBLE")
    lo, hi = support
    if transform == "LOGIT":
        if lo is None or hi is None or np.any(a <= lo) or np.any(a >= hi):
            raise ValueError("Interior bounded observations required")
        latent = np.log((a - lo) / (hi - a))
        base = 0.0
    else:
        if (
            (lo is not None or hi is not None)
            and training_levels is None
            and float(decimal(baseline)) != 0
        ):
            raise ValueError("CENSORED_TRAINING_LEVELS_REQUIRED")
        levels = a if training_levels is None else _array(training_levels)
        if len(levels) != n:
            raise ValueError("Aligned original training levels required")
        if (lo is not None and np.any(levels <= lo)) or (
            hi is not None and np.any(levels >= hi)
        ):
            raise ValueError("Censored training likelihood not conjugate")
        latent = a
        base = float(decimal(baseline))
    s = reference_scale(
        latent,
        reporting_quantum=reporting_quantum if transform == "IDENTITY" else 0,
        floor_scale=floor_scale,
    )
    q = float(decimal(reporting_quantum))
    approx = False
    if q > 0:
        measured = a if reporting_values is None else _array(reporting_values)
        if transform == "LOGIT":
            lower = measured - q / 2
            upper = measured + q / 2
            if np.any(lower <= lo) or np.any(upper >= hi):
                raise ValueError("Unbounded transformed reporting bin")
            widths = np.log((upper - lo) / (hi - upper)) - np.log(
                (lower - lo) / (hi - lower)
            )
        else:
            widths = np.repeat(q, n)
        if np.max(widths) / s > 0.05:
            raise ValueError("COARSE_REPORTING_L_INELIGIBLE")
        approx = True
    u = latent / s
    conditional = scale_values is not None
    if conditional and n < 60:
        raise ValueError("L_SCALE_MIXTURE_INELIGIBLE")
    v = np.ones(n) if scale_values is None else _array(scale_values)
    if len(v) != n or np.any(v <= 0) or float(current_scale) <= 0:
        raise ValueError("Positive aligned scale feature required")
    gammas = (0.0, 0.5, 1.0) if conditional else (0.0,)
    priors = (0.5, 0.25, 0.25) if conditional else (1.0,)
    V0 = np.diag([4.0] + [tau * tau] * (p - 1))
    P0 = np.diag(1 / np.diag(V0))
    an = 3 + n / 2
    posts = []
    logs = []
    locations = []
    scales = []
    decomp = []
    for gamma, prior in zip(gammas, priors):
        d = v**gamma
        W = 1 / (d * d)
        precision = P0 + X.T @ (W[:, None] * X)
        chol = cho_factor(precision, lower=True)
        Vn = cho_solve(chol, np.eye(p))
        mn = cho_solve(chol, X.T @ (W * u))
        residual = u - X @ mn
        bn = 2 + 0.5 * (float(np.dot(W * residual, residual)) + float(mn @ P0 @ mn))
        if bn <= 0 or not isfinite(bn):
            raise ValueError("Invalid NIG posterior scale")
        ds = float(current_scale) ** gamma
        mu = base + s * float(x @ mn)
        ps = s * sqrt(bn / an * (ds * ds + float(x @ Vn @ x)))
        logdetVn = -2 * float(np.log(np.diag(chol[0])).sum())
        logdetV0 = float(np.log(np.diag(V0)).sum())
        ell = (
            -n / 2 * log(2 * __import__("math").pi)
            - float(np.log(d).sum())
            + 0.5 * (logdetVn - logdetV0)
            + 3 * log(2)
            - an * log(bn)
            + float(gammaln(an) - gammaln(3))
            - n * log(s)
        )
        logs.append(log(prior) + ell)
        locations.append(mu)
        scales.append(ps)
        posts.append(
            {
                "gamma": gamma,
                "mn": mn.tolist(),
                "Vn": Vn.tolist(),
                "an": an,
                "bn": bn,
                "log_evidence": ell,
            }
        )
        decomp.append(
            {
                "observation_variance": s * s * bn / (an - 1) * ds * ds,
                "center_variance": s * s * bn / (an - 1) * float(x @ Vn @ x),
            }
        )
    logweights = np.asarray(logs) - logsumexp(logs)
    weights = np.exp(logweights)
    if np.any((weights == 0) & np.isfinite(logweights)):
        raise ValueError("POSITIVE_GAMMA_WEIGHT_UNDERFLOW")
    law = StudentMixtureLaw(
        tuple(locations),
        tuple(scales),
        tuple([2 * an] * len(gammas)),
        tuple(weights),
        support,
        "CENSOR" if transform == "IDENTITY" else "NONE",
        transform,
    )
    parameters = {
        "s_ref": s,
        "tau": tau,
        "a0": 3,
        "b0": 2,
        "V0": V0.tolist(),
        "posteriors": posts,
        "gamma_weights": weights.tolist(),
        "gamma_prior": list(priors),
        "gamma_grid": list(gammas),
        "feature_means": means.tolist(),
        "feature_sds": sd.tolist(),
        "baseline": str(decimal(baseline)),
        "transform": transform,
        "s_floor": floor_scale,
        "reporting_approximation_limit": 0.05,
    }
    return FitResult(
        "L",
        law,
        parameters,
        {
            "usable_n": n,
            "dimension": p,
            "removed_features": removed,
            "outside_support": False,
            "approximate_measurement": approx,
            "support_review_required": law.support_review_required,
            "variance_components": decomp,
            "integration": "NIG_SIGMA_BETA_GAMMA_ONCE",
        },
        "CURRENT_VINTAGE_PROXY",
    )


def block_bootstrap_sensitivity(
    responses, block_ids, *, seed, draws=500, **fit_options
):
    import numpy as np

    a = _array(responses)
    blocks = tuple(block_ids)
    if len(blocks) != len(a):
        raise ValueError("Aligned nonoverlap blocks required")
    names = tuple(dict.fromkeys(blocks))
    sizes = np.asarray([blocks.count(b) for b in names])
    alpha = sizes / (len(a) / len(names))
    masses = np.random.Generator(np.random.PCG64(seed)).dirichlet(alpha, size=draws)
    base = fit_empirical(a, **fit_options)
    laws = []
    for mass in masses:
        rowweights = tuple(
            float(mass[names.index(b)] / sizes[names.index(b)]) for b in blocks
        )
        laws.append(
            StudentMixtureLaw(
                base.law.locations,
                base.law.scales,
                base.law.dfs,
                rowweights,
                base.law.support,
            )
        )
    return {
        "central": base,
        "sensitivity_laws": tuple(laws),
        "draws": draws,
        "blocks": len(names),
        "prior_sensitive": len(names) < 8,
        "central_not_replaced": True,
    }


def fit_path(
    ohlc,
    *,
    horizon,
    current_close,
    block_length=1,
    gamma=0,
    current_volatility=None,
    block_volatilities=None,
    functional="RANGE",
    seed=0,
    sessions=None,
    source_resolution="DAILY_OHLC",
    target_resolution="DAILY_OHLC",
    inner_origins=0,
    exact_sequence_cap=1000000,
    max_draws=131072,
    training_scale=None,
):
    """Synchronized moving OHLC blocks; exact enumeration when tractable.

    Columns are O,H,L,C. All related assets share each block draw. The finite
    block bank is explicitly tail-limited and cannot be promoted as a full law.
    """
    import numpy as np
    from collections import Counter

    _reject_boolean_data(ohlc)
    data = np.asarray(ohlc, dtype=float)
    if source_resolution == "DAILY_CLOSE":
        if data.ndim == 1:
            data = data[:, None]
        if data.ndim != 2:
            raise ValueError(
                "Close-only input must contain synchronized closing levels"
            )
        data = np.repeat(data[:, :, None], 4, axis=2)
    if data.ndim == 2:
        data = data[:, None, :]
    if (
        data.ndim != 3
        or data.shape[2] != 4
        or not np.all(np.isfinite(data))
        or np.any(data <= 0)
    ):
        raise ValueError("Valid synchronized positive OHLC paths required")
    if source_resolution != target_resolution or source_resolution not in {
        "DAILY_OHLC",
        "DAILY_CLOSE",
    }:
        raise ValueError("Wrong path resolution")
    if source_resolution == "DAILY_CLOSE" and functional not in {
        "CLOSING_LEVEL",
        "MAX_ABS_CLOSE_RETURN",
    }:
        raise ValueError("Close data cannot establish intraday extrema")
    if (
        type(horizon) is not int
        or horizon < 1
        or block_length not in {1, 5, 10}
        or block_length > horizon
        or gamma not in {0, 0.5, 1}
    ):
        raise ValueError("Unregistered P setting")
    if inner_origins < 12 and (block_length != 1 or gamma != 0):
        raise ValueError("Insufficient P tuning history")
    O, H, L, C = (data[:, :, i] for i in range(4))
    if np.any(L > np.minimum(O, C)) or np.any(H < np.maximum(O, C)):
        raise ValueError("Incoherent OHLC")
    n, assets, _ = data.shape
    if n // horizon < 40:
        raise ValueError("P_REQUIRES_40_NONOVERLAP_WINDOWS")
    current = np.asarray(current_close, dtype=float).reshape(-1)
    if current.size == 1:
        current = np.repeat(current, assets)
    if current.shape != (assets,) or np.any(current <= 0):
        raise ValueError("Aligned current closes required")
    # First day needs a preceding close, so first usable encoded day is index one.
    encoded = np.stack(
        (
            np.log(O[1:] / C[:-1]),
            np.log(C[1:] / O[1:]),
            np.log(H[1:] / O[1:]),
            np.log(L[1:] / O[1:]),
        ),
        axis=-1,
    )
    if sessions is None:
        contiguous = np.ones(n - 1, dtype=bool)
    else:
        if len(sessions) != n:
            raise ValueError("Aligned session IDs required")
        contiguous = np.asarray(
            [sessions[i + 1] - sessions[i] == 1 for i in range(n - 1)]
        )
    starts = [
        i
        for i in range(len(encoded) - block_length + 1)
        if all(contiguous[i : i + block_length])
    ]
    if len(starts) < 30:
        raise ValueError("P_REQUIRES_30_COMPLETE_BLOCKS")
    volatility_mode = "UNCONDITIONAL"
    if gamma:
        if current_volatility is None or block_volatilities is None:
            volatility_mode = "DERIVED_PRIOR_20_RMS"
            # The v1 feature is fixed: prior 20 close-to-close RMS, with a
            # 1e-4 log-return floor. The block's own future returns never enter.
            returns = np.diff(np.log(C), axis=0)
            if len(returns) < 20:
                raise ValueError("Prior twenty observed returns required")
            current_volatility = np.maximum(
                np.sqrt(np.mean(returns[-20:] ** 2, axis=0)), 1e-4
            )
            bv = np.ones_like(returns) * np.nan
            for i in range(20, len(returns)):
                bv[i] = np.maximum(
                    np.sqrt(np.mean(returns[i - 20 : i] ** 2, axis=0)), 1e-4
                )
            starts = [i for i in starts if i >= 20]
            if len(starts) < 30:
                raise ValueError("P_REQUIRES_30_PRIOR_VOL_BLOCKS")
        else:
            volatility_mode = "SUPPLIED_PRIOR_OBSERVABLE"
            bv = np.asarray(block_volatilities, dtype=float)
        if bv.shape not in {(n - 1,), (n - 1, assets)} or any(
            np.any(~np.isfinite(bv[i])) or np.any(bv[i] <= 0) for i in starts
        ):
            raise ValueError("Aligned lagged block volatility required")
    blocks = []
    for start in starts:
        block = encoded[start : start + block_length].copy()
        if gamma:
            ratio = np.asarray(current_volatility) / bv[start]
            if np.any(ratio <= 0):
                raise ValueError("Positive volatility ratio required")
            block *= np.asarray(ratio).reshape(1, -1, 1) ** gamma
        blocks.append(block)
    pieces = ceil(horizon / block_length)
    total_sequences = len(blocks) ** pieces

    def realize(indices):
        inc = np.concatenate([blocks[i] for i in indices], axis=0)[:horizon]
        close = current.copy()
        out = []
        close_returns = []
        for day in inc:
            op = close * np.exp(day[:, 0])
            cl = op * np.exp(day[:, 1])
            hi = op * np.exp(day[:, 2])
            lo = op * np.exp(day[:, 3])
            if np.any(lo > np.minimum(op, cl) * (1 + 1e-12)) or np.any(
                hi < np.maximum(op, cl) * (1 - 1e-12)
            ):
                raise ValueError("Scaled OHLC identity failed")
            close_returns.append(abs(cl / close - 1))
            out.append((op, hi, lo, cl))
            close = cl
        out = np.asarray(out)
        if functional == "RANGE":
            return float(out[:, 1, 0].max() - out[:, 2, 0].min())
        if functional == "RANGE_RATIO":
            return float((out[:, 1, 0].max() - out[:, 2, 0].min()) / out[0, 0, 0])
        if functional == "MAX_ABS_CLOSE_RETURN":
            return float(np.max(np.asarray(close_returns)[:, 0]))
        if functional == "CLOSING_LEVEL":
            return float(close[0])
        raise ValueError("Unregistered path functional")

    diagnostics = {
        "blocks": len(blocks),
        "nonoverlap_windows": n // horizon,
        "underlying_sequences": total_sequences,
        "tail_support_review": True,
        "central_eligible": False,
        "limitation": "FINITE_BLOCK_BANK_TAIL_LIMITED",
        "source_resolution": source_resolution,
        "volatility_feature_mode": volatility_mode,
    }
    if total_sequences <= exact_sequence_cap:
        values = [realize(seq) for seq in product(range(len(blocks)), repeat=pieces)]
        counts = Counter(map(str, values))
        law = DiscreteDistribution.from_weights(
            counts.keys(), counts.values(), normalize=True
        )
        diagnostics.update(
            exact=True,
            draws=0,
            numerical_status="VERIFIED_NUMERICAL",
            unseen_event_upper=None,
        )
    else:
        if max_draws not in {8192, 16384, 32768, 65536, 131072}:
            raise ValueError("Unregistered P draw cap")
        rng = np.random.Generator(np.random.PCG64(seed))
        values = []
        N = 8192
        scale = float(
            training_scale
            or reference_scale(
                [realize([i] * pieces) for i in range(len(blocks))], reporting_quantum=0
            )
        )
        while True:
            values.extend(
                realize(seq)
                for seq in rng.integers(0, len(blocks), size=(N - len(values), pieces))
            )
            arr = np.asarray(values)
            batch = arr.reshape(32, -1)
            quantile_sd = np.std(
                np.quantile(batch, [0.1, 0.5, 0.9], axis=1), axis=1, ddof=1
            )
            cdf_se = 0.5 / sqrt(N)
            passed = bool(cdf_se <= 0.005 and np.max(quantile_sd) <= 0.02 * scale)
            if passed or N >= max_draws:
                break
            N = min(2 * N, max_draws)
        counts = Counter(map(str, values))
        law = DiscreteDistribution.from_weights(
            counts.keys(), counts.values(), normalize=True
        )
        diagnostics.update(
            exact=False,
            draws=N,
            seed=seed,
            generator="PCG64",
            cdf_se_max=cdf_se,
            batch_quantile_sd=quantile_sd.tolist(),
            numerical_status="APPROXIMATE_WITH_BOUND"
            if passed
            else "NUMERICAL_PRECISION_UNRESOLVED",
            unseen_event_upper=1 - 0.05 ** (1 / N),
        )
    parameters = {
        "horizon": horizon,
        "block_length": block_length,
        "gamma": gamma,
        "functional": functional,
        "current_close": current.tolist(),
        "block_bank_hash": content_hash([b.tolist() for b in blocks]),
        "underlying_law": "FINITE_BLOCK_SEQUENCE_PRODUCT",
        "recipe_version": "P_v1",
    }
    if gamma:
        parameters.update(
            volatility_floor=1e-4,
            volatility_window=20,
            current_volatility=np.asarray(current_volatility).tolist(),
        )
    return FitResult("P", law, parameters, diagnostics, "SPARSE_PROVISIONAL")


# Extend rather than replace canonical recipe decoding. No user-supplied import or
# executable code is interpreted at this boundary.


@dataclass(frozen=True)
class ReportedLaw:
    """Exact publisher reporting preimages, distinct from contest entry precision."""

    latent: Any
    quantum: Decimal
    kind: str = "ROUND"
    tie_rule: str = "HALF_UP"
    negative_value_rule: str = "SYMMETRIC"

    def __post_init__(self):
        object.__setattr__(self, "quantum", decimal(self.quantum))
        if (
            not isinstance(
                self.latent, (StudentMixtureLaw, DiscreteDistribution, MixtureLaw)
            )
            or self.quantum <= 0
        ):
            raise ValueError(
                "Registered latent law and positive reporting quantum required"
            )
        if (
            self.kind not in {"ROUND", "TRUNCATE"}
            or self.tie_rule not in {"HALF_UP", "HALF_EVEN", "HALF_DOWN"}
            or self.negative_value_rule != "SYMMETRIC"
        ):
            raise ValueError("Unsupported publisher reporting convention")

    def report(self, value):
        from decimal import ROUND_HALF_UP, ROUND_HALF_EVEN, ROUND_HALF_DOWN, ROUND_DOWN

        mode = {
            "HALF_UP": ROUND_HALF_UP,
            "HALF_EVEN": ROUND_HALF_EVEN,
            "HALF_DOWN": ROUND_HALF_DOWN,
        }[self.tie_rule]
        if self.kind == "TRUNCATE":
            mode = ROUND_DOWN
        return (decimal(value) / self.quantum).quantize(
            Decimal(1), rounding=mode
        ) * self.quantum

    def _atom(self, x):
        if isinstance(self.latent, DiscreteDistribution):
            return float(
                sum(
                    w for v, w in zip(self.latent.values, self.latent.weights) if v == x
                )
            )
        return self.latent.atom_mass(x)

    def _preimage(self, first, last):
        q = self.quantum
        if self.kind == "ROUND":
            lo = (first - Decimal(".5")) * q
            hi = (last + Decimal(".5")) * q
            return lo, hi, self.report(lo) == first * q, self.report(hi) == last * q
        lo = (first - 1) * q if first <= 0 else first * q
        hi = (last + 1) * q if last >= 0 else last * q
        return lo, hi, first > 0, last < 0

    def probability_between(self, lower, upper, *, inclusive=True):
        from decimal import ROUND_CEILING, ROUND_FLOOR

        lo, hi = decimal(lower), decimal(upper)
        q = self.quantum
        if lo > hi:
            raise ValueError("Reversed reported interval")
        first = (lo / q).to_integral_value(rounding=ROUND_CEILING)
        last = (hi / q).to_integral_value(rounding=ROUND_FLOOR)
        if not inclusive:
            if first * q == lo:
                first += 1
            if last * q == hi:
                last -= 1
        if first > last:
            return 0.0
        left, right, leftclosed, rightclosed = self._preimage(first, last)
        result = float(self.latent.probability_between(left, right, inclusive=True))
        if not leftclosed:
            result -= self._atom(left)
        if not rightclosed:
            result -= self._atom(right)
        return min(1.0, max(0.0, result))

    def log_probability_between(self, lower, upper):
        from decimal import ROUND_CEILING, ROUND_FLOOR

        first = (decimal(lower) / self.quantum).to_integral_value(
            rounding=ROUND_CEILING
        )
        last = (decimal(upper) / self.quantum).to_integral_value(rounding=ROUND_FLOOR)
        if first > last:
            return float("-inf")
        lo, hi, lc, hc = self._preimage(first, last)
        if (
            isinstance(self.latent, StudentMixtureLaw)
            and self.latent.support_mode != "CENSOR"
        ):
            return self.latent.log_probability_between(lo, hi)
        value = self.probability_between(lower, upper)
        return log(value) if value else float("-inf")

    def cdf(self, value):
        from decimal import ROUND_FLOOR

        k = (decimal(value) / self.quantum).to_integral_value(rounding=ROUND_FLOOR)
        _, hi, _, closed = self._preimage(k, k)
        result = float(self.latent.cdf(hi))
        return max(0.0, result - (0 if closed else self._atom(hi)))

    def sf(self, value):
        from decimal import ROUND_FLOOR

        k = (decimal(value) / self.quantum).to_integral_value(rounding=ROUND_FLOOR)
        _, hi, _, closed = self._preimage(k, k)
        if hasattr(self.latent, "sf"):
            result = float(self.latent.sf(hi))
        else:
            result = 1 - float(self.latent.cdf(hi))
        return min(1.0, result + (0 if closed else self._atom(hi)))

    def pmf(self, value):
        return self.probability_between(value, value)

    def atom_mass(self, value):
        return self.pmf(value)

    def quantile(self, p):
        value = self.latent.quantile(p)
        return self.report(value) if isfinite(float(value)) else value

    def to_recipe(self):
        return {
            "kind": "reported_v1",
            "latent": law_recipe(self.latent),
            "quantum": str(self.quantum),
            "reporting_kind": self.kind,
            "tie_rule": self.tie_rule,
            "negative_value_rule": self.negative_value_rule,
        }

    @property
    def law_hash(self):
        return content_hash(self.to_recipe())


def apply_reporting(law, rule, *, outcome_space="LATENT"):
    if outcome_space not in {"LATENT", "REPORTED"}:
        raise ValueError("Explicit outcome space required")
    if outcome_space == "REPORTED":
        return law
    if rule is None:
        raise ValueError("Scientific reporting rule missing")
    kind = rule.get("kind") if isinstance(rule, dict) else rule.kind
    if kind in {"EXACT_DISCRETE", "CONTINUOUS"}:
        return law
    get = lambda key, default=None: (
        rule.get(key, default)
        if isinstance(rule, dict)
        else getattr(rule, key, default)
    )
    if get("status", "VERIFIED") not in {"VERIFIED", "EVIDENCED"}:
        raise ValueError("Unresolved publisher reporting rule")
    return ReportedLaw(
        law,
        get("quantum"),
        kind,
        get("tie_rule", "HALF_UP"),
        get("negative_value_rule", "SYMMETRIC"),
    )


@dataclass(frozen=True)
class MixtureLaw:
    components: tuple[Any, ...]
    weights: tuple[Decimal, ...]

    def __post_init__(self):
        from decimal import localcontext

        weights = tuple(decimal(x) for x in self.weights)
        with localcontext() as ctx:
            ctx.prec = max(
                60, max((-w.as_tuple().exponent for w in weights), default=0) + 20
            )
            total = sum(weights, Decimal(0))
        if (
            not self.components
            or len(weights) != len(self.components)
            or any(w < 0 for w in weights)
            or abs(total - 1) > Decimal("1e-12")
        ):
            raise ValueError("Complete locally normalized mixture required")
        if not all(
            isinstance(
                c,
                (
                    DiscreteDistribution,
                    StudentMixtureLaw,
                    CountKernelLaw,
                    ReportedLaw,
                    MixtureLaw,
                ),
            )
            for c in self.components
        ):
            raise ValueError("Unregistered mixture member")
        weights = list(weights)
        pivot = max(range(len(weights)), key=weights.__getitem__)
        with localcontext() as ctx:
            ctx.prec = max(60, max(-w.as_tuple().exponent for w in weights) + 20)
            weights[pivot] += 1 - sum(weights, Decimal(0))
        object.__setattr__(self, "weights", tuple(weights))

    def cdf(self, x):
        return sum(
            float(w) * float(l.cdf(x)) for l, w in zip(self.components, self.weights)
        )

    def sf(self, x):
        return sum(
            float(w) * (float(l.sf(x)) if hasattr(l, "sf") else float(1 - l.cdf(x)))
            for l, w in zip(self.components, self.weights)
        )

    def probability_between(self, lower, upper, *, inclusive=True):
        from decimal import localcontext

        with localcontext() as ctx:
            ctx.prec = max(60, max(-w.as_tuple().exponent for w in self.weights) + 20)
            return sum(
                (
                    w
                    * decimal(l.probability_between(lower, upper, inclusive=inclusive))
                    for l, w in zip(self.components, self.weights)
                ),
                Decimal(0),
            )

    def log_probability_between(self, lower, upper):
        from scipy.special import logsumexp

        terms = []
        for law, weight in zip(self.components, self.weights):
            if not weight:
                continue
            if hasattr(law, "log_probability_between"):
                mass = law.log_probability_between(lower, upper)
            else:
                probability = decimal(law.probability_between(lower, upper))
                mass = float(probability.ln()) if probability else float("-inf")
            terms.append(float(weight.ln()) + mass)
        return float(logsumexp(terms))

    def atom_mass(self, x):
        def atom(l):
            if isinstance(l, DiscreteDistribution):
                return float(
                    sum(w for v, w in zip(l.values, l.weights) if v == decimal(x))
                )
            if hasattr(l, "pmf"):
                return l.pmf(x)
            return l.atom_mass(x) if hasattr(l, "atom_mass") else 0.0

        return sum(float(w) * atom(l) for l, w in zip(self.components, self.weights))

    def pdf(self, x):
        return sum(
            float(w) * float(l.pdf(x))
            for l, w in zip(self.components, self.weights)
            if hasattr(l, "pdf")
        )

    def quantile(self, p):
        from scipy.optimize import brentq

        p = float(decimal(p))
        if not 0 <= p <= 1:
            raise ValueError("Invalid quantile")
        if p == 0:
            return min(l.quantile(0) for l in self.components)
        if p == 1:
            return max(l.quantile(1) for l in self.components)
        if all(isinstance(l, DiscreteDistribution) for l in self.components):
            support = sorted(set(v for l in self.components for v in l.values))
            return next((v for v in support if self.cdf(v) >= p), support[-1])
        left = min(float(l.quantile(max(1e-10, p / 2))) for l in self.components)
        right = max(
            float(l.quantile(min(1 - 1e-10, (1 + p) / 2))) for l in self.components
        )
        step = max(1.0, right - left)
        while self.cdf(left) > p:
            left -= step
            step *= 2
        step = max(1.0, right - left)
        while self.cdf(right) < p:
            right += step
            step *= 2
        return float(brentq(lambda x: self.cdf(x) - p, left, right))

    def moments(self):
        pairs = []
        if any(w > 0 and float(w) == 0 for w in self.weights):
            raise ValueError("FINITE_MOMENT_PRECISION_UNRESOLVED")
        for law in self.components:
            if isinstance(law, DiscreteDistribution):
                mu = sum(float(v * w) for v, w in zip(law.values, law.weights))
                var = sum(
                    float(w) * (float(v) - mu) ** 2
                    for v, w in zip(law.values, law.weights)
                )
            elif hasattr(law, "moments"):
                mu, var = law.moments()
            else:
                raise ValueError("Moment computation unavailable for member law")
            pairs.append((mu, var))
        mean = sum(float(w) * m for w, (m, v) in zip(self.weights, pairs))
        var = sum(
            float(w) * (v + (m - mean) ** 2) for w, (m, v) in zip(self.weights, pairs)
        )
        return mean, var

    def to_recipe(self):
        return {
            "kind": "complete_mixture_v1",
            "components": [law_recipe(l) for l in self.components],
            "weights": list(map(str, self.weights)),
        }

    @property
    def law_hash(self):
        return content_hash(self.to_recipe())


def compile_scenario_tree(tree):
    """Complete conditional leaves, with local sums checked before products."""
    leaves = []

    def visit(node, probability, path):
        if not isinstance(node, dict):
            raise ValueError("Typed conditional node required")
        children = node.get("children")
        if children:
            probabilities = [decimal(child["probability"]) for child in children]
            if any(p < 0 for p in probabilities) or sum(probabilities) != 1:
                raise ValueError("Conditional probabilities must sum locally")
            for i, (child, p) in enumerate(zip(children, probabilities)):
                visit(child, probability * p, path + (i,))
        else:
            if "law" not in node:
                raise ValueError("Every conditional leaf needs its complete law")
            leaves.append((law_from_recipe(node["law"]), probability, path))

    visit(tree, Decimal(1), ())
    return MixtureLaw(
        tuple(l for l, w, p in leaves), tuple(w for l, w, p in leaves)
    ), tuple({"path": p, "probability": str(w)} for l, w, p in leaves)


def scenario_parameter_values(tree):
    """Code-owned inventory prevents a source citation hiding an unregistered weight."""
    parameters = {}

    def law_values(law, prefix):
        recipe = law_recipe(law)
        for key, value in recipe.items():
            if key in {"kind", "recipe"}:
                continue
            if key == "latent":
                law_values(law_from_recipe(value), prefix + ".latent")
            elif key == "components":
                for i, member in enumerate(value):
                    law_values(law_from_recipe(member), prefix + f".components.{i}")
            else:
                parameters[prefix + "." + key] = value

    def visit(node, path):
        children = node.get("children")
        if children:
            for i, child in enumerate(children):
                child_path = path + f".{i}"
                parameters[child_path + ".probability"] = str(
                    decimal(child["probability"])
                )
                visit(child, child_path)
        else:
            law_values(law_from_recipe(node["law"]), path + ".law")

    visit(tree, "scenario")
    return parameters


REGISTERED_LAW_TYPES = (StudentMixtureLaw, CountKernelLaw, ReportedLaw, MixtureLaw)


def law_from_recipe(recipe):
    """Decode only code-owned full-law schemas or invoke one pinned engine recipe."""
    if not isinstance(recipe, dict):
        raise ValueError("Law recipe must be a mapping")
    if recipe.get("type") == "registered_recipe":
        if (
            set(recipe) != {"type", "engine", "version", "inputs"}
            or type(recipe["version"]) is not int
            or recipe["version"] != 1
        ):
            raise ValueError("Invalid registered recipe envelope")
        engines = {
            "E": fit_empirical,
            "E2": fit_count,
            "L": fit_location_scale,
            "D": fit_dirichlet,
            "P": fit_path,
        }
        if recipe["engine"] not in engines or not isinstance(recipe["inputs"], dict):
            raise ValueError("Unregistered scientific engine")
        return engines[recipe["engine"]](**recipe["inputs"]).law
    kind = recipe.get("kind")
    schemas = {
        "finite_v1": {"kind", "values", "weights"},
        "student_mixture_v1": {
            "kind",
            "locations",
            "scales",
            "dfs",
            "weights",
            "support",
            "support_mode",
            "transform",
            "recipe",
        },
        "count_kernel_v1": {"kind", "centers", "scale", "weights", "upper"},
        "reported_v1": {
            "kind",
            "latent",
            "quantum",
            "reporting_kind",
            "tie_rule",
            "negative_value_rule",
        },
        "complete_mixture_v1": {"kind", "components", "weights"},
    }
    if kind not in schemas or set(recipe) != schemas[kind]:
        raise ValueError("Unknown complete-law schema fields")
    d = {k: v for k, v in recipe.items() if k != "kind"}
    if kind == "finite_v1":
        return DiscreteDistribution.from_weights(d["values"], d["weights"])
    if kind == "student_mixture_v1":
        return StudentMixtureLaw(**d)
    if kind == "count_kernel_v1":
        return CountKernelLaw(
            tuple(d["centers"]), d["scale"], tuple(d["weights"]), d["upper"]
        )
    if kind == "reported_v1":
        return ReportedLaw(
            law_from_recipe(d["latent"]),
            d["quantum"],
            d["reporting_kind"],
            d["tie_rule"],
            d["negative_value_rule"],
        )
    return MixtureLaw(
        tuple(law_from_recipe(l) for l in d["components"]), tuple(d["weights"])
    )
