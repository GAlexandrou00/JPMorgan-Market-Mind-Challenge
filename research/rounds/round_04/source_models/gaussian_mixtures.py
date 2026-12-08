"""Frozen Q08-Q10 analytical recipes: no competition or decision-writing calls.
Gaussian mixtures are physical predictive assumptions chosen before contest scoring.
Tails are scored exactly across the declared finite candidate domain; bucket moments
are approximate and must not be interpreted as exact outcome moments.
"""

from pathlib import Path
import json, math, statistics
from decimal import Decimal as D, localcontext
from scipy.special import ndtr

P = Path(__file__).resolve().parent


def resolve(d, x):
    if isinstance(x, (float, int)):
        return float(x)
    o = d["observations"]
    if x.startswith("historical_"):
        y = [float(r["bid_to_cover"]) for r in o["matched_new_issues"]]
        return (
            statistics.mean(y)
            if x == "historical_mean"
            else statistics.stdev(y) * math.sqrt(1 + 1 / len(y))
        )
    y = [
        float(r["count_heading_included"])
        for r in o["statement_counts"]
        if r["date"] in o["recent_nonprojection_dates"]
    ]
    return statistics.mean(y) - (1 if x.endswith("minus_one") else 0)


def interval(lo, hi, m, s):
    # Preserve upper tails using SF differences, avoiding1-CDF cancellation.
    if lo >= m:
        return float(ndtr((m - lo) / s) - ndtr((m - hi) / s))
    return float(ndtr((hi - m) / s) - ndtr((lo - m) / s))


def law(d, components):
    step = D(d["step"])
    lo = D(str(d["low"]))
    hi = D(str(d["high"]))
    n = int((hi - lo) / step) + 1
    vals = [lo + i * step for i in range(n)]
    p = [0.0] * n
    for c in components:
        m = resolve(d, c["mean"])
        s = resolve(d, c["sd"])
        w = float(c["weight"])
        norm = 1.0
        if d["question_id"] == "Q09":
            norm = float(ndtr((m - 0.005) / s))
        for i, x in enumerate(vals):
            a = float(x - step / 2)
            b = float(x + step / 2)
            if i == 0 and d["question_id"] == "Q10":
                a = -math.inf
            p[i] += w * interval(a, b, m, s) / norm
    if "tail_left" in d:
        extra = math.fsum(
            float(c["weight"])
            * float(
                ndtr(
                    (float(lo - step / 2) - resolve(d, c["mean"])) / resolve(d, c["sd"])
                )
            )
            for c in components
        )
        vals.insert(0, D(str(d["tail_left"])))
        p.insert(0, extra)
    if "tail_right" in d:
        extra = 0
        for c in components:
            m = resolve(d, c["mean"])
            s = resolve(d, c["sd"])
            norm = float(ndtr((m - 0.005) / s)) if d["question_id"] == "Q09" else 1
            extra += (
                float(c["weight"]) * float(ndtr((m - float(hi + step / 2)) / s)) / norm
            )
        vals.append(D(str(d["tail_right"])))
        p.append(extra)
    with localcontext() as ctx:
        ctx.prec = 90
        pp = [D(str(x)) for x in p]
        total = sum(pp)
        pp = [x / total for x in pp]
        res = D(1) - sum(pp)
        pp[max(range(len(pp)), key=pp.__getitem__)] += res
        return [
            {"value": format(x, "f"), "probability": str(y)}
            for x, y in zip(vals, pp)
            if y > 0
        ]


def score(d, law, a):
    b, t = map(D, d["bands"])
    probs = [D(0), D(0), D(0)]
    with localcontext() as ctx:
        ctx.prec = 90
        for row in law:
            dist = abs(D(row["value"]) - D(a))
            probs[0 if dist <= b else 1 if dist <= t else 2] += D(row["probability"])
        payout = sum(x * D(y) for x, y in zip(probs, d["payouts"]))
        return {
            "answer": a,
            "bullseye": str(probs[0]),
            "partial_only": str(probs[1]),
            "miss": str(probs[2]),
            "partial_or_better": str(probs[0] + probs[1]),
            "expected_displayed_payout_at_1000": str(payout),
        }


if __name__ == "__main__":
    d = json.loads((P / "research-data.json").read_text())
    central = law(d, d["central"])
    variants = [
        dict(
            name=n,
            outcomes=law(d, c),
            interpretation="Full alternative predictive law, not a confidence interval or independent observation.",
        )
        for n, c in d["stress"].items()
    ]
    out = {
        "question_id": d["question_id"],
        "candidate_answers": d["candidate_answers"],
        "assumptions": d["assumptions"],
        "outcomes": central,
        "variants": variants,
        "scenario_tree": d["central"],
        "diagnostics": {
            "information_cutoff": d["information_cutoff"],
            "historical_sample": len(
                d["observations"].get(
                    "history",
                    d["observations"].get(
                        "matched_new_issues",
                        d["observations"].get("statement_counts", []),
                    ),
                )
            ),
            "calibration": "No eligible historical out-of-sample performance established; scales and weights remain visibly judgmental.",
        },
    }
    (P / "model-output.json").write_text(json.dumps(out, separators=(",", ":")) + "\n")
    central_scores = [score(d, central, a) for a in d["candidate_answers"]]
    best = max(central_scores, key=lambda x: D(x["expected_displayed_payout_at_1000"]))
    bestbull = max(central_scores, key=lambda x: D(x["bullseye"]))
    sensitivity = {
        v["name"]: {
            "at_central": score(d, v["outcomes"], best["answer"]),
            "preferred": max(
                (score(d, v["outcomes"], a) for a in d["candidate_answers"]),
                key=lambda x: D(x["expected_displayed_payout_at_1000"]),
            ),
        }
        for v in variants
    }
    result = {
        "question_id": d["question_id"],
        "central_best_expected_payout": best,
        "central_best_bullseye": bestbull,
        "sensitivity": sensitivity,
        "candidate_domain": d["candidate_answers"],
        "normalization": {
            "central": str(sum(D(x["probability"]) for x in central)),
            **{
                v["name"]: str(sum(D(x["probability"]) for x in v["outcomes"]))
                for v in variants
            },
        },
    }
    (P / "candidate-review.json").write_text(json.dumps(result, indent=2))
    print(
        json.dumps(
            {
                "question": d["question_id"],
                "atoms": len(central),
                "variants": len(variants),
                "best": best,
            },
            indent=2,
        )
    )
