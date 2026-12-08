"""Q01 analytical PMF, explicit regime mixture and exact integer-grid scoring.
No official numerical/repository/application state is written.
"""

from pathlib import Path
from collections import defaultdict
from datetime import datetime, timezone
import json, math, hashlib

ROOT = Path(__file__).resolve().parent
ARCHIVE = ROOT / "unemployment-history.json"
data = json.loads(ARCHIVE.read_text())
errors = [round(float(x) * 10) for x in data["actual_minus_previous_headline_errors"]]
GRID = list(range(1001))  # true rate physical bounds, one-decimal reported outcomes
BASE = 49


def normalize(p):
    z = math.fsum(p.values())
    assert z > 0
    return {k: v / z for k, v in p.items() if v > 0}


def empirical(shift=0, jitter=True):
    p = defaultdict(float)
    kernel = {-1: 0.2, 0: 0.6, 1: 0.2} if jitter else {0: 1.0}
    # Jitter is a declared widening assumption, not an estimated measurement law.
    for e in errors:
        for j, w in kernel.items():
            p[max(0, min(1000, BASE + e + shift + j))] += w / len(errors)
    return normalize(p)


def geometric(q):
    # Finite physically bounded discrete exponential law; no Normal sigma.
    # Full physical support retained rather than an unjustified 4.5–5.3 truncation.
    return normalize({k: q ** abs(k - BASE) for k in GRID})


def mix(components):
    assert abs(math.fsum(w for w, p in components) - 1) < 1e-12
    p = defaultdict(float)
    for w, component in components:
        for k, v in component.items():
            p[k] += w * v
    return normalize(p)


SPECS = [
    {
        "name": "central",
        "weights": [0.50, 0.35, 0.15],
        "weakening_shift_tenths": 1,
        "stabilization_shift_tenths": 0,
        "conditional_stabilization_shifts": [[-1, 0.15], [0, 0.85]],
        "conditional_weakening_shifts": [[0, 0.15], [1, 0.65], [2, 0.20]],
        "tail_q": 0.60,
    },
    {
        "name": "stabilization_majority",
        "weights": [0.65, 0.20, 0.15],
        "weakening_shift_tenths": 1,
        "stabilization_shift_tenths": 0,
        "tail_q": 0.60,
    },
    {
        "name": "weakening_majority",
        "weights": [0.20, 0.65, 0.15],
        "weakening_shift_tenths": 1,
        "stabilization_shift_tenths": 0,
        "tail_q": 0.60,
    },
    {
        "name": "wide_measurement_risk",
        "weights": [0.35, 0.30, 0.35],
        "weakening_shift_tenths": 1,
        "stabilization_shift_tenths": 0,
        "tail_q": 0.80,
    },
    {
        "name": "stronger_upward_shift",
        "weights": [0.35, 0.50, 0.15],
        "weakening_shift_tenths": 2,
        "stabilization_shift_tenths": 0,
        "tail_q": 0.60,
    },
    {
        "name": "participation_downside",
        "weights": [0.60, 0.20, 0.20],
        "weakening_shift_tenths": 1,
        "stabilization_shift_tenths": -1,
        "tail_q": 0.65,
    },
]


def law(s):
    stable = mix(
        [
            (w, empirical(shift))
            for shift, w in s.get(
                "conditional_stabilization_shifts",
                [[s["stabilization_shift_tenths"], 1.0]],
            )
        ]
    )
    weak = mix(
        [
            (w, empirical(shift))
            for shift, w in s.get(
                "conditional_weakening_shifts", [[s["weakening_shift_tenths"], 1.0]]
            )
        ]
    )
    return mix(list(zip(s["weights"], [stable, weak, geometric(s["tail_q"])])))


def rows(p):
    return [{"value": f"{k / 10:.1f}", "probability": v} for k, v in sorted(p.items())]


def score(p, a):
    b = math.fsum(v for k, v in p.items() if abs(k - a) <= 1)
    part = math.fsum(v for k, v in p.items() if abs(k - a) == 2)
    miss = max(0.0, 1 - b - part)
    mean = 2500 * b + 1750 * part
    second = 2500**2 * b + 1750**2 * part
    var = max(0.0, second - mean**2)
    return {
        "answer": f"{a / 10:.1f}",
        "p_bullseye": b,
        "p_partial_only": part,
        "p_miss": miss,
        "expected_displayed_payout_coins": mean,
        "displayed_payout_variance_coins_squared": var,
        "displayed_payout_sd_coins": math.sqrt(var),
    }


