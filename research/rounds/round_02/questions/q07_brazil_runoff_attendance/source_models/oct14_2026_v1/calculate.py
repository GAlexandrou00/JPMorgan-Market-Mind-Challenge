"""Neutral turnout research PMFs. No official state writes. All weights are explicit judgments."""

import json, math, bisect
from datetime import datetime, timezone
from pathlib import Path

P = Path(__file__).resolve().parent
E = 158.745463
GRID = [i / 100 for i in range(15876)]
VALUES = [f"{x:.2f}" for x in GRID]
HISTORY = [
    {"year": 2014, "electorate": 142822046, "first": 115122883, "second": 112683879},
    {"year": 2018, "electorate": 147306275, "first": 117364560, "second": 115933451},
    {"year": 2022, "electorate": 156454011, "first": 123682372, "second": 124252796},
]
for r in HISTORY:
    r["delta_pp"] = (r["second"] - r["first"]) / r["electorate"] * 100
F_REPLICA = 125.275835
F_SENADO = E - 33.4
F_CARTER = E * 0.798
SOURCES = {
    "replica": F_REPLICA,
    "senado_rounded": F_SENADO,
    "carter_percentage": F_CARTER,
}


def cdf(x, mu, b):
    return (
        0.5 * math.exp((x - mu) / b) if x <= mu else 1 - 0.5 * math.exp(-(x - mu) / b)
    )


def laplace_bin(lo, hi, mu, b):
    # Stable subtraction of small tail masses, not cancellation of two near-one CDFs.
    if hi <= mu:
        return 0.5 * math.exp((hi - mu) / b) * (-math.expm1((lo - hi) / b))
    if lo >= mu:
        return 0.5 * math.exp(-(lo - mu) / b) * (-math.expm1(-(hi - lo) / b))
    return 1 - 0.5 * math.exp((lo - mu) / b) - 0.5 * math.exp(-(hi - mu) / b)


CACHE = {}


def kernel(mu, b):
    k = (round(mu, 12), b)
    if k not in CACHE:
        den = cdf(E, mu, b) - cdf(0, mu, b)
        v = [
            laplace_bin(max(0, x - 0.005), min(E, x + 0.005), mu, b) / den for x in GRID
        ]
        total = math.fsum(v)
        v = [x / total for x in v]
        CACHE[k] = v
    return CACHE[k]


def model(
    source_weights,
    history_weights,
    components=(0.60, 0.35, 0.05),
    width=0.55,
    inertia_scale=1.7,
    tail_scale=5,
    shift=0,
    mobilisation=((-0.6, 0.2), (0, 0.6), (0.6, 0.2)),
    snapshots=((0, 0.93), (-0.3, 0.05), (-1, 0.02)),
    population=((0, 0.97), (-0.25, 0.03)),
):
    assert (
        abs(sum(source_weights) - 1) < 1e-12 and abs(sum(history_weights) - 1) < 1e-12
    )
    assert abs(sum(components) - 1) < 1e-12
    parts = []
    for (source, F), sw in zip(SOURCES.items(), source_weights):
        if sw == 0:
            continue
        for h, hw in zip(HISTORY, history_weights):
            if hw:
                parts.append(
                    (
                        F + E * h["delta_pp"] / 100 + shift,
                        width,
                        sw * components[0] * hw,
                        "empirical_delta_" + str(h["year"]) + "_" + source,
                    )
                )
        if components[1]:
            parts.append(
                (
                    F - 0.3 + shift,
                    inertia_scale,
                    sw * components[1],
                    "inertia_" + source,
                )
            )
        if components[2]:
            parts.append(
                (F - 1.3 + shift, tail_scale, sw * components[2], "full_tail_" + source)
            )
    expanded = []
    for mu, b, w, name in parts:
        for m, mw in mobilisation:
            for s, sp in snapshots:
                for pop, pw in population:
                    expanded.append((mu + m + s + pop, b, w * mw * sp * pw, name))
    # Combine equal parameter pairs before costly grid integration.
    unique = {}
    for mu, b, w, name in expanded:
        key = (round(mu, 12), b)
        unique[key] = unique.get(key, 0) + w
    probs = [0.0] * len(GRID)
    for (mu, b), w in unique.items():
        for i, p in enumerate(kernel(mu, b)):
            probs[i] += w * p
    z = math.fsum(probs)
    assert abs(z - 1) < 1e-10
    probs = [p / z for p in probs]
    assert all(math.isfinite(p) and p >= 0 for p in probs)
    return probs


