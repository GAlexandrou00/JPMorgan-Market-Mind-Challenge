"""Portable deterministic Q04-Q06 physical laws; scoring is downstream."""

import json, math
from pathlib import Path
from decimal import Decimal, localcontext
import numpy as np
from scipy.stats import norm, t, betabinom

P = Path(__file__).resolve().parent
D = json.loads((P / "research-data.json").read_text())


def points(values, probs):
    with localcontext() as ctx:
        ctx.prec = 80
        p = [Decimal(format(float(x), ".17g")) for x in probs]
        p[max(range(len(p)), key=p.__getitem__)] += Decimal(1) - sum(p)
        return [
            {"value": str(v), "probability": str(w)} for v, w in zip(values, p) if w > 0
        ]


def score_float(vals, probs, answers, bull, partial, payout):
    vals = np.asarray(vals)
    probs = np.asarray(probs)
    cum = np.r_[0, np.cumsum(probs)]

    def mass(tol):
        return (
            cum[np.searchsorted(vals, answers + tol, side="right")]
            - cum[np.searchsorted(vals, answers - tol, side="left")]
        )

    b = mass(bull)
    h = mass(partial)
    e = b * payout[0] + (h - b) * payout[1]
    i = int(np.argmax(e))
    return {
        "answer": float(answers[i]),
        "bullseye": float(b[i]),
        "partial_only": float(h[i] - b[i]),
        "miss": float(1 - h[i]),
        "gross_multiplier": float(e[i]),
        "index": i,
    }


q = D["question_id"]
variants = []
diag = {}
tree = {}
if q == "Q04":
    anchor = D["anchor"]
    weights = D["empirical_changes"]

    def cdf(z, spec):
        z = np.asarray(z, dtype=float)
        out = np.zeros_like(z)
        for window, w, bw in spec.get("empirical", []):
            changes = np.array(weights[str(window)])
            out += w * np.mean(
                norm.cdf((z[:, None] - anchor - changes[None, :]) / bw), axis=1
            )
        for w, mu, sd in spec.get("normal", []):
            out += w * norm.cdf((z - anchor - mu) / sd)
        for w, mu, scale, df in spec.get("student", []):
            out += w * t.cdf((z - anchor - mu) / scale, df)
        return out

    vals = np.r_[90000, np.arange(95000, 113001), 120000].astype(int)
    edges = (np.arange(94999, 113001) + 0.5) / 100
    answers = np.arange(98000, 110001)
    all_laws = {}
    reviews = {}
    for name, spec in D["scenarios"].items():
        c = cdf(edges, spec)
        zero = float(cdf(np.array([0.0]), spec)[0])
        c = (c - zero) / (1 - zero)
        probs = np.r_[c[0], np.diff(c), 1 - c[-1]]
        law = points([format(v / 100, ".2f") for v in vals], probs)
        all_laws[name] = law
        r = score_float(vals, probs, answers, 570, 1000, [2.5, 1.75])
        r["answer"] = format(r["answer"] / 100, ".2f")
        r.pop("index")
        bound = (
            max(
                float(cdf(np.array([990.005]), spec)[0]),
                1 - float(cdf(np.array([1089.995]), spec)[0]),
            )
            * 2.5
        )
        r["outside_candidate_domain_max_gross_bound"] = bound
        r["global_optimum_proved_under_model"] = bound < r["gross_multiplier"]
        reviews[name] = r
    central = all_laws.pop("central")
    variants = [{"name": n, "outcomes": l} for n, l in all_laws.items()]
    candidates = set(range(98000, 110001, 50))
    for r in reviews.values():
        a = int(Decimal(r["answer"]) * 100)
        candidates.update(range(a - 15, a + 16))
    candidates = [format(x / 100, ".2f") for x in sorted(candidates)]
    diag = {
        "anchor": anchor,
        "anchor_date": D["anchor_date"],
        "sessions": 8,
        "empirical_windows": {
            w: {
                "n": len(v),
                "mean": float(np.mean(v)),
                "sample_sd": float(np.std(v, ddof=1)),
            }
            for w, v in weights.items()
        },
        "source_full_cent_search": reviews,
        "tail_buckets": {
            "lower": {"representative": 900, "contains": "0<=Y<949.995"},
            "upper": {"representative": 1200, "contains": "Y>=1130.005"},
            "exact_scoring_answer_domain": [980, 1100],
            "moments_identified": False,
        },
        "parameter_status": "Empirical changes measured; regimes, bandwidths and forward scenario weights judgmental.",
    }
    tree = D["scenarios"]
