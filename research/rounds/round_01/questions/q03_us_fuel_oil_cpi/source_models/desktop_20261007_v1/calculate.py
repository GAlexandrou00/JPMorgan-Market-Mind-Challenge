"""Isolated research calculation; no official repository writes."""

from decimal import Decimal as D, ROUND_HALF_UP
from pathlib import Path
import json, math, csv, hashlib

P = Path(__file__).parent
rows = [
    (2015, 1.557, 1.387, 1.423, None, -2.4),
    (2016, 1.292, 1.325, 1.351, 2.073, 2.4),
    (2017, 1.423, 1.519, 1.708, 2.292, 8.2),
    (2018, 2.108, 2.125, 2.225, 3.229, 0.3),
    (2019, 1.888, 1.795, 1.919, 2.870, 0.6),
    (2020, 1.187, 1.180, 1.069, 2.161, -5.3),
    (2021, 1.947, 1.878, 2.053, 2.932, 3.9),
    (2022, 3.552, 3.437, 3.257, 4.953, -2.7),
    (2023, 2.498, 2.939, 3.168, 3.819, 8.5),
    (2024, 2.351, 2.163, 1.693, 3.545, -6),
    (2025, 2.324, 2.178, 2.243, 3.580, 0.6),
]
fold = []
for i, (yr, j, a, s, r, y) in enumerate(rows):
    if not i:
        continue
    j, a, s, r, y = map(lambda z: D(str(z)), (j, a, s, r, y))
    pred = {
        "zero": D(0),
        "expanding_mean": sum(D(str(z[-1])) for z in rows[:i]) / D(i),
        "proportional": 100 * (s / a - 1),
        "fixed_dollar": 100 * (s - a) / r,
        "lag50": 50 * ((a / j - 1) + (s / a - 1)),
    }
    pred.update(
        {
            "lag25": 75 * (a / j - 1) + 25 * (s / a - 1),
            "lag75": 25 * (a / j - 1) + 75 * (s / a - 1),
        }
    )
    fold.append(
        {
            "year": yr,
            "jul": str(j),
            "aug": str(a),
            "sep": str(s),
            "retail_aug": str(r),
            "target_printed": str(y),
            "predictions": {k: str(v) for k, v in pred.items()},
            "actual_minus_prediction": {k: str(y - v) for k, v in pred.items()},
        }
    )


def metrics(fs):
    out = {}
    for m in fs[0]["predictions"]:
        e = [-float(f["actual_minus_prediction"][m]) for f in fs]
        out[m] = {
            "n": len(e),
            "mae": sum(map(abs, e)) / len(e),
            "rmse": math.sqrt(sum(x * x for x in e) / len(e)),
            "bias_prediction_minus_actual": sum(e) / len(e),
        }
    return out


j, a, s, r = map(D, ["3.803", "4.119", "4.786", "5.145"])
centers = {"fixed_dollar": 100 * (s - a) / r, "lag50": 50 * ((a / j - 1) + (s / a - 1))}


def dist(broad=2, weight_fixed=D(".5"), exclude2024=False, shift=D(0)):
    fs = [f for f in fold if not (exclude2024 and f["year"] == 2024)]
    out = []
    for m, c in centers.items():
        mw = weight_fixed if m == "fixed_dollar" else 1 - weight_fixed
        for f in fs:
            for offset, ow in [
                (D(-broad), D(".2")),
                (D(0), D(".6")),
                (D(broad), D(".2")),
            ]:
                v = c + D(f["actual_minus_prediction"][m]) + offset + shift
                out.append(
                    {
                        "value": str(v.quantize(D(".1"), rounding=ROUND_HALF_UP)),
                        "weight": str(mw * ow / D(len(fs))),
                        "model": m,
                        "residual_year": f["year"],
                        "judgment_offset_pp": str(offset),
                    }
                )
    return out


def bands(ds, answer):
    b = p = z = D(0)
    for x in ds:
        error = abs(D(x["value"]) - D(answer))
        w = D(x["weight"])
        if error <= D(".9"):
            b += w
        elif error <= D(3):
            p += w
        else:
            z += w
    return {
        "bullseye": float(b),
        "partial_only": float(p),
        "miss": float(z),
        "reference_display_amount": float(3000 * b + 2000 * p),
    }


def summ(ds):
    ds = sorted(ds, key=lambda x: D(x["value"]))
    out = {"mean": float(sum(D(x["value"]) * D(x["weight"]) for x in ds))}
    for q in [".05", ".1", ".25", ".5", ".75", ".9", ".95"]:
        cum = D(0)
        for x in ds:
            cum += D(x["weight"])
            if cum >= D(q):
                out["q" + q] = x["value"]
                break
    return out


base = dist()
cand = {str(D(i) / 10): bands(base, str(D(i) / 10)) for i in range(110, 146)}
chosen = "12.5"
sensitivity = {}
for name, kwargs in [
    ("no_extra_broadening", {"broad": 0}),
    ("broadening_3pp", {"broad": 3}),
    ("fixed_only", {"weight_fixed": D(1)}),
    ("lag_only", {"weight_fixed": D(0)}),
    ("exclude2024", {"exclude2024": True}),
    ("seasonal_minus2", {"shift": D(-2)}),
    ("seasonal_plus1", {"shift": D(1)}),
]:
    ds = dist(**kwargs)
    sensitivity[name] = {"summary": summ(ds), "bands_at_12_5": bands(ds, chosen)}
out = {
    "cutoff": "2026-10-07T17:58:00Z",
    "target": "September2026 BLS TableA fuel oil August-September SA percentage change",
    "historical_target_adjustment_warning": "Archived printed values include NSA years. Not a homogeneousSA or vintage-safe backtest.",
    "historical_folds": fold,
    "retrospective_metrics": metrics(fold),
    "metrics_excluding2024": metrics([f for f in fold if f["year"] != 2024]),
    "current_centers": {k: str(v) for k, v in centers.items()},
    "distribution_samples": base,
    "distribution_summary": summ(base),
    "answer_candidate_table": cand,
    "proposal_answer": chosen,
    "proposal_bands": bands(base, chosen),
    "sensitivity": sensitivity,
}
(P / "calculation-results.json").write_text(json.dumps(out, indent=2))
print(
    json.dumps(
        {
            k: out[k]
            for k in [
                "retrospective_metrics",
                "current_centers",
                "distribution_summary",
                "proposal_bands",
                "sensitivity",
            ]
        },
        indent=2,
    )
)
print(
    "highest_display_candidate",
    max(cand, key=lambda k: cand[k]["reference_display_amount"]),
)
