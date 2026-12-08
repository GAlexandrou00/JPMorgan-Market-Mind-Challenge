"""Real isolated retrospective NVDA regular-session range research."""

from pathlib import Path
import json, datetime as dt, math, statistics as st, hashlib, csv
from decimal import Decimal as D

P = Path(__file__).parent
raw = (P / "nasdaq-history.json").read_bytes()
src = json.loads(raw)["data"]["tradesTable"]["rows"]
rows = []
for r in src:
    date = dt.datetime.strptime(r["date"], "%m/%d/%Y").date()
    if date >= dt.date(2026, 10, 7):
        continue
    vals = {
        k: float(r[k].replace("$", "").replace(",", ""))
        for k in ["open", "high", "low", "close"]
    }
    if any(not math.isfinite(v) or v <= 0 for v in vals.values()):
        continue
    assert vals["high"] >= max(vals["open"], vals["close"], vals["low"]) and vals[
        "low"
    ] <= min(vals["open"], vals["close"])
    rows.append({"date": date.isoformat(), **vals})
rows.sort(key=lambda r: r["date"])
bydate = {dt.date.fromisoformat(x["date"]): i for i, x in enumerate(rows)}
with (P / "completed-bars.csv").open("w") as f:
    w = csv.DictWriter(f, fieldnames=rows[0].keys())
    w.writeheader()
    w.writerows(rows)


def vol(i, n=20):
    return st.stdev(
        math.log(rows[k]["close"] / rows[k - 1]["close"])
        for k in range(i - n + 1, i + 1)
    )


orig = []
skipped = 0
for i, row in enumerate(rows):
    date = dt.date.fromisoformat(row["date"])
    if date.weekday() != 1 or i < 60:
        continue
    monday = date + dt.timedelta(days=6)
    dates = [monday + dt.timedelta(days=k) for k in range(5)]
    if not all(d in bydate for d in dates):
        skipped += 1
        continue
    bars = [rows[bydate[d]] for d in dates]
    rg = max(b["high"] for b in bars) - min(b["low"] for b in bars)
    orig.append(
        {
            "origin": date.isoformat(),
            "target_start": dates[0].isoformat(),
            "target_end": dates[-1].isoformat(),
            "price": row["close"],
            "vol20": vol(i),
            "range_fraction": rg / row["close"],
            "range_usd": rg,
        }
    )


def predictions(train, v):
    nearest = sorted(train, key=lambda x: abs(math.log(x["vol20"] / v)))[:40]
    return {
        "unconditional": [x["range_fraction"] for x in train],
        "matched40": [x["range_fraction"] for x in nearest],
        "normalized": [x["range_fraction"] / x["vol20"] * v for x in train],
    }


def quant(xs, p):
    return sorted(xs)[max(0, math.ceil(len(xs) * p) - 1)]


def crps(xs, y):
    a = sorted(xs)
    n = len(a)
    return sum(abs(x - y) for x in a) / n - sum(
        (2 * i - n + 1) * x for i, x in enumerate(a)
    ) / (n * n)


evaluation = []
for o in orig:
    train = [x for x in orig if x["target_end"] < o["origin"]]
    if len(train) < 52:
        continue
    ps = predictions(train, o["vol20"])
    evaluation.append(
        {
            "origin": o["origin"],
            "actual_fraction": o["range_fraction"],
            "n_train": len(train),
            "vol20": o["vol20"],
            "models": {
                m: {
                    "median": quant(xs, 0.5),
                    "error_prediction_minus_actual": quant(xs, 0.5)
                    - o["range_fraction"],
                    "crps": crps(xs, o["range_fraction"]),
                    "covered80": quant(xs, 0.1)
                    <= o["range_fraction"]
                    <= quant(xs, 0.9),
                }
                for m, xs in ps.items()
            },
        }
    )


def metrics(es):
    return {
        m: {
            "folds": len(es),
            "mae_percentage_points": 100
            * st.mean(abs(x["models"][m]["error_prediction_minus_actual"]) for x in es),
            "rmse_percentage_points": 100
            * math.sqrt(
                st.mean(
                    x["models"][m]["error_prediction_minus_actual"] ** 2 for x in es
                )
            ),
            "bias_percentage_points": 100
            * st.mean(x["models"][m]["error_prediction_minus_actual"] for x in es),
            "crps_percentage_points": 100 * st.mean(x["models"][m]["crps"] for x in es),
            "coverage80": st.mean(x["models"][m]["covered80"] for x in es),
        }
        for m in ["unconditional", "matched40", "normalized"]
    }


