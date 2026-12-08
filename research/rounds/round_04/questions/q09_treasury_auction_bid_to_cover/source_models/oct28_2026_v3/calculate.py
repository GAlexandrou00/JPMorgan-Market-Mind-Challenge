"""Frozen Q09 matched-newissue source recipe. Read/write analytical artifacts only."""

from pathlib import Path
from decimal import Decimal as D, localcontext
import math, json, statistics
from scipy import stats

P = Path(__file__).resolve().parent


def distribution(d, spec):
    family = spec["family"]
    w = spec.get("window", 20)
    ys = [float(x["bid_to_cover"]) for x in d["history"][-w:]]
    m = statistics.mean(ys)
    s = statistics.stdev(ys) * math.sqrt(1 + 1 / w) * spec.get("scale_multiplier", 1)
    df = w - 1
    if family == "normal_mixture":
        components = [(c["weight"], c["mean"], c["sd"]) for c in spec["components"]]
        cdf = lambda x: sum(a * stats.norm.cdf((x - b) / c) for a, b, c in components)
        sf = lambda x: sum(a * stats.norm.sf((x - b) / c) for a, b, c in components)
    elif family == "old_mixture":
        prior = [
            float(x["bid_to_cover"]) for x in d["history"] if x["date"] >= "2021-01-01"
        ]
        hm = statistics.mean(prior)
        hs = statistics.stdev(prior) * math.sqrt(1 + 1 / len(prior))
        components = [(0.65, hm, hs), (0.25, 2.64, 0.13), (0.10, 2.30, 0.18)]
        cdf = lambda x: sum(a * stats.norm.cdf((x - b) / c) for a, b, c in components)
        sf = lambda x: sum(a * stats.norm.sf((x - b) / c) for a, b, c in components)
    elif family == "kde":
        bw = max(spec["bandwidth_floor"], 0.9 * statistics.stdev(ys) * w ** (-0.2))
        cdf = lambda x: sum(stats.norm.cdf((x - v) / bw) for v in ys) / w
        sf = lambda x: sum(stats.norm.sf((x - v) / bw) for v in ys) / w
    else:
        if family == "t_explicit":
            m = spec["mean"]
            s = spec["scale"]
            df = spec["df"]
        if family == "normal":
            cdf = lambda x: stats.norm.cdf((x - m) / s)
            sf = lambda x: stats.norm.sf((x - m) / s)
        else:
            cdf = lambda x: stats.t.cdf((x - m) / s, df=df)
            sf = lambda x: stats.t.sf((x - m) / s, df=df)
    norm = float(sf(0.005))
    vv = [D(i) / 100 for i in range(1, 1001)]
    pp = []
    for v in vv:
        lo = float(v - D(".005"))
        hi = float(v + D(".005"))
        p = (
            (float(sf(lo)) - float(sf(hi)))
            if lo >= m
            else (float(cdf(hi)) - float(cdf(lo)))
        )
        pp.append(D(str(max(0, p / norm))))
    vv.append(D(20))
    pp.append(D(str(float(sf(10.005)) / norm)))
    with localcontext() as ctx:
        ctx.prec = 90
        ss = sum(pp)
        pp = [x / ss for x in pp]
        pp[max(range(len(pp)), key=pp.__getitem__)] += D(1) - sum(pp)
        pivot = max(range(len(pp)), key=pp.__getitem__)
        # Place largest atom last: existing exact-sum validation then sees the same summation order as normalization, preserving tiny tails.
        order = [i for i in range(len(pp)) if i != pivot] + [pivot]
        pp[pivot] = D(1) - sum(pp[i] for i in order[:-1])
        outcomes = [
            dict(value=str(vv[i]), probability=str(pp[i])) for i in order if pp[i] > 0
        ]
    return outcomes, {
        "family": family,
        "n": w,
        "mean": m,
        "scale": s,
        "df": df,
        "positive_normalization": norm,
    }


def score(o, a):
    with localcontext() as ctx:
        ctx.prec = 90
        p = [D(0)] * 3
        for x in o:
            z = abs(D(x["value"]) - D(a))
            p[0 if z <= D(".04") else 1 if z <= D(".12") else 2] += D(x["probability"])
        return {
            "answer": a,
            "bullseye": str(p[0]),
            "partial_only": str(p[1]),
            "miss": str(p[2]),
            "partial_or_better": str(p[0] + p[1]),
            "expected_displayed_payout_at_1000": str(3000 * p[0] + 2000 * p[1]),
        }


if __name__ == "__main__":
    d = json.loads((P / "research-data.json").read_text())
    central, diagnostics = distribution(d, {"family": "t", "window": d["window"]})
    variants = []
    for name, spec in d["stress_specs"].items():
        o, diag = distribution(d, spec)
        variants.append(
            dict(
                name=name,
                outcomes=o,
                interpretation="Full model alternative; no fitted model weight or confidence-interval interpretation.",
                diagnostics=diag,
            )
        )
    out = dict(
        question_id="Q09",
        candidate_answers=d["candidate_answers"],
        assumptions=d["assumptions"],
        outcomes=central,
        variants=variants,
        diagnostics=diagnostics,
        scenario_tree=[
            dict(
                path="Matched-newissue20-observation posterior predictive law", weight=1
            )
        ],
    )
    (P / "model-output.json").write_text(json.dumps(out, separators=(",", ":")) + "\n")
    scores = [score(central, a) for a in d["candidate_answers"]]
    best = max(scores, key=lambda r: D(r["expected_displayed_payout_at_1000"]))
    review = {
        "central_best": best,
        "stress_at_central": {
            v["name"]: score(v["outcomes"], best["answer"]) for v in variants
        },
        "stress_preferred": {
            v["name"]: max(
                (score(v["outcomes"], a) for a in d["candidate_answers"]),
                key=lambda r: D(r["expected_displayed_payout_at_1000"]),
            )
            for v in variants
        },
    }
    (P / "candidate-review.json").write_text(json.dumps(review, indent=2))
    print(
        json.dumps(
            {"best": best, "diagnostics": diagnostics, "variants": len(variants)},
            indent=2,
        )
    )
