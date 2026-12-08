"""Real EIA spot-proxy weekly ranges, retrospective baselines and declared judgment mixture."""

from pathlib import Path
from decimal import Decimal as D, ROUND_HALF_UP
from datetime import datetime, timedelta, timezone
from collections import defaultdict
import re, html, json, csv, statistics, math, hashlib, sys, shutil

ROOT = Path(__file__).resolve().parent
NOW = datetime.now(timezone.utc).isoformat()


def parse(name):
    raw = (ROOT / (name + ".html")).read_text()
    out = {}
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", raw, re.S | re.I):
        td = [
            html.unescape(re.sub("<[^>]+>", "", x)).strip()
            for x in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S | re.I)
        ]
        if len(td) != 6:
            continue
        m = re.match(r"(\d{4}) (\w{3})-\s*(\d+) to", td[0])
        if not m:
            continue
        date = datetime.strptime(" ".join(m.groups()), "%Y %b %d").date()
        for i, v in enumerate(td[1:]):
            if re.fullmatch(r"-?\d+\.\d+", v):
                out[date + timedelta(days=i)] = D(v)
    return out


b, w = parse("brent"), parse("wti")
paired = {
    t: b[t] - w[t]
    for t in sorted(b.keys() & w.keys())
    if t.isoformat() >= "2012-01-01" and t.isoformat() <= "2026-10-06"
}
with (ROOT / "paired-spot-prices.csv").open("w") as f:
    wr = csv.writer(f)
    wr.writerow(["date", "eia_brent_spot", "eia_wti_spot", "spot_spread"])
    wr.writerows((t, b[t], w[t], s) for t, s in paired.items())
weeks = []
excluded = []
start = datetime(2012, 1, 2).date()
while start <= datetime(2026, 9, 28).date():
    ds = [start + timedelta(days=i) for i in range(5)]
    if all(d in paired for d in ds):
        ss = [paired[d] for d in ds]
        inc = [ss[i + 1] - ss[i] for i in range(4)]
        path = [D(0)]
        for z in inc:
            path.append(path[-1] + z)
        y = max(ss) - min(ss)
        assert y == max(path) - min(path)
        weeks.append(
            {
                "monday": str(start),
                "friday": str(ds[-1]),
                "range": str(y),
                "spreads": list(map(str, ss)),
                "increments": list(map(str, inc)),
            }
        )
    else:
        excluded.append(
            {
                "monday": str(start),
                "reason": "missing one or more dated spot observations; no filling",
            }
        )
    start += timedelta(days=7)
(ROOT / "weekly-spot-ranges.json").write_text(
    json.dumps({"weeks": weeks, "excluded": excluded}, indent=2) + "\n"
)
vals = [D(x["range"]) for x in weeks]


def med(xs):
    return D(str(statistics.median(xs)))


def quant(xs, p):
    return sorted(xs)[max(0, math.ceil(float(p) * len(xs)) - 1)]


folds = []
# Thursday before target; assumed eight-calendar-day availability buffer, not a vintage audit.
for i, target in enumerate(weeks):
    cutoff = datetime.fromisoformat(target["monday"]).date() - timedelta(days=4)
    train = [
        x
        for x in weeks[:i]
        if datetime.fromisoformat(x["friday"]).date() <= cutoff - timedelta(days=8)
    ]
    if len(train) < 104:
        continue
    ts = [D(x["range"]) for x in train]
    actual = D(target["range"])
    preds = {
        "expanding_median": med(ts),
        "recent26_median": med(ts[-26:]),
        "recent52_median": med(ts[-52:]),
        "recent104_median": med(ts[-104:]),
    }
    # Enumerating complete four-increment vectors has exactly the empirical range law; no MC noise needed.
    reconstructed = []
    for x in train[-52:]:
        path = [D(0)]
        for z in x["increments"]:
            path.append(path[-1] + D(z))
        reconstructed.append(max(path) - min(path))
    assert reconstructed == ts[-52:]
    preds["four_increment_block_enumeration52"] = med(reconstructed)
    folds.append(
        {
            "target": target["monday"],
            "cutoff": str(cutoff),
            "latest_training_friday": train[-1]["friday"],
            "train_count": len(train),
            "actual": str(actual),
            "predictions": {k: str(v) for k, v in preds.items()},
        }
    )