def stats(p):
    mean = math.fsum(k / 10 * v for k, v in p.items())
    var = math.fsum((k / 10 - mean) ** 2 * v for k, v in p.items())

    def quantile(q):
        acc = 0
        for k, v in sorted(p.items()):
            acc += v
            if acc >= q:
                return f"{k / 10:.1f}"
        return "100.0"

    return {
        "mean_rate_percent": mean,
        "variance_pp_squared": var,
        "mode": f"{max(p, key=p.get) / 10:.1f}",
        "median": quantile(0.5),
        "quantiles": {
            str(q): quantile(q)
            for q in [0.01, 0.05, 0.10, 0.25, 0.75, 0.90, 0.95, 0.99]
        },
    }


pmfs = {s["name"]: law(s) for s in SPECS}
tables = {n: [score(p, a) for a in GRID] for n, p in pmfs.items()}
central = pmfs["central"]
answers = []
for a in GRID:
    r = dict(tables["central"][a])
    allr = [t[a] for t in tables.values()]
    r["sensitivity"] = {
        key: {"lower": min(x[key] for x in allr), "upper": max(x[key] for x in allr)}
        for key in [
            "p_bullseye",
            "p_partial_only",
            "p_miss",
            "expected_displayed_payout_coins",
        ]
    }
    r["worst_variant_regret_coins"] = max(
        max(x["expected_displayed_payout_coins"] for x in t)
        - t[a]["expected_displayed_payout_coins"]
        for t in tables.values()
    )
    answers.append(r)
