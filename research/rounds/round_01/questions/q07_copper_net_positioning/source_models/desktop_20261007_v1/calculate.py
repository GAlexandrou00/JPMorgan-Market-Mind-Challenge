import sys

sys.dont_write_bytecode = True
import csv, io, zipfile, json, math, statistics, hashlib
from fractions import Fraction
from pathlib import Path
import numpy as np
from decimal import Decimal as D

p = Path(__file__).parent
rows = []
sources = []
for y in range(2020, 2027):
    f = p / f"deacot{y}.zip"
    z = zipfile.ZipFile(f)
    data = z.read(z.namelist()[0]).decode("utf-8-sig")
    rr = csv.DictReader(io.StringIO(data))
    for r in rr:
        if r["CFTC Contract Market Code"].strip() != "085692":
            continue
        date = r["As of Date in Form YYYY-MM-DD"].strip()
        if date > "2026-09-29":
            continue
        long = int(r["Noncommercial Positions-Long (All)"])
        short = int(r["Noncommercial Positions-Short (All)"])
        rows.append(
            dict(
                date=date,
                long=long,
                short=short,
                net=long - short,
                open_interest=int(r["Open Interest (All)"]),
                source_year=y,
            )
        )
    sources.append(
        dict(
            url=f"https://www.cftc.gov/files/dea/history/deacot{y}.zip",
            local_file=f.name,
            sha256=hashlib.sha256(f.read_bytes()).hexdigest(),
            retrieved_utc="2026-10-07 18:11–18:13 UTC",
            publication_time="Annual historical archive; current vintage retrieved at cutoff; individual initial releases not reconstructed",
        )
    )
rows = sorted(rows, key=lambda r: r["date"])
assert len(set(r["date"] for r in rows)) == len(rows)
assert rows[-1]["net"] == 85411
with (p / "copper-history.csv").open("w") as f:
    w = csv.DictWriter(f, fieldnames=rows[0].keys())
    w.writeheader()
    w.writerows(rows)
x = np.array([r["net"] for r in rows], dtype=float)


def forecast(t, m):
    if m == "persistence":
        return x[t]
    if m.startswith("drift"):
        n = int(m[5:])
        d = x[2 : t + 1] - x[: t - 1]
        return x[t] + float(np.mean(d[-n:]))
    if m.startswith("ar"):
        n = int(m[2:])
        start = max(0, t - 1 - n)
        a = x[start : t - 1]
        b = x[start + 2 : t + 1]
        beta = np.linalg.lstsq(np.column_stack([np.ones(len(a)), a]), b, rcond=None)[0]
        return float(beta[0] + beta[1] * x[t])


models = ["persistence", "drift26", "drift52", "drift104", "ar52", "ar104"]
origins = list(range(len(x) - 106, len(x) - 2))
folds = []
metrics = {}
for m in models:
    errors = []
    for t in origins:
        pred = forecast(t, m)
        error = x[t + 2] - pred
        errors.append(float(error))
        folds.append(
            dict(
                model=m,
                origin=rows[t]["date"],
                target=rows[t + 2]["date"],
                prediction=pred,
                actual=x[t + 2],
                error=error,
            )
        )
    metrics[m] = dict(
        n=len(errors),
        mae=float(np.mean(np.abs(errors))),
        rmse=float(np.sqrt(np.mean(np.array(errors) ** 2))),
        bias=float(np.mean(errors)),
        current_point=forecast(len(x) - 1, m),
        recent52_mae=float(np.mean(np.abs(errors[-52:]))),
        bullseye_rate=sum(abs(e) <= 3100 for e in errors) / len(errors),
        within_partial_rate=sum(abs(e) <= 10000 for e in errors) / len(errors),
    )
(p / "rolling-folds.json").write_text(json.dumps(folds, indent=2))
(p / "model-comparison.json").write_text(json.dumps(metrics, indent=2))
(p / "source-provenance.json").write_text(json.dumps(sources, indent=2))
print("rows", len(rows), rows[0], rows[-1])
print(json.dumps(metrics, indent=2))

from marketmind.forecasting.distributions import DiscreteDistribution
from marketmind.models import PayoutDefinition
from marketmind.scoring import distribution_band_probabilities

