"""Portable frozen October headline monthly CPI model; no network or decisions."""

from pathlib import Path
from decimal import Decimal, localcontext
import json
import numpy as np
from scipy.special import ndtr

P = Path(__file__).resolve().parent
data = json.loads((P / "research-data.json").read_text())


def law(parts):
    values = np.arange(-50, 51) / 10
    mass = np.zeros(len(values))
    for weight, center, scale in parts:
        lo = (values - 0.05 - center) / scale
        hi = (values + 0.05 - center) / scale
        pp = np.where(lo >= 0, ndtr(-lo) - ndtr(-hi), ndtr(hi) - ndtr(lo))
        pp[0] = ndtr(hi[0])
        pp[-1] = ndtr(-lo[-1])
        mass += weight * pp
    with localcontext() as ctx:
        ctx.prec = 300
        weights = [Decimal(str(float(v))) for v in mass]
        pivot = max(range(len(weights)), key=weights.__getitem__)
        weights[pivot] += Decimal(1) - sum(weights)
        assert all(p >= 0 for p in weights)
        return [
            dict(value=f"{x:.1f}", probability=str(p))
            for x, p in zip(values, weights)
            if p
        ]


parts = data["mixture"]
stress = [
    ("upside_core_energy", [[w, m + 0.1, s * 1.15] for w, m, s in parts]),
    ("dispersion_50pct_wider", [[w, m, s * 1.5] for w, m, s in parts]),
    ("downside_energy", [[w, m - 0.1, s * 1.15] for w, m, s in parts]),
    (
        "unconditional_2026_baseline",
        [[1 / len(data["first_prints"]), x, 0.12] for x in data["first_prints"]],
    ),
]
out = dict(
    question_id="Q07",
    outcomes=law(parts),
    variants=[dict(name=n, outcomes=law(p), interpretation=n) for n, p in stress],
    candidate_answers=data["candidate_answers"],
    assumptions=data["assumptions"],
    diagnostics=dict(
        first_print_count=len(data["first_prints"]),
        historical_mean=float(np.mean(data["first_prints"])),
        historical_sd=float(np.std(data["first_prints"], ddof=1)),
        validation="Source rerun and exact scoring validate arithmetic only; no matched-vintage rolling nowcast-error evaluation was obtained.",
    ),
    scenario_tree=parts,
)
(P / "model-output.json").write_text(json.dumps(out, indent=2) + "\n")
print("Q07 complete central and four stress laws")