BASE = {"source_weights": (0.9, 0.05, 0.05), "history_weights": (0.15, 0.25, 0.6)}
SPECS = {
    "central": BASE,
    "equal_history": dict(BASE, history_weights=(1 / 3, 1 / 3, 1 / 3)),
    "earlier_runoff_decline": dict(BASE, history_weights=(0.5, 0.5, 0)),
    "2022_change_only": dict(BASE, history_weights=(0, 0, 1)),
    "carter_count_only": dict(BASE, source_weights=(0, 0, 1)),
    "senado_count_only": dict(BASE, source_weights=(0, 1, 0)),
    "lower_participation": dict(
        BASE, shift=-1.25, width=0.9, inertia_scale=2.2, tail_scale=6
    ),
    "higher_participation": dict(
        BASE, shift=1.25, width=0.9, inertia_scale=2.2, tail_scale=6
    ),
    "wide_tail": dict(
        BASE, components=(0.45, 0.40, 0.15), width=1.1, inertia_scale=2.7, tail_scale=8
    ),
    "unchanged_count_baseline": dict(
        BASE,
        source_weights=(1, 0, 0),
        components=(0, 0.95, 0.05),
        shift=0.3,
        inertia_scale=0.8,
        mobilisation=((0, 1),),
        snapshots=((0, 1),),
        population=((0, 1),),
    ),
}


def prefix(p):
    a = [0.0]
    total = 0.0
    for x in p:
        total += x
        a.append(total)
    a[-1] = 1.0
    return a


def metrics(pref, i):
    def within(d):
        return pref[min(len(GRID), i + d + 1)] - pref[max(0, i - d)]

    pb = within(80)
    pp = max(0, within(250) - pb)
    pm = max(0, 1 - pb - pp)
    ev = 3000 * pb + 2000 * pp
    var = pb * (3000 - ev) ** 2 + pp * (2000 - ev) ** 2 + pm * ev**2
    return {
        "answer": VALUES[i],
        "p_bullseye": pb,
        "p_partial_only": pp,
        "p_miss": pm,
        "expected_displayed_payout": ev,
        "displayed_payout_variance": var,
    }


def moments(p):
    mu = math.fsum(x * w for x, w in zip(GRID, p))
    var = math.fsum(w * (x - mu) ** 2 for x, w in zip(GRID, p))
    pref = prefix(p)
    return {
        "mean": mu,
        "variance": var,
        "sd": math.sqrt(var),
        "quantiles": {
            str(q): VALUES[max(0, bisect.bisect_left(pref, q) - 1)]
            for q in [0.025, 0.05, 0.25, 0.5, 0.75, 0.95, 0.975]
        },
        "probability_below_100m": pref[10000],
        "probability_above_140m": 1 - pref[14001],
        "sum": math.fsum(p),
    }