pay = PayoutDefinition(D(1000), D(3100), D(10000), D(3000), D(2000), D(0))
deltas = [int(x[i + 2] - x[i]) for i in range(len(x) - 2)]
sets = {str(n): deltas[-n:] for n in [52, 104, 208, 350]}
sets["104_even"] = deltas[-104:][::2]
sets["104_odd"] = deltas[-104:][1::2]
sets["high_regime"] = [int(x[t + 2] - x[t]) for t in range(len(x) - 2) if x[t] >= 60000]


def distribution(ds):
    w = [D(1) / D(len(ds))] * (len(ds) - 1)
    w.append(D(1) - sum(w, D(0)))
    return DiscreteDistribution.from_weights([D(85411 + d) for d in ds], w)


dists = {k: distribution(v) for k, v in sets.items()}


def result(a, dist):
    b, p0, m = distribution_band_probabilities(dist, D(a), pay)
    return dict(
        answer=a,
        bullseye=str(b),
        partial_only=str(p0),
        miss=str(m),
        weighted_displayed_payout=str(D(3000) * b + D(2000) * p0),
    )


candidates = set([85411, 89000, 89191, 87587, 86369, 85363, 83043])
for ds in sets.values():
    for d in ds:
        y = 85411 + d
        for k in [3100, 10000]:
            candidates.update([y - k, y + k, y - k - 1, y + k + 1])
scored = [result(a, dists["104"]) for a in sorted(candidates)]


def rational_score(a, ds):
    nb = sum(abs(85411 + d - a) <= 3100 for d in ds)
    np0 = sum(3100 < abs(85411 + d - a) <= 10000 for d in ds)
    return Fraction(3000 * nb + 2000 * np0, len(ds))


best = max(
    scored,
    key=lambda r: (rational_score(r["answer"], sets["104"]), -abs(r["answer"] - 85411)),
)
robust = max(
    candidates,
    key=lambda a: (
        min(rational_score(a, sets[k]) for k in ["52", "104", "208", "350"]),
        -abs(a - 85411),
    ),
)
selected = [85411, best["answer"], robust, 89000, 89191, 87587, 83043]
sensitivity = {
    str(a): {k: result(a, v) for k, v in dists.items()} for a in dict.fromkeys(selected)
}
# empirical distribution nodes with source origins; normalized exact Decimal weights
nodes = [
    dict(outcome=str(v), weight=str(w))
    for v, w in zip(dists["104"].values, dists["104"].weights)
]
proposal = dict(
    question_id="Q07",
    status="READY_FOR_HUMAN_REVIEW",
    confidence="moderate-low; empirical retrospective, not guaranteed calibrated",
    target=dict(
        code="085692",
        family="Legacy futures-only",
        measure="noncommercial long minus short; spreading excluded",
        positions_as_of="2026-10-13",
        scheduled_publication="2026-10-16",
        last_observed="2026-09-29",
        horizon_weekly_intervals=2,
    ),
    physical_method="Persistence plus empirical last104 two-report net changes",
    physical_point_forecast=85411,
    primary_admissible_answer=85411,
    decision_objective="persistence baseline; empirical contest gain is small and window-sensitive; no stake or monetary EV claim",
    primary_probabilities=result(85411, dists["104"]),
    alternative_displayed_payout_optimum=best,
    distribution=dict(
        type="discrete",
        nodes=nodes,
        source_change_count=104,
        empirical_mean=85411 + statistics.mean(sets["104"]),
        empirical_median=85411 + statistics.median(sets["104"]),
    ),
    alternative_persistence=result(85411, dists["104"]),
    robust_window_answer=robust,
    sensitivity=sensitivity,
    model_comparison=metrics,
    calibration_limitations=[
        "104 overlapping retrospective errors; not independent",
        "current-vintage historical archive; corrections not reconstructed",
        "finite empirical support understates unseen tail risk",
        "window and regime sensitivity; no calibrated guarantee",
    ],
    execution="proposal only; human phase approval preserved; no official records modified",
)
(p / "proposal.json").write_text(json.dumps(proposal, indent=2))
(p / "candidate-scores.json").write_text(json.dumps(scored, indent=2))
(p / "changes.json").write_text(json.dumps(sets, indent=2))
print("primary", best, "robust", robust)
print("persistence", result(85411, dists["104"]))
print("sensitivity", json.dumps(sensitivity[str(best["answer"])], indent=2))