metrics = {}
for k in folds[0]["predictions"]:
    es = [float(D(f["predictions"][k]) - D(f["actual"])) for f in folds]
    metrics[k] = {
        "n": len(es),
        "mae": statistics.mean(abs(x) for x in es),
        "rmse": math.sqrt(statistics.mean(x * x for x in es)),
        "prediction_minus_actual_bias": statistics.mean(es),
    }
# Original data are cash prices; direct settlement-fit validation deliberately remains false.
pre2026 = [D(x["range"]) for x in weeks if x["monday"] < "2026-01-01"]
recent = [D(x["range"]) for x in weeks[-26:]]
# Declared physical proposal:20%pre2026 spot proxy;5%recent spot stress;65% triangular judgment(0.5,mode2,upper6);10%uniform tail6-12.
weights = defaultdict(D)
for x in pre2026:
    weights[x] += D(".2") / D(len(pre2026))
for x in recent:
    weights[x] += D(".05") / D(len(recent))
tri = []
for cent in range(50, 601):
    y = D(cent) / 100
    raw = (y - D(".5")) / D("1.5") if y <= 2 else (D("6") - y) / D(4)
    tri.append((y, max(D(0), raw)))
total = sum(v for _, v in tri)
for x, v in tri:
    weights[x] += D(".65") * v / total
for cent in range(600, 1201):
    weights[D(cent) / 100] += D(".1") / D(601)
# Tiny Decimal residual absorbs into the largest mass, maintaining exact normalization.
pivot = max(weights, key=weights.get)
weights[pivot] = 1 - sum(v for k, v in weights.items() if k != pivot)
assert sum(weights.values()) == 1
sys.dont_write_bytecode = True
from marketmind.models import PayoutDefinition
from marketmind.scoring import distribution_band_probabilities
from marketmind.forecasting.distributions import DiscreteDistribution

payout = PayoutDefinition(D(1000), D(".20"), D(".35"), D(2500), D(1750), D(0))
dist = DiscreteDistribution(
    tuple(sorted(weights)), tuple(weights[x] for x in sorted(weights))
)
candidates = []
for c in range(0, 2001):
    a = D(c) / 100
    p = distribution_band_probabilities(dist, a, payout)
    amount = p[0] * 2500 + p[1] * 1750
    candidates.append(
        {
            "answer": str(a),
            "bullseye": str(p[0]),
            "partial_only": str(p[1]),
            "miss": str(p[2]),
            "displayed_amount_at1000": str(amount),
        }
    )