best = max(answers, key=lambda r: r["expected_displayed_payout_coins"])
robust = max(
    answers, key=lambda r: r["sensitivity"]["expected_displayed_payout_coins"]["lower"]
)
regret = min(answers, key=lambda r: r["worst_variant_regret_coins"])
variants = [
    {
        "name": s["name"],
        "parameters": s,
        "outcomes": rows(pmfs[s["name"]]),
        "summary": stats(pmfs[s["name"]]),
        "best_answer": max(
            tables[s["name"]], key=lambda r: r["expected_displayed_payout_coins"]
        ),
    }
    for s in SPECS
]
assumptions = {
    "central_conditional_tree": [
        {
            "joint_regime": "stabilization_or_offsetting_participation",
            "probability": 0.50,
            "conditional_law": "Seven historical first-headline changes centred4.9, convolved with explicit jitter(-.1,0,+.1)=(.2,.6,.2), then conditionally shift-.1with15% or0with85%",
        },
        {
            "joint_regime": "employment_weakness_translates_to_unemployment",
            "probability": 0.35,
            "conditional_law": "Same smoothed empirical changes, conditional shift0with15%,+.1with65%,+.2with20%; administrative/labour-demand evidence treated jointly, not independent likelihoods",
        },
        {
            "joint_regime": "sampling_seasonal_or_unobserved_labor_shift",
            "probability": 0.15,
            "conditional_law": "Symmetric bounded discrete geometric q=.60 centred4.9; full0..100 support, not fitted to reported sampling interval",
        },
    ],
    "weights_status": "Explicit analyst judgment; no estimated branch likelihoods or calibrated coverage. User authorizes analytical assumptions. These states bundle dependent evidence and sum toone; no multiplication of payroll/claimant/recruitment probabilities.",
    "empirical_role": "Only seven dependent transitions. Negative-.3 observation retained; not silently recentered or excluded.",
    "kernel_role": "Small sample/model widening assumption, not separately measured forecast noise; varied via branch stress tests.",
    "tail_role": "15% is mixtureweight, not probability the PMF is wrong; q sets illustrative dispersion, not Normal sigma.",
    "scoring": "One-decimal outcome and answer lattice; integerdistance<=1 equivalent to<=.11pp, distance2partial-only<=.2pp; exact inclusive boundaries. Reference display2500/1750/0stake1000.",
    "risk_metrics": "Variance describes this conditional displayed-payout random variable, not observed performance or verified netprofits.",
}
new = [
    {
        "published_at": "2026-10-13",
        "source": "https://questions-statements.parliament.uk/written-questions/detail/2026-09-15/901465",
        "finding": "DWP repeats employment+243000 and unemployment+83000 onyear from already reviewed data; no independent June–August signal",
        "effect": "zero numericalupdate",
    },
    {
        "published_at": "2026-10-14",
        "source": "https://www.gov.uk/government/statistics/quarterly-rural-economic-bulletin",
        "finding": "Rural England employment/unemployment/inactivity compendium updated; geography/period mismatch; no exact new headline acquired",
        "effect": "no numericalweight",
    },
    {
        "published_at": None,
        "snapshot_at": "2026-10-14T17:58:00+01:00",
        "source": "https://www.forexfactory.com/calendar?day=oct20.2026",
        "finding": "Forecastcellstillblank; previous4.9. Snapshot refreshed today.",
        "effect": "No exact eligible survey acquired",
    },
]
limitations = [
    "Judgmental PMF, not calibrated or validated predictive distribution.",
    "Seven adjacent overlapping headline transitions; contemporaneous immutable snapshots/corrections/latest prior period vintages missing.",
    "No exact current survey acquired. No inverse market-price map.",
    "Scope refresh only13–14October; earlier evidence reused, old search hits not added as news.",
    "No full rolling-origin modelcomparison run; arithmetic consistency checks only.",
    "Sensitivity envelope covers these declared models, not allpossible models or statisticalconfidence interval.",
    "Grossvsprofit/actualwinningpayout semantics andRound2scaling remain unresolved; expecteddisplay only atreference1000.",
    "Inputtrueunemployment bounds0..100 used forcompleteness; UImin/max wasnot independentlyverified.",
    "No officialwrites, stakes, confidence, approvals, jobs, submissions or site/appinteraction.",
]
output = {
    "question_id": "Q01",
    "round": 2,
    "generated_at": datetime.now(timezone.utc).isoformat(),
    "information_cutoff": "2026-10-14T18:24:39.928389+00:00",
    "model_kind": "empirical_conditional_scenario_mixture",
    "calibrated": False,
    "outcomes": rows(central),
    "variants": variants,
    "candidate_answers": [f"{a / 10:.1f}" for a in GRID],
    "candidate_results": answers,
    "summary": stats(central),
    "recommendation": best,
    "maximin_displayed_payout_answer": robust,
    "minimax_regret_answer": regret,
    "assumptions": assumptions,
    "new_evidence": new,
    "limitations": limitations,
    "input_provenance": {
        "path": str(ARCHIVE),
        "sha256": hashlib.sha256(ARCHIVE.read_bytes()).hexdigest(),
        "n_transitions": len(errors),
        "errors_tenths": errors,
    },
    "checks": {
        "all_pmfs_sum_to_one": all(
            abs(math.fsum(p.values()) - 1) < 1e-12 for p in pmfs.values()
        ),
        "all_probability_nonnegative": all(
            v >= 0 and math.isfinite(v) for p in pmfs.values() for v in p.values()
        ),
        "all_score_partitions_sum_to_one": all(
            abs(r["p_bullseye"] + r["p_partial_only"] + r["p_miss"] - 1) < 1e-12
            for t in tables.values()
            for r in t
        ),
        "no_invalid_answer_precision": all(
            float(r["answer"]) * 10 == round(float(r["answer"]) * 10)
            or abs(float(r["answer"]) * 10 - round(float(r["answer"]) * 10)) < 1e-10
            for r in answers
        ),
    },
}
assert all(output["checks"].values())
(ROOT / "model-output.json").write_text(json.dumps(output, indent=2) + "\n")
print(
    json.dumps(
        {
            "generated_at": output["generated_at"],
            "recommendation": best,
            "maximin": robust["answer"],
            "minimax_regret": regret["answer"],
            "summary": output["summary"],
            "variant_best": [(x["name"], x["best_answer"]["answer"]) for x in variants],
            "checks": output["checks"],
        },
        indent=2,
    )
)
