"""Full CPI law from matched day28 monthly nowcast errors; frozen-only recipe."""

from pathlib import Path
from decimal import Decimal, localcontext
import json
import numpy as np
from scipy.stats import t
from scipy.special import ndtr

P = Path(__file__).resolve().parent
D = json.loads((P / "research-data.json").read_text())


def normal_mass(lo, hi, center, sd):
    a = (lo - center) / sd
    b = (hi - center) / sd
    return np.where(a >= 0, ndtr(-a) - ndtr(-b), ndtr(b) - ndtr(a))


def points(errors, *, scale=1, shift=0, window=60, longwindow=120, tailweight=0.1):
    vals = np.arange(-200, 201) / 10
    lo = vals - 0.05
    hi = vals + 0.05
    p = np.zeros(len(vals))
    left = right = 0.0
    components = [
        (errors[-window:], 0.7 / (0.9) * (1 - tailweight)),
        (errors[-longwindow:], 0.2 / (0.9) * (1 - tailweight)),
    ]
    for sample, weight in components:
        e = np.array(sample)
        bw = max(0.05, 1.06 * np.std(e, ddof=1) * len(e) ** (-0.2)) * scale
        centers = D["nowcast"] + shift + e * scale
        for c in centers:
            p += weight / len(e) * normal_mass(lo, hi, c, bw)
            left += weight / len(e) * ndtr((lo[0] - c) / bw)
            right += weight / len(e) * ndtr((c - hi[-1]) / bw)
    ts = 0.25 * scale
    center = D["nowcast"] + shift
    aa = (lo - center) / ts
    bb = (hi - center) / ts
    p += tailweight * np.where(
        aa >= 0, t.sf(aa, 4) - t.sf(bb, 4), t.cdf(bb, 4) - t.cdf(aa, 4)
    )
    left += tailweight * t.cdf(aa[0], 4)
    right += tailweight * t.sf(bb[-1], 4)
    values = np.r_[-100, vals, 100]
    probs = np.r_[left, p, right]
    with localcontext() as ctx:
        ctx.prec = 300
        weights = [Decimal(str(float(v))) for v in probs]
        assert all(w >= 0 for w in weights)
        residual = Decimal(1) - sum(weights)
        assert abs(residual) < Decimal("1e-12")
        weights[max(range(len(weights)), key=weights.__getitem__)] += residual
        return [
            dict(value=f"{v:.1f}", probability=str(w))
            for v, w in zip(values, weights)
            if w
        ]


e = [r["error"] for r in D["matched_rows"]]
central = points(e)
variants = [
    dict(
        name="recent36_long72",
        outcomes=points(e, window=36, longwindow=72),
        interpretation="Shorter historical window, not selected for scoring performance.",
    ),
    dict(
        name="dispersion_50pct_wider",
        outcomes=points(e, scale=1.5),
        interpretation="Regime and historical-data risk.",
    ),
    dict(
        name="bias_plus_0_10",
        outcomes=points(e, shift=0.1),
        interpretation="Unmodeled current upside component risk.",
    ),
    dict(
        name="bias_minus_0_10",
        outcomes=points(e, shift=-0.1),
        interpretation="Unmodeled current downside component risk.",
    ),
    dict(
        name="all_history",
        outcomes=points(e, window=1000, longwindow=1000),
        interpretation="Long historical error distribution, weaker current regime match.",
    ),
    dict(
        name="previous_judgmental_mixture",
        outcomes=D["previous_law"],
        interpretation="Previously frozen monthly-CPI law retained as model-risk alternative; no annual-consensus law used.",
    ),
]
out = dict(
    question_id="Q07",
    outcomes=central,
    variants=variants,
    candidate_answers=D["candidate_answers"],
    assumptions=D["assumptions"],
    tail_bucket_answer_domain=["-3", "3"],
    data_cutoff=D["data_cutoff"],
    diagnostics=dict(
        matched_error_count=len(e),
        nowcast=D["nowcast"],
        latest60_error_sd=float(np.std(e[-60:], ddof=1)),
        latest120_error_sd=float(np.std(e[-120:], ddof=1)),
        latest60_error_mean=float(np.mean(e[-60:])),
        latest120_error_mean=float(np.mean(e[-120:])),
        validation="Rolling diagnostics saved separately; historical chart first-release dots are a source-vintage claim, not independently validated for every month. Window/mixture weights are judgments.",
    ),
)
(P / "model-output.json").write_text(json.dumps(out, indent=2) + "\n")
print(json.dumps(out["diagnostics"]))