elif q == "Q05":
    laws = {}
    for name, spec in D["scenarios"].items():
        p = np.zeros(5)
        for label, weight, conditional in spec["paths"]:
            p += weight * np.array(conditional)
        laws[name] = points(range(5, 10), p)
    central = laws.pop("central")
    variants = [{"name": n, "outcomes": l} for n, l in laws.items()]
    candidates = [str(x) for x in range(5, 10)]
    tree = D["scenarios"]
    diag = {
        "vote_history": D["vote_history"],
        "unanimous_count": 8,
        "meetings_with_published_votes": 11,
        "void_probability": D["void_probability"],
        "numeric_pmf_is_conditional_on_nonvoid": True,
        "void_probability_stresses": D["void_stresses"],
        "void_payout_rule": "UNKNOWN; evaluate zero return central and refund alternative; do not call void miss",
        "current_market_anchor": "Secondary post-CPI82-85% hike; fresh primary futures not acquired.",
    }
elif q == "Q06":

    def law(spec, tenths=False):
        mass = {}
        for n0, k0, w0 in D["known_pairs"]:
            for n, wn in D["final_denominators"]:
                f = np.arange(n - n0 + 1)
                p = np.zeros(len(f))
                for w, mean, kappa in spec:
                    p += w * betabinom.pmf(f, n - n0, mean * kappa, (1 - mean) * kappa)
                raw = 100 * (k0 + f) / n
                result = np.floor(raw * (10 if tenths else 1) + 0.5) / (
                    10 if tenths else 1
                )
                for y, prob in zip(result, p):
                    mass[format(y, ".1f")] = (
                        mass.get(format(y, ".1f"), 0) + float(prob) * w0 * wn
                    )
        vs = sorted(mass, key=float)
        return points(vs, [mass[v] for v in vs])

    central = law(D["scenarios"]["central"])
    variants = [
        {"name": n, "outcomes": law(s)}
        for n, s in D["scenarios"].items()
        if n != "central"
    ]
    variants.append(
        {
            "name": "publication_tenths_instead_of_printed_integer",
            "outcomes": law(D["scenarios"]["central"], True),
        }
    )
    saved_denominators = D["final_denominators"]
    D["final_denominators"] = D["denominator_stress"]
    variants.append(
        {
            "name": "earlier_cutoff_350_reporters",
            "outcomes": law(D["scenarios"]["central"]),
        }
    )
    D["final_denominators"] = saved_denominators
    candidates = [format(x / 10, ".1f") for x in range(0, 1001)]
    diag = {
        "known_pairs": D["known_pairs"],
        "final_denominators": D["final_denominators"],
        "report_rounding": "Nearest whole percentage in inspected primary history; output one decimal for input grid",
        "exact_forecast_error_sample_count": 0,
        "historical_two_week_paths": [
            ["2023-10-20", 73, "2023-11-03", 82],
            ["2024-10-25", 75, "2024-11-08", 75],
            ["2025-10-24", 87, "2025-11-07", 82],
        ],
        "counts_are_rounding_proxies": True,
    }
    tree = D["scenarios"]
else:
    raise ValueError(q)
out = {
    "question_id": q,
    "candidate_answers": candidates,
    "assumptions": D["assumptions"],
    "outcomes": central,
    "variants": variants,
    "diagnostics": diag,
    "scenario_tree": tree,
    "data_cutoff": D["cutoff"],
}
(P / "model-output.json").write_text(json.dumps(out, indent=2) + "\n")
print(
    json.dumps(
        {
            "question_id": q,
            "atoms": len(central),
            "variants": len(variants),
            "candidates": len(candidates),
            "sum": str(sum(Decimal(x["probability"]) for x in central)),
            "diagnostics": diag,
        },
        indent=2,
    )
)
