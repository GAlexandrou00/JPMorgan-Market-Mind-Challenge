"""Q04 research model; finite integer PMFs, no official decision writer.
Uses only saved primary Treasury observations. Mixture and tail choices are judgments.
"""

import json, math, hashlib
from pathlib import Path
from collections import defaultdict
from datetime import datetime, timedelta
from statistics import median, mean, stdev
from decimal import Decimal

P = Path(__file__).parent
raw = (P / "treasury-history.json").read_bytes()
rows = json.loads(raw)["rows"]
for r in rows:
    r["dt"] = datetime.strptime(r["date"], "%m/%d/%Y").date()
    r["spread"] = int((Decimal(r["y10"]) - Decimal(r["y2"])) * 100)
    assert r["spread"] == r["spread_bps"]
rows.sort(key=lambda r: r["dt"])
groups = defaultdict(list)
for r in rows:
    if r["dt"].weekday() < 5:
        groups[r["dt"] - timedelta(days=r["dt"].weekday())].append(r)
weeks = []
for monday, a in sorted(groups.items()):
    if len(a) != 5 or [x["dt"].weekday() for x in a] != list(range(5)):
        continue
    origin = monday - timedelta(
        days=6
    )  # previous calendar Tuesday, current complete-data lead
    pre = [r for r in rows if r["dt"] <= origin]
    if len(pre) < 21:
        continue
    changes = [
        pre[i]["spread"] - pre[i - 1]["spread"] for i in range(len(pre) - 20, len(pre))
    ]
    weeks.append(
        {
            "monday": str(monday),
            "origin": str(origin),
            "range": max(r["spread"] for r in a) - min(r["spread"] for r in a),
            "pre20_sd": stdev(changes),
        }
    )
cut = median([w["pre20_sd"] for w in weeks])
ordinary = [w["range"] for w in weeks if w["pre20_sd"] < cut]
elevated = [w["range"] for w in weeks if w["pre20_sd"] >= cut]
allranges = [w["range"] for w in weeks]
K = [(-2, 1 / 9), (-1, 2 / 9), (0, 3 / 9), (1, 2 / 9), (2, 1 / 9)]


def empirical(vals, smooth=True, scale=1):
    out = defaultdict(float)
    for v in vals:
        center = int(Decimal(str(v * scale)).quantize(Decimal("1")))
        for delta, p in K if smooth else [(0, 1)]:
            out[max(0, center + delta)] += p / len(vals)
    return dict(out)


def tail():
    # Conditional shock tail21+; exponential/geometric physical judgment, not fit.
    q = math.exp(-1 / 12)
    out = {v: (1 - q) * q ** (v - 21) for v in range(21, 1001)}
    total = sum(out.values())
    return {v: p / total for v, p in out.items()}


def mix(weights, scale=1, smooth=True):
    components = [
        empirical(ordinary, smooth, scale),
        empirical(elevated, smooth, scale),
        tail(),
    ]
    out = defaultdict(float)
    for weight, component in zip(weights, components):
        for v, p in component.items():
            out[v] += weight * p
    assert abs(sum(out.values()) - 1) < 1e-10
    return dict(out)


def outcomes(pmf):
    return [{"value": str(v), "probability": p} for v, p in sorted(pmf.items())]


def quantile(pmf, q):
    total = 0
    for v, p in sorted(pmf.items()):
        total += p
        if total >= q - 1e-12:
            return v
    return max(pmf)


def metric(pmf, x):
    b = sum(p for v, p in pmf.items() if abs(Decimal(x) - Decimal(v)) <= Decimal("1.6"))
    pa = sum(
        p for v, p in pmf.items() if Decimal("1.6") < abs(Decimal(x) - Decimal(v)) <= 5
    )
    ev = 3000 * b + 2000 * pa
    variance = 9000000 * b + 4000000 * pa - ev * ev
    return {
        "answer": str(x),
        "p_bullseye": b,
        "p_partial_only": pa,
        "p_miss": 1 - b - pa,
        "expected_displayed_coins_at1000": ev,
        "displayed_payout_variance": variance,
    }


def summary(pmf):
    mu = sum(v * p for v, p in pmf.items())
    out = {
        "mean_bps": mu,
        "variance_bps2": sum(p * (v - mu) ** 2 for v, p in pmf.items()),
        "quantiles": {str(q): quantile(pmf, q) for q in [0.05, 0.1, 0.5, 0.9, 0.95]},
        "tail_probability_above100": sum(p for v, p in pmf.items() if v > 100),
    }
    grid = [metric(pmf, x) for x in range(1, 101)]
    out["best_candidate"] = max(
        grid, key=lambda r: r["expected_displayed_coins_at1000"]
    )
    out["candidate_grid"] = grid
    return out


