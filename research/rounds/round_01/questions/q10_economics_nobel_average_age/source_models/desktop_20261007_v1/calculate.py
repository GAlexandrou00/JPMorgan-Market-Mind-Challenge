"""Reproducible Nobel annual completed-age baselines and declared empirical-error predictive law."""

from pathlib import Path
from fractions import Fraction as F
from decimal import Decimal as D, getcontext
from datetime import date, datetime, timezone
from collections import defaultdict, Counter
import json, itertools, statistics, math, csv

getcontext().prec = 40
R = Path(__file__).resolve().parent
prizes = json.loads((R / "preserved-nobelPrizes.json").read_text())["nobelPrizes"]
people = {
    p["id"]: p
    for p in json.loads((R / "preserved-laureates.json").read_text())["laureates"]
}
corrections = {2022: "2022-10-10", 2018: "2018-10-08"}
rows = []
ledger = []
for p in sorted(prizes, key=lambda p: int(p["awardYear"])):
    y = int(p["awardYear"])
    if not 1969 <= y <= 2025:
        continue
    raw = p["dateAwarded"]
    ann = date.fromisoformat(corrections.get(y, raw))
    if ann.isoformat() != raw:
        ledger.append(
            {
                "year": y,
                "raw_api_date": raw,
                "corrected_date": str(ann),
                "source": f"https://www.nobelprize.org/prizes/economic-sciences/{y}/press-release/",
                "age_effect": "2022 wrongyear corrected;2018 no change to exactNordhaus age or Romer endpointbounds",
            }
        )
    assert ann.year == y
    for w in p["laureates"]:
        person = people[w["id"]]
        birth = person["birth"]["date"]
        try:
            b = date.fromisoformat(birth)
            age = y - b.year - ((ann.month, ann.day) < (b.month, b.day))
            bounds = [age, age]
        except ValueError:
            assert birth.endswith("-00-00")
            bounds = [y - int(birth[:4]) - 1, y - int(birth[:4])]
        rows.append(
            {
                "year": y,
                "id": w["id"],
                "name": person.get("knownName", person.get("fullName", {})).get("en"),
                "source_birth_date": birth,
                "announcement_date": str(ann),
                "completed_age_bounds": bounds,
            }
        )
assert len(rows) == 99 and len(set(x["year"] for x in rows)) == 57
prior = json.loads((R / "prior-computed-snapshot.json").read_text())
assert {x["id"]: x["completed_age_bounds"] for x in rows} == {
    x["id"]: x["completed_age_bounds"] for x in prior["laureate_rows"]
}
unknown = [
    r for r in rows if r["completed_age_bounds"][0] != r["completed_age_bounds"][1]
]
assert len(unknown) == 4
counts = {y: sum(x["year"] == y for x in rows) for y in range(1969, 2026)}


def mean(xs):
    return sum(xs, F(0)) / len(xs)


def trend(xs):
    n = len(xs)
    xm = F(n - 1, 2)
    ym = mean(xs)
    slope = sum((F(i) - xm) * (v - ym) for i, v in enumerate(xs)) / sum(
        (F(i) - xm) ** 2 for i in range(n)
    )
    return ym + slope * (F(n) - xm)


def predict(xs, ns):
    exp = mean(xs)
    out = {"expanding_mean": exp, "expanding_median": statistics.median(xs)}
    for n in [10, 15, 20]:
        out[f"recent{n}_mean"] = mean(xs[-n:])
        out[f"recent{n}_median"] = statistics.median(xs[-n:])
    out["trend_expanding"] = trend(xs)
    out["trend_recent20"] = trend(xs[-20:])
    out["shrink50_expanding_recent15"] = (exp + mean(xs[-15:])) / 2
    cmeans = {n: mean([v for v, k in zip(xs, ns) if k == n]) for n in [1, 2, 3]}
    probs = {n: F(ns.count(n), len(ns)) for n in [1, 2, 3]}
    mixed = sum(probs[n] * cmeans[n] for n in [1, 2, 3])
    assert mixed == exp
    out["count_mixture_mean"] = mixed
    return out, cmeans, probs


scenarios = []
weights = defaultdict(F)
center = []
empiricalvalues = []
lattice = sorted({F(i, n) for n in [1, 2, 3] for i in range(40 * n, 95 * n + 1)})


def project(x):
    if x <= lattice[0]:
        return {lattice[0]: F(1)}
    if x >= lattice[-1]:
        return {lattice[-1]: F(1)}
    j = next(j for j, z in enumerate(lattice) if z >= x)
    if lattice[j] == x:
        return {x: F(1)}
    lo, hi = lattice[j - 1], lattice[j]
    q = (x - lo) / (hi - lo)
    return {lo: 1 - q, hi: q}  # unbiased local lattice interpolation