current_i = len(rows) - 1
v = vol(current_i)
price = rows[-1]["close"]
hist = [x for x in orig if x["target_end"] <= rows[-1]["date"]]
pred = predictions(hist, v)
components = {m: [round(x * price, 2) for x in xs] for m, xs in pred.items()}


# Judgment weights predeclared from simple-method robustness, not fitted.
def mixture(weights, scale=1):
    return [
        {
            "value": format(D(str(x * scale)).quantize(D(".01")), ".2f"),
            "weight": str(D(str(w)) / D(len(components[m]))),
            "component": m,
        }
        for m, w in weights.items()
        if w
        for x in components[m]
    ]


ds = mixture({"unconditional": 0.5, "matched40": 0.5})


def bands(ds, a):
    out = [D(0)] * 3
    for x in ds:
        e = abs(D(x["value"]) - D(a))
        k = 0 if e <= 2 else 1 if e <= D("3.50") else 2
        out[k] += D(x["weight"])
    return {
        "bullseye": float(out[0]),
        "partial_only": float(out[1]),
        "miss": float(out[2]),
        "reference_display": float(2500 * out[0] + 1750 * out[1]),
    }


grid = {f"{i / 100:.2f}": bands(ds, f"{i / 100:.2f}") for i in range(0, 10001)}
best = max(grid, key=lambda a: grid[a]["reference_display"])
bull = max(grid, key=lambda a: grid[a]["bullseye"])
answer = best


def summary(ds):
    a = sorted(ds, key=lambda x: D(x["value"]))
    o = {"mean": float(sum(D(x["value"]) * D(x["weight"]) for x in a))}
    for p in [".05", ".1", ".25", ".5", ".75", ".9", ".95"]:
        cum = D(0)
        for x in a:
            cum += D(x["weight"])
            if cum + D("1e-24") >= D(p):
                o["q" + p] = x["value"]
                break
    return o


sens = {
    m: {"summary": summary(mixture({m: 1})), "bands": bands(mixture({m: 1}), answer)}
    for m in components
}
for s in [0.9, 1.1, 1.2]:
    sens["scale_" + str(s)] = {
        "summary": summary(mixture({"unconditional": 0.5, "matched40": 0.5}, s)),
        "bands": bands(mixture({"unconditional": 0.5, "matched40": 0.5}, s), answer),
    }
result = {
    "cutoff": "2026-10-07T18:18:00Z",
    "source_sha256": hashlib.sha256(raw).hexdigest(),
    "last_completed_bar": rows[-1],
    "excluded_partial_bar_date": "2026-10-07",
    "rows_completed": len(rows),
    "eligible_origins": len(orig),
    "skipped_missing_full_week": skipped,
    "origin_design": "Tuesday completed-close cutoff; target followingMonday-Friday; three intervening complete sessions; excludes holiday-shortenedweeks",
    "current_vol20_daily": v,
    "current_vol60_daily": vol(current_i, 60),
    "current_price": price,
    "historical_origins": orig,
    "evaluation_folds": evaluation,
    "metrics": metrics(evaluation),
    "metrics_last52": metrics(evaluation[-52:]),
    "metrics_every4th": metrics(evaluation[::4]),
    "current_component_summaries": {m: summary(mixture({m: 1})) for m in components},
    "distribution_samples": ds,
    "summary": summary(ds),
    "proposal_answer": answer,
    "proposal_bands": grid[answer],
    "bullseye_max_answer": bull,
    "bullseye_max_bands": grid[bull],
    "candidate_grid": grid,
    "sensitivity": sens,
    "model_judgment": "Equal unconditional/matched mixture; no model weight fitting; normalized sensitivity only; no eventuplift in main.",
}
(P / "calculation-results.json").write_text(json.dumps(result, indent=2))
(P / "grid.csv").write_text(
    "answer,bullseye,partial_only,miss,reference_display\n"
    + "\n".join(a + "," + ",".join(str(v) for v in b.values()) for a, b in grid.items())
)
print(
    json.dumps(
        {
            k: result[k]
            for k in [
                "rows_completed",
                "eligible_origins",
                "skipped_missing_full_week",
                "current_vol20_daily",
                "metrics",
                "metrics_last52",
                "metrics_every4th",
                "current_component_summaries",
                "summary",
                "proposal_answer",
                "proposal_bands",
                "bullseye_max_answer",
                "bullseye_max_bands",
                "sensitivity",
            ]
        },
        indent=2,
    )
)