variant_specs = [
    ("main", [0.45, 0.50, 0.05], 1, True),
    ("ordinary_dominates", [0.80, 0.18, 0.02], 1, True),
    ("elevated_dominates", [0.35, 0.55, 0.10], 1, True),
    ("volatility_up25percent", [0.45, 0.50, 0.05], 1.25, True),
    ("volatility_down20percent", [0.45, 0.50, 0.05], 0.8, True),
    ("tail15percent", [0.55, 0.30, 0.15], 1, True),
    ("unsmoothed", [0.45, 0.50, 0.05], 1, False),
]
variants = []
for name, weights, scale, smooth in variant_specs:
    pmf = mix(weights, scale, smooth)
    variants.append(
        {
            "name": name,
            "weights": dict(zip(["ordinary", "elevated", "shock"], weights)),
            "scale": scale,
            "smoothing": smooth,
            "outcomes": outcomes(pmf),
            "summary": summary(pmf),
        }
    )
recent = empirical(allranges[-10:])
t = tail()
pmf = {v: 0.95 * recent.get(v, 0) + 0.05 * t.get(v, 0) for v in set(recent) | set(t)}
variants.append(
    {
        "name": "recent10_only_plus_tail",
        "weights": {"recent10": 0.95, "shock": 0.05},
        "outcomes": outcomes(pmf),
        "summary": summary(pmf),
    }
)
main = variants[0]
pre = [r["spread"] for r in rows]
sd = stdev([pre[i] - pre[i - 1] for i in range(len(pre) - 20, len(pre))])
out = {
    "question_id": "Q04",
    "cutoff": "2026-10-14T18:22:30Z",
    "classification": "research_model_proposal_not_official_forecast",
    "outcomes": main["outcomes"],
    "variants": variants[1:],
    "candidate_answers": [str(x) for x in range(1, 101)],
    "summary": main["summary"],
    "conditional_components": {
        "ordinary": {
            "pre_origin_sd_below": cut,
            "n": len(ordinary),
            "ranges": ordinary,
            "outcomes": outcomes(empirical(ordinary)),
        },
        "elevated": {
            "pre_origin_sd_at_or_above": cut,
            "n": len(elevated),
            "ranges": elevated,
            "outcomes": outcomes(empirical(elevated)),
        },
        "shock": {
            "weight": 0.05,
            "conditional_mean_bps": sum(v * p for v, p in tail().items()),
            "outcomes": outcomes(tail()),
        },
    },
    "main_weights": {"ordinary": 0.45, "elevated": 0.50, "shock": 0.05},
    "history": {
        "rows": len(rows),
        "eligible_weeks": len(weeks),
        "last_observation": str(rows[-1]["dt"]),
        "weekly_records": weeks,
        "current20_change_sd_bps": sd,
        "allranges_median": median(allranges),
        "allranges_mean": mean(allranges),
        "sha256": hashlib.sha256(raw).hexdigest(),
    },
    "new_evidence": [
        {
            "date": "2026-10-14",
            "claim": "BLS headline0.6%MoM3.7%YoY;core0.3%MoM2.6%YoY",
            "source": "https://www.bls.gov/news.release/archives/cpi_10142026.htm",
        },
        {"date": "2026-10-13", "claim": "Treasury2Y4.79/10Y5.21, spread42bps"},
        {
            "date": "2026-10-14",
            "claim": "Schwab09:11ET reports coreabove0.2%consensus,2Y4.89 and10Y5.30 intraday; not official synchronized par close",
        },
    ],
    "assumptions": [
        "Published integer1bp Treasury output used; working1.6/5bps inclusive bands",
        "Regime components split by antecedent20-session spread-change sd median, not future range",
        "Mixture45/50/5 are researcher judgments: ordinary calendar but hot-CPI persistence risk; not Bayesian estimated probabilities",
        "Triangular integer kernel +/-2bps weights1,2,3,2,1 over9 counters sparse empirical spikes, judgmental not calibrated",
        "Shocktail21+ geometric decay scale12bps to1000, missing beyond1000 aboutexp(-980/12) renormalized, not physical upperbound",
        "All branches averaged; no stake/confidence assigned",
    ],
    "limitations": [
        "One-year current-vintage history only; antecedentvolatility available-time assumed",
        "No out-of-sample model validation; weights/kernel/shocktail judgmental",
        "OfficialOct14 parclose unavailable atcutoff; intraday dealerquote context only",
        "Calendar excludes majorCPI/FOMC/GDPfromtargetweek but is not exhaustive",
        "WholeintegerPMF assumes printedTreasury precision; resolverextra decimal unknown",
        "DisplayEV is not profit; gross/profitmechanics unknown",
    ],
    "status": "READY_FOR_DISCUSSION",
}
(P / "model-output.json").write_text(json.dumps(out, indent=2))
print(
    json.dumps(
        {
            "history": {
                k: v for k, v in out["history"].items() if k != "weekly_records"
            },
            "main": {k: v for k, v in main["summary"].items() if k != "candidate_grid"},
            "variants": [
                {
                    "name": v["name"],
                    "best": v["summary"]["best_candidate"],
                    "answer8": metric(
                        {int(x["value"]): x["probability"] for x in v["outcomes"]}, 8
                    ),
                }
                for v in variants[1:]
            ],
        },
        indent=2,
    )
)