for ends in itertools.product((0, 1), repeat=4):
    choices = {r["id"]: r["completed_age_bounds"][e] for r, e in zip(unknown, ends)}
    annual = [
        F(
            sum(
                choices.get(r["id"], r["completed_age_bounds"][0])
                for r in rows
                if r["year"] == y
            ),
            counts[y],
        )
        for y in range(1969, 2026)
    ]
    folds = []
    for i in range(25, 57):
        pred, cm, cp = predict(annual[:i], [counts[y] for y in range(1969, 1969 + i)])
        actual = annual[i]
        year = 1969 + i
        errors = {k: actual - v for k, v in pred.items()}
        errors["oracle_actual_count_mean_diagnostic"] = actual - cm[counts[year]]
        folds.append(
            {
                "year": year,
                "training_last_year": year - 1,
                "actual": str(actual),
                "actual_laureate_count": counts[year],
                "predictions": {k: str(v) for k, v in pred.items()},
                "errors_actual_minus_prediction": {
                    k: str(v) for k, v in errors.items()
                },
                "past_only_count_probabilities": {
                    str(k): str(v) for k, v in cp.items()
                },
                "past_only_count_means": {str(k): str(v) for k, v in cm.items()},
            }
        )
    metrics = {}
    for k in folds[0]["errors_actual_minus_prediction"]:
        es = [F(f["errors_actual_minus_prediction"][k]) for f in folds]
        metrics[k] = {
            "n": 32,
            "mae": float(mean([abs(e) for e in es])),
            "rmse": math.sqrt(float(mean([e * e for e in es]))),
            "bias_actual_minus_prediction": float(mean(es)),
            "bullseye_count": sum(abs(e) <= F("3.7") for e in es),
            "partial_only_count": sum(F("3.7") < abs(e) <= F("6.5") for e in es),
            "miss_count": sum(abs(e) > F("6.5") for e in es),
        }
    final, cm, cp = predict(annual, [counts[y] for y in range(1969, 2026)])
    c = final["expanding_mean"]
    center.append(c)
    for f in folds:
        x = c + F(f["errors_actual_minus_prediction"]["expanding_mean"])
        empiricalvalues.append(x)
        for drift, q in [(F(-2), F("0.15")), (F(0), F(".70")), (F(2), F(".15"))]:
            for val, v in project(x + drift).items():
                weights[val] += F(".95") * q * v / F(16 * 32)
    scenarios.append(
        {
            "endpoint_choices": choices,
            "annual_means": {str(y): str(v) for y, v in zip(range(1969, 2026), annual)},
            "folds": folds,
            "metrics": metrics,
            "2026_predictions": {k: str(v) for k, v in final.items()},
            "2026_past_only_count_means": {str(k): str(v) for k, v in cm.items()},
            "2026_past_only_count_probabilities": {
                str(k): str(v) for k, v in cp.items()
            },
        }
    )
for x in lattice:
    weights[x] += F(".05") / len(lattice)
assert sum(weights.values()) == 1 and all(x.denominator in [1, 2, 3] for x in weights)


def dec(x):
    return D(x.numerator) / D(x.denominator)


def score(a, ws):
    b = sum(w for x, w in ws.items() if abs(x - a) <= F("3.7"))
    p = sum(w for x, w in ws.items() if F("3.7") < abs(x - a) <= F("6.5"))
    return {
        "answer": str(dec(a)),
        "bullseye": str(dec(b)),
        "partial_only": str(dec(p)),
        "miss": str(dec(1 - b - p)),
        "displayed_amount_at1000": str(dec(b * 2500 + p * 1750)),
        "exact_bullseye": str(b),
        "exact_partial_only": str(p),
        "exact_miss": str(1 - b - p),
    }


def grid(ws):
    return [score(F(i, 10), ws) for i in range(1001)]


def best(gs, k):
    v = max(D(z[k]) for z in gs)
    return [z for z in gs if D(z[k]) == v]


g = grid(weights)
bp = best(g, "displayed_amount_at1000")
bb = best(g, "bullseye")
mu = sum(x * w for x, w in weights.items())
selected = min(bp, key=lambda z: (abs(F(z["answer"]) - mu), F(z["answer"])))
# Sensitivity: pure unsmoothed empirical residuals and expanding versus shrinkage, weights fixed rather than evaluation-fitted.
sens = []
for model in ["expanding_mean", "shrink50_expanding_recent15"]:
    ws = defaultdict(F)
    for s in scenarios:
        c = F(s["2026_predictions"][model])
        for f in s["folds"]:
            x = c + F(f["errors_actual_minus_prediction"][model])
            for z, w in project(x).items():
                ws[z] += w / F(512)
    gg = grid(ws)
    sens.append(
        {
            "law": model + "_uncentered_error_no_regime_widening",
            "best_displayed_amount": best(gg, "displayed_amount_at1000"),
            "best_bullseye": best(gg, "bullseye"),
            "at_selected": score(F(selected["answer"]), ws),
        }
    )
metricranges = {
    k: {
        m: [
            min(s["metrics"][k][m] for s in scenarios),
            max(s["metrics"][k][m] for s in scenarios),
        ]
        for m in scenarios[0]["metrics"][k]
    }
    for k in scenarios[0]["metrics"]
}
quant = {}
for q in [F(".05"), F(".1"), F(".5"), F(".9"), F(".95")]:
    acc = F(0)
    for x, w in sorted(weights.items()):
        acc += w
        if acc >= q:
            quant[str(dec(q))] = str(dec(x))
            break