if __name__ == "__main__":
    laws = {n: model(**s) for n, s in SPECS.items()}
    prefs = {n: prefix(p) for n, p in laws.items()}
    summaries = {n: moments(p) for n, p in laws.items()}
    best = {
        n: max(
            (metrics(pr, i) for i in range(len(GRID))),
            key=lambda r: r["expected_displayed_payout"],
        )
        for n, pr in prefs.items()
    }
    rows = []
    for i in range(len(GRID)):
        r = metrics(prefs["central"], i)
        vv = [metrics(pr, i) for pr in prefs.values()]
        r["stress_envelope"] = {
            k: [min(t[k] for t in vv), max(t[k] for t in vv)]
            for k in [
                "p_bullseye",
                "p_partial_only",
                "p_miss",
                "expected_displayed_payout",
                "displayed_payout_variance",
            ]
        }
        r["worst_regret"] = max(
            best[n]["expected_displayed_payout"]
            - metrics(pr, i)["expected_displayed_payout"]
            for n, pr in prefs.items()
        )
        rows.append(r)
    central_best = max(rows, key=lambda r: r["expected_displayed_payout"])
    robust_best = max(
        rows, key=lambda r: r["stress_envelope"]["expected_displayed_payout"][0]
    )
    regret_best = min(rows, key=lambda r: r["worst_regret"])
    outcome = lambda p: [{"value": v, "probability": x} for v, x in zip(VALUES, p)]
    out = {
        "question_id": "Q07",
        "round": 2,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "information_cutoff": "2026-10-14",
        "method": "Neutral attendance-count mixture with three historical first-to-second-round rate changes; judgment kernel/scenario weights; physically bounded discretized Laplace tails; no fitted or calibrated probabilities.",
        "target": "Presidential second-round total comparecimento including blank/null ballots, millions rounded2dp",
        "outcomes": outcome(laws["central"]),
        "variants": [
            {"name": n, "outcomes": outcome(p), "parameters": SPECS[n]}
            for n, p in laws.items()
            if n != "central"
        ],
        "candidate_answers": VALUES,
        "historical_inputs": HISTORY,
        "first_round_branches": SOURCES,
        "central_parameters": BASE,
        "model_moments": summaries,
        "model_best_answers": best,
        "central_best": central_best,
        "maximin_stress_best": robust_best,
        "minimax_regret_best": regret_best,
        "assumptions": [
            "90% exact TSE-attributed replica attendance branch,5% roundedSenado,5% Carter; source likelihood not estimated.",
            "60% historical-rate-change mixture (2014/2018/2022 weights15/25/60);35% modest-inertia change(-.3m);5% full-tail change(-1.3m). Weights are own research judgments.",
            "Historical component Laplace scale.55m; inertia1.7m; full-tail5m. Scales are judgment model-discrepancy spreads, not fitted error estimates.",
            "Independent judgment mobilisation shifts(-.6,0,+.6)m weights(.2,.6,.2); settlement snapshot deductions(0,-.3,-1)m weights(.93,.05,.02); population deduction(0,-.25)m weights(.97,.03). No measured causal effects.",
            "Completed national turnout includes overseas. Smallalternative coverage/snapshot branches preserve remaining definition uncertainty; they are not probabilities supplied by site.",
            "Grid integrates real turnout-bin mass over physical[0,158.745463]m, exporting rounded0.00–158.75m. Every physical bin and every2dp candidate scored, inclusive bands assumed.",
            "Scenario dimensions are conditional model assumptions, not calibrated independence, empirical correlation or approved forecast.",
        ],
        "new_evidence": [
            "13Oct WUSF lower-bound119m headline not a valid attendancepoint; complete prior5OctTSE-attributed table distinguishes119.300788mvalid from125.275835mattendance, newly acquired14Oct.",
            "No verified13–14Oct national administrative correction or exact-turnout professional forecast found in bounded refresh.",
        ],
        "limitations": [
            "Primary currentTSE reportZIP couldnot be extracted; replicas are a shared-source signal rather than independent confirmation.",
            "Only3 historical runoff pairs; no predictive calibration, learned weights or OOS success claimed.",
            "Carter/Senado mismatch reduced but not conclusively resolved. Historical source microrevisions remain; demographic/transport changes not fitted.",
            "Confidence scoring, payout gross/profit and precise lock unknown. EV means displayed reference payout only, no stake choice.",
            "Stress envelope is a specified sensitivity set, not a confidence interval or exhaustive worstcase. No partisan outcome probabilities or advocacy.",
        ],
    }
    (P / "model-output.json").write_text(json.dumps(out, indent=2) + "\n")
    (P / "candidate-metrics.json").write_text(
        json.dumps({"question_id": "Q07", "rows": rows}, indent=2) + "\n"
    )
    print(
        json.dumps(
            {
                "central_best": central_best,
                "moments": summaries["central"],
                "robust_best": robust_best,
                "regret_best": regret_best,
            },
            indent=2,
        )
    )