best = max(candidates, key=lambda x: D(x["displayed_amount_at1000"]))
bull = max(candidates, key=lambda x: D(x["bullseye"]))
mean = sum(x * weights[x] for x in weights)
report = {
    "created_at": NOW,
    "kind": "real_primary_spot_proxy_analysis_not_settlement_backtest",
    "pair_count": len(paired),
    "last_observation": str(max(paired)),
    "weekly_complete_count": len(weeks),
    "weekly_excluded_count": len(excluded),
    "proxy_stats": {
        "all_median": str(med(vals)),
        "all_mean": str(sum(vals) / len(vals)),
        "pre2026_n": len(pre2026),
        "pre2026_median": str(med(pre2026)),
        "recent26_median": str(med(recent)),
        "recent26_90percent": str(quant(recent, 0.9)),
        "last5weeks": weeks[-5:],
    },
    "fold_count": len(folds),
    "metrics": metrics,
    "folds": folds,
    "block_result": "Exact four-increment full-block enumeration equals empirical range distribution on identical52 training weeks; no extra independent information or superiority.",
    "distribution_mean": str(mean),
    "distribution_quantiles": {
        str(p): str(dist.quantile(D(str(p)))) for p in [0.05, 0.1, 0.5, 0.9, 0.95]
    },
    "maximum_displayed_amount_candidate": best,
    "maximum_bullseye_candidate": bull,
    "candidate_grid": "0.00to20.00 inclusive0.01; extends beyond main support, not global allocation optimizer",
    "limitations": [
        "Spot FOB cash assessments, NOT ICE/CME settlements or validated continuous futures.",
        "Current-vintage downloaded history, not archived real-time publication vintages; retrospective comparison only.",
        "Eight-day availability buffer assumed, not proven for each record.",
        "Incomplete spot-holiday weeks dropped; target exchange holiday may still have five settlements.",
        "No contract rolls in cash series; cannot validate futures roll/correction dates.",
        "Physical mixture65percent triangular/10percent tail explicitly judgmental, not backtested or calibrated.",
    ],
}
(ROOT / "calculation-results.json").write_text(json.dumps(report, indent=2) + "\n")
(ROOT / "candidate-grid.json").write_text(json.dumps(candidates, indent=2) + "\n")
proposal = {
    "question_id": "Q05",
    "version": "q05-completion-20261007-v1",
    "status": "READY_FOR_RESEARCH_REVIEW_WITH_PROXY_LIMITATIONS",
    "approval_recorded": False,
    "information_cutoff_utc": NOW,
    "target_contract_assumption": {
        "Brent": "ICE December2026",
        "WTI": "NYMEX November2026",
        "front_month": "nearest unexpired throughout five dated sessions",
    },
    "target_dates": [
        "2026-10-12",
        "2026-10-13",
        "2026-10-14",
        "2026-10-15",
        "2026-10-16",
    ],
    "forecast_proposal": best["answer"],
    "unit": "USD_per_barrel",
    "probabilities": {k: best[k] for k in ["bullseye", "partial_only", "miss"]},
    "displayed_amount_at_reference_stake": best["displayed_amount_at1000"],
    "distribution_mean": str(mean),
    "distribution_median": str(dist.quantile(D(".5"))),
    "physical_distribution": [
        {"value": str(x), "weight": str(weights[x])} for x in sorted(weights)
    ],
    "mixture_weights": {
        "pre2026_spot_weekly_ranges": ".20",
        "latest26_spot_weekly_ranges": ".05",
        "current_futures_range_triangular_judgment": ".65",
        "uniform6to12_tail_reserve": ".10",
    },
    "triangular_judgment": {
        "lower": ".5",
        "mode": "2",
        "upper": "6",
        "grid": ".01",
        "rationale": "Moderate futures spread movement with substantial supply/news and basis uncertainty; parameters explicit judgment, no proxy calibration.",
    },
    "reference_stake": "1000",
    "confidence": None,
    "stake": None,
    "submission": None,
    "exact_settlement_history_acquired": False,
    "exact_target_validated": False,
    "accepted_limitations": report["limitations"],
    "data_artifacts": [
        "brent.html",
        "wti.html",
        "paired-spot-prices.csv",
        "weekly-spot-ranges.json",
    ],
    "code_artifact": "calculate.py",
    "calculation_artifact": "calculation-results.json",
    "human_acceptance_needed": [
        "nearest-unexpired definition",
        "proxy mismatch and no exact-target calibration",
        "judgment triangular and tail values/weights",
        "unconfirmed lock and correction precedence",
    ],
}
(ROOT / "proposal.json").write_text(json.dumps(proposal, indent=2) + "\n")
print(
    json.dumps(
        {
            k: report[k]
            for k in [
                "pair_count",
                "weekly_complete_count",
                "weekly_excluded_count",
                "proxy_stats",
                "fold_count",
                "metrics",
                "distribution_mean",
                "distribution_quantiles",
                "maximum_displayed_amount_candidate",
                "maximum_bullseye_candidate",
            ]
        },
        indent=2,
    )
)