report = {
    "created_utc": datetime.now(timezone.utc).isoformat(),
    "row_count": 99,
    "year_count": 57,
    "exact_birth_dates": 95,
    "missing_birth_dates": unknown,
    "explicit_source_corrections": ledger,
    "historical_laureate_count_frequency": dict(Counter(counts.values())),
    "scenarios": scenarios,
    "metric_ranges": metricranges,
    "2026_expanding_center_range": [str(dec(min(center))), str(dec(max(center)))],
    "2026_expanding_center_endpoint_average": str(dec(mean(center))),
    "raw_empirical_predicted_mean": str(dec(mean(empiricalvalues))),
    "physical_mean": str(dec(mu)),
    "quantiles": quant,
    "payout_optima": bp,
    "bullseye_optima": bb,
    "selected": selected,
    "sensitivity": sens,
    "count_ablation": "Past-count-frequency times same-sample count-conditional means exactly equals expanding mean in every fold; actual-held-out-count forecast labelled non-deployable oracle diagnostic.",
}
(R / "laureate-rows.json").write_text(json.dumps(rows, indent=2) + "\n")
(R / "correction-ledger.json").write_text(json.dumps(ledger, indent=2) + "\n")
(R / "calculation-results.json").write_text(json.dumps(report, indent=2) + "\n")
(R / "candidate-grid.json").write_text(json.dumps(g, indent=2) + "\n")
p = {
    "question_id": "Q10",
    "version": "q10-completion-20261007-v1",
    "status": "READY_FOR_RESEARCH_REVIEW_WITH_SMALL_SAMPLE_AND_DATE_LIMITATIONS",
    "approval_recorded": False,
    "information_cutoff_utc": report["created_utc"],
    "target_date": "2026-10-12",
    "unit": "years",
    "forecast_proposal": format(D(selected["answer"]), ".1f"),
    "probabilities": {k: selected[k] for k in ["bullseye", "partial_only", "miss"]},
    "exact_probabilities": {
        k: selected["exact_" + k] for k in ["bullseye", "partial_only", "miss"]
    },
    "displayed_amount_at_reference_stake": selected["displayed_amount_at1000"],
    "physical_distribution": [
        {
            "value": str(dec(x)),
            "exact_value": str(x),
            "weight": str(dec(w)),
            "exact_weight": str(w),
        }
        for x, w in sorted(weights.items())
    ],
    "center_method": "expanding annual mean; every prize year equal weight",
    "center_endpoint_average": report["2026_expanding_center_endpoint_average"],
    "physical_mean": report["physical_mean"],
    "quantiles": quant,
    "uncertainty_method": {
        "empirical_weight": ".95",
        "folds": 32,
        "fold_years": "1994–2025",
        "birthdate_endpoint_scenarios": 16,
        "scenario_weights": "equal1/16 judgment average, not independent observations or probabilities of birthdays",
        "error": "actual minus past-only expanding mean; never recentered",
        "drift_kernel": [
            {"shift": "-2", "weight": ".15"},
            {"shift": "0", "weight": ".70"},
            {"shift": "2", "weight": ".15"},
        ],
        "drift_kernel_status": "judgment widening, not estimated or backtested",
        "tail_weight": ".05",
        "tail": "uniform valid annual completed-age mean lattice40–95",
        "lattice": "integers/halves/thirds; local linear interpolation preserves mean within bounds, not rounding to one decimal",
    },
    "reference_stake": "1000",
    "confidence": None,
    "stake": None,
    "submission": None,
    "sources": "sources.json",
    "code_artifact": "calculate.py",
    "calculation_artifact": "calculation-results.json",
    "historical_backtest": "actual retrospective rolling-origin; current API vintage, not historical publication-vintage audit",
    "limitations": [
        "Four official API birth dates year-only; endpoint rather than imputed birthday",
        "32 evaluation years only;16 scenarios not16foldreplications",
        "API raw dates corrected2022 and2018; remaining57 dates not each independently press-release audited",
        "Laureate number2026unknown; not condition on held-out actual count",
        "Age residuals and future committee regime need not be exchangeable",
        "Uniform tail40–95 and±2drift explicit judgment, do not claim calibration",
        "No candidate shortlist or betting market directly identifies joint winnerage distribution",
        "2026 winner data excluded and not known",
    ],
    "human_acceptance_needed": [
        "expanding-year-mean baseline and uncentered empirical error law",
        "endpoint averaging of four missingbirthdates",
        "judgment drift and tail lattice bounds",
        "unweighted arithmetic mean actualcompletedages with noactualpremature rounding",
    ],
}
(R / "proposal.json").write_text(json.dumps(p, indent=2) + "\n")
print(
    json.dumps(
        {
            k: report[k]
            for k in [
                "metric_ranges",
                "2026_expanding_center_range",
                "2026_expanding_center_endpoint_average",
                "raw_empirical_predicted_mean",
                "physical_mean",
                "quantiles",
                "payout_optima",
                "bullseye_optima",
                "selected",
                "sensitivity",
            ]
        },
        indent=2,
    )
)
