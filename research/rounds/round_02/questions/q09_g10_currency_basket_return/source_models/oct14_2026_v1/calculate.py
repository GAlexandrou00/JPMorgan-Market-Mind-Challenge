"""Reproducible Q09 proxy research. No network, production state, or approvals."""

from pathlib import Path
import xml.etree.ElementTree as ET
import datetime as dt
import json, math, statistics as st, hashlib
from decimal import Decimal, ROUND_HALF_UP
from collections import defaultdict

P = Path(__file__).resolve().parent
CURRENCIES = ["EUR", "JPY", "GBP", "CHF", "CAD", "AUD", "NZD", "SEK", "NOK"]
CUTOFF = dt.date(2026, 10, 14)
rows = {}
for e in ET.parse(P / "ecb-history.xml").iter():
    if "time" not in e.attrib:
        continue
    date = dt.date.fromisoformat(e.attrib["time"])
    if date > CUTOFF:
        continue
    q = {x.attrib["currency"]: float(x.attrib["rate"]) for x in e}
    q["EUR"] = 1.0
    if all(c in q for c in CURRENCIES + ["USD"]):
        rows[date] = [q["USD"] / q[c] for c in CURRENCIES]
weeks = []
excluded = 0
for end in sorted(rows):
    if end.weekday() != 4:
        continue
    start = end - dt.timedelta(days=7)
    required = [start] + [end - dt.timedelta(days=i) for i in range(5)]
    if not all(d in rows for d in required):
        excluded += 1
        continue
    vector = [100 * (a / b - 1) for a, b in zip(rows[end], rows[start])]
    weeks.append(
        {
            "start": start.isoformat(),
            "end": end.isoformat(),
            "vector": vector,
            "y": st.mean(vector),
        }
    )
assert all(w["end"] < "2026-10-16" for w in weeks)
ys = [w["y"] for w in weeks]


def crps(sample, y):
    s = sorted(sample)
    n = len(s)
    return sum(abs(v - y) for v in s) / n - sum(
        (2 * i - n + 1) * v for i, v in enumerate(s)
    ) / (n * n)


def quantile(v, q):
    s = sorted(v)
    return s[min(len(s) - 1, int(q * (len(s) - 1)))]


metrics = {}
folds = []
for i in range(max(520, len(ys) - 300), len(ys)):
    origin = dt.date.fromisoformat(weeks[i]["start"]) - dt.timedelta(days=2)
    eligible = [w["y"] for w in weeks[:i] if dt.date.fromisoformat(w["end"]) < origin]
    y = ys[i]
    record = {
        "origin": origin.isoformat(),
        "target_start": weeks[i]["start"],
        "target_end": weeks[i]["end"],
        "actual": y,
        "models": {},
    }
    for name, n, center in [
        ("expanding", len(eligible), False),
        ("recent52", 52, False),
        ("recent156", 156, False),
        ("recent520", 520, False),
        ("zero_centered156", 156, True),
    ]:
        sample = eligible[-n:]
        if center:
            sample = [x - st.mean(sample) for x in sample]
        pred = st.median(sample)
        lo, hi = quantile(sample, 0.1), quantile(sample, 0.9)
        record["models"][name] = {
            "prediction": pred,
            "error": pred - y,
            "crps": crps(sample, y),
            "coverage80": lo <= y <= hi,
            "train_n": len(sample),
        }
    record["models"]["zero_point"] = {"prediction": 0, "error": -y}
    folds.append(record)
for name in folds[0]["models"]:
    m = [f["models"][name] for f in folds]
    err = [x["error"] for x in m]
    metrics[name] = {
        "n": len(err),
        "mae": st.mean(abs(x) for x in err),
        "rmse": math.sqrt(st.mean(x * x for x in err)),
        "bias": st.mean(err),
    }
    if "crps" in m[0]:
        metrics[name].update(
            crps=st.mean(x["crps"] for x in m),
            coverage80=st.mean(x["coverage80"] for x in m),
        )


def cents(x):
    return int((Decimal(str(x)) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def mix(spec):
    masses = defaultdict(float)
    for weight, n, scale, shift, center in spec:
        sample = ys[-n:]
        mean = st.mean(sample) if center else 0
        for x in sample:
            masses[cents((x - mean) * scale + shift)] += weight / len(sample)
    z = sum(masses.values())
    return {k: v / z for k, v in sorted(masses.items())}


spec = [
    (0.60, 156, 1, 0, False),
    (0.25, 520, 1, 0, False),
    (0.10, 156, 1.6, -0.55, False),
    (0.05, 156, 1.6, 0.55, False),
]
raw = mix(spec)
neutral = mix([(0.75, 156, 1, 0, False), (0.25, 520, 1, 0, False)])


def transform(p, scale=1, shift=0):
    m = defaultdict(float)
    for k, v in p.items():
        m[cents(k / 100 * scale + shift)] += v
    return dict(sorted(m.items()))


def convolve(p, width):
    m = defaultdict(float)
    for k, v in p.items():
        for d in range(-width, width + 1):
            m[k + d] += v / (2 * width + 1)
    return dict(sorted(m.items()))


smoothed = convolve(raw, 15)
main = {
    k: 0.5 * raw.get(k, 0) + 0.5 * smoothed.get(k, 0)
    for k in sorted(set(raw) | set(smoothed))
}
variants = {
    "unsmoothed_scenario_empirical": raw,
    "neutral_empirical": neutral,
    "recent156_empirical": mix([(1, 156, 1, 0, False)]),
    "long520_empirical": mix([(1, 520, 1, 0, False)]),
    "zero_centered156": mix([(1, 156, 1, 0, True)]),
    "center_minus020": transform(main, shift=-0.2),
    "center_plus020": transform(main, shift=0.2),
    "volatility075": transform(main, scale=0.75),
    "volatility135": transform(main, scale=1.35),
    "proxy_clock_error010": convolve(raw, 10),
    "proxy_clock_error025": convolve(raw, 25),
    "geopolitical_weight025": mix(
        [
            (0.50, 156, 1, 0, False),
            (0.20, 520, 1, 0, False),
            (0.25, 156, 1.8, -0.55, False),
            (0.05, 156, 1.6, 0.55, False),
        ]
    ),
}
# Explicit unseen-event tail reserve: judgment, not inferred historical probability.
tail = defaultdict(float, {k: 0.95 * v for k, v in main.items()})
for k in list(range(-500, -199)) + list(range(200, 501)):
    tail[k] += 0.05 / 602
variants["unseen_tail_reserve005"] = dict(sorted(tail.items()))


def stats(p):
    mean = sum(k / 100 * v for k, v in p.items())
    var = sum((k / 100 - mean) ** 2 * v for k, v in p.items())
    qs = {}
    total = 0
    for k, v in p.items():
        total += v
        for q in [0.05, 0.1, 0.25, 0.5, 0.75, 0.9, 0.95]:
            if str(q) not in qs and total >= q:
                qs[str(q)] = f"{k / 100:.2f}"
    return {
        "mean_percent": mean,
        "variance_percent_squared": var,
        "sd_percent": math.sqrt(var),
        "quantiles_percent": qs,
        "support": [f"{min(p) / 100:.2f}", f"{max(p) / 100:.2f}"],
        "mass": sum(p.values()),
        "atoms": len(p),
    }


def score(p, a):
    b = sum(v for k, v in p.items() if abs(k - a) <= 26)
    partial = sum(v for k, v in p.items() if 26 < abs(k - a) <= 45)
    miss = 1 - b - partial
    ev = 2500 * b + 1750 * partial
    var = 2500**2 * b + 1750**2 * partial - ev**2
    return {
        "answer": f"{a / 100:.2f}",
        "bullseye": b,
        "partial_only": partial,
        "miss": miss,
        "expected_displayed_coins": ev,
        "displayed_coin_variance": var,
        "displayed_coin_sd": math.sqrt(max(0, var)),
    }


grid = list(range(min(main) - 45, max(main) + 46))
scores = [score(main, a) for a in grid]
best = max(scores, key=lambda r: r["expected_displayed_coins"])
bestbull = max(scores, key=lambda r: r["bullseye"])
rawbest = max(
    (score(raw, a) for a in grid), key=lambda r: r["expected_displayed_coins"]
)
candidates = sorted(
    set(
        [
            cents(best["answer"]),
            cents(bestbull["answer"]),
            cents(rawbest["answer"]),
            0,
            -50,
            -25,
            -10,
            10,
            25,
            50,
            cents(stats(main)["quantiles_percent"]["0.5"]),
        ]
    )
)


def outputpmf(p):
    return [{"value": f"{k / 100:.2f}", "probability": v} for k, v in p.items()]


new_evidence = [
    {
        "source": "https://www.bls.gov/news.release/archives/cpi_10142026.htm",
        "published_at": "2026-10-14T12:30:00Z",
        "claim": "September headline0.6%m/m3.7%y/y; core0.3%m/m2.6%y/y",
    },
    {
        "source": "https://mufgresearch.com/fx/fx-daily-snapshot-14-october-2026/",
        "published_at": "2026-10-14 (timeunknown; pre-release text)",
        "claim": "Coreconsensus0.2%m/m; analyst volatility/geopolitical concern, but scepticism about persistent inflation and full priced hikes",
    },
    {
        "source": "https://mufgresearch.com/fx/fx-daily-snapshot-13-october-2026/",
        "published_at": "2026-10-13",
        "claim": "JPY support/intervention and AUDrelative rates show differentiated nonUSD drivers",
    },
    {
        "source": "https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.xml",
        "published_at": None,
        "source_basis": "Retained ECB series; this calculation does not download new observations",
        "claim": "Genuine complete public ninecurrency history downloaded; last observation Oct14",
    },
]
limitations = [
    "ECB reference clock not WMR17NewYork; mismatch unmeasured",
    "Current-vintage retrospective data, historical availability unarchived",
    "Scenario scales/shifts/weights judgment, not backtested or calibrated",
    "No verified public WMR fixing history, no terminal access used",
    "Today CPI repricing occurs beforefuturestart; no mechanical inclusion of today return",
    "Historical holiday exclusions bias comparator; missingdays not filled",
    "Finite empirical tails: unseen-tail reserve sensitivity explicit",
    "Partial/bullseye inclusive rules assume existing local convention; actual boundary settlement unverified",
    "Gross vs profit payout unknown",
    "No true post-CPI option/rates snapshot acquired",
    "Historical 300fold diagnostics do not validate new scenario model",
]
out = {
    "question_id": "Q09",
    "primary_model": "scenario_mixture_half_uniform015_clock_sampling",
    "proposal_source_model": "top_level_outcomes",
    "created_at": dt.datetime.now(dt.timezone.utc).isoformat(),
    "information_cutoff": "2026-10-14T18:40:00Z",
    "units": "percent,positiveUSDweakness",
    "target_start": "2026-10-16T17:00:00-04:00",
    "target_end": "2026-10-23T17:00:00-04:00",
    "outcomes": outputpmf(main),
    "variants": [
        {
            "name": n,
            "outcomes": outputpmf(p),
            "stats": stats(p),
            "candidate_metrics": [score(p, a) for a in candidates],
        }
        for n, p in variants.items()
    ],
    "candidate_answers": [f"{a / 100:.2f}" for a in candidates],
    "candidate_metrics": [score(main, a) for a in candidates],
    "proposal": best,
    "maximum_bullseye_answer": bestbull,
    "stats": stats(main),
    "assumptions": {
        "scenario_weights": {
            "ordinary_recent156": 0.60,
            "broader_recent520": 0.25,
            "USDcontinuation_wider_shift_minus055": 0.10,
            "reversal_wider_shift_plus055": 0.05,
        },
        "scenario_scale": 1.6,
        "fixing_kernel": {
            "unchanged_weight": 0.5,
            "uniform_minus015_plus015_weight": 0.5,
            "judgment_not_measured": True,
        },
        "all_scenarios_averaged": True,
        "scenario_translation": "transform whole jointbasket weekly samples, not independently selected currency paths",
        "currency_order": CURRENCIES,
        "rounding": "round final basket half-up2dp; no intermediate rounding",
        "payout_reference": 1000,
        "bulk_data_sha256": hashlib.sha256(
            (P / "ecb-history.xml").read_bytes()
        ).hexdigest(),
        "calibration_claim": False,
    },
    "new_evidence": new_evidence,
    "limitations": limitations,
    "history": {
        "daily_complete_rows": len(rows),
        "complete_friday_weeks": len(weeks),
        "excluded_fridays": excluded,
        "first_week": weeks[0]["end"],
        "last_week": weeks[-1]["end"],
        "backtest_metrics": metrics,
    },
    "state_mutations": False,
}
for dist in [main] + list(variants.values()):
    assert abs(sum(dist.values()) - 1) < 1e-9 and all(v >= 0 for v in dist.values())
for r in out["candidate_metrics"]:
    assert abs(r["bullseye"] + r["partial_only"] + r["miss"] - 1) < 1e-9
temporary = P / "model-output.json.tmp"
temporary.write_text(json.dumps(out, indent=2))
temporary.replace(P / "model-output.json")
(P / "weekly-vectors.json").write_text(json.dumps(weeks, indent=2))
(P / "backtest-folds.json").write_text(json.dumps(folds, indent=2))
print(
    json.dumps(
        {
            "history": out["history"],
            "stats": out["stats"],
            "proposal": best,
            "candidates": out["candidate_metrics"],
        },
        indent=2,
    )
)
