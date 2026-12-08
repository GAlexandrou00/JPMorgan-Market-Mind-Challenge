"""Exact Decimal analytic integration of declared participation/UF reporting scenarios. No empirical fit."""

from pathlib import Path
from decimal import Decimal as D, getcontext
from datetime import datetime, timezone
import json, csv, re

getcontext().prec = 40
R = Path(__file__).resolve().parent
P = [("40", "44", ".15"), ("44", "48", ".40"), ("48", "52", ".30"), ("52", "58", ".15")]
L = [("0", "1", ".20"), ("1", "3", ".50"), ("3", "6", ".25"), ("6", "10", ".05")]
P = [tuple(map(D, z)) for z in P]
L = [tuple(map(D, z)) for z in L]


def uniformcdf(x, a, b):
    return max(D(0), min(D(1), (x - a) / (b - a)))


def diffcdf(x, a, b, c, d):
    def sq(t):
        return max(D(0), t) ** 2

    return (sq(x - a + d) - sq(x - b + d) - sq(x - a + c) + sq(x - b + c)) / (
        2 * (b - a) * (d - c)
    )


def components(shift=D(0), stale=D(".05")):
    out = []
    for a, b, p in P:
        for c, d, q in L:
            out.append(
                {
                    "kind": "uniform_difference",
                    "participation_lower": str(a + max(D(0), shift)),
                    "participation_upper": str(b + max(D(0), shift)),
                    "lag_lower": str(c - min(D(0), shift)),
                    "lag_upper": str(d - min(D(0), shift)),
                    "weight": str((1 - stale) * p * q),
                }
            )
    if stale:
        out.append(
            {
                "kind": "uniform",
                "lower": "28",
                "upper": "38",
                "weight": str(stale),
                "interpretation": "Last available stale national snapshot; replaces participation-minus-lag branch, not additional subtraction",
            }
        )
    return out


def cdf(x, cs):
    ans = D(0)
    for z in cs:
        if z["kind"] == "uniform":
            v = uniformcdf(x, D(z["lower"]), D(z["upper"]))
        else:
            v = diffcdf(
                x,
                *[
                    D(z[k])
                    for k in [
                        "participation_lower",
                        "participation_upper",
                        "lag_lower",
                        "lag_upper",
                    ]
                ],
            )
        ans += D(z["weight"]) * v
    return ans


def score(a, cs):
    pb = cdf(a + D(".8"), cs) - cdf(a - D(".8"), cs)
    anyp = cdf(a + 6, cs) - cdf(a - 6, cs)
    pp = anyp - pb
    return {
        "answer": str(a),
        "bullseye": str(pb),
        "partial_only": str(pp),
        "miss": str(1 - anyp),
        "displayed_amount_at1000": str(pb * 3500 + pp * 2250),
    }


def grid(cs):
    return [score(D(n) / 10, cs) for n in range(0, 1001)]


def best(rows, k):
    m = max(D(z[k]) for z in rows)
    return [z for z in rows if D(z[k]) == m]


cs = components()
g = grid(cs)
bb = best(g, "bullseye")
bp = best(g, "displayed_amount_at1000")
proposal = bp[len(bp) // 2]
# Tie convention: closest to distribution median, then lower answer. Actual original integration tie sets preserved.
quant = {}
for q in [D(".05"), D(".1"), D(".5"), D(".9"), D(".95")]:
    lo, hi = D(0), D(100)
    for _ in range(100):
        mid = (lo + hi) / 2
        if cdf(mid, cs) < q:
            lo = mid
        else:
            hi = mid
    quant[str(q)] = str((lo + hi) / 2)
proposal = min(
    bp, key=lambda z: (abs(D(z["answer"]) - D(quant["0.5"])), D(z["answer"]))
)
mean = sum(
    D(z["weight"])
    * (
        (D(z["lower"]) + D(z["upper"])) / 2
        if z["kind"] == "uniform"
        else (
            D(z["participation_lower"])
            + D(z["participation_upper"])
            - D(z["lag_lower"])
            - D(z["lag_upper"])
        )
        / 2
    )
    for z in cs
)
sens = []
for name, shift, stale in [
    ("base", D(0), D(".05")),
    ("lag_plus2", D(-2), D(".05")),
    ("participation_plus1", D(1), D(".05")),
    ("no_stale", D(0), D(0)),
    ("stale10pct", D(0), D(".10")),
]:
    cc = components(shift, stale)
    gg = grid(cc)
    sens.append(
        {
            "scenario": name,
            "best_bullseye": best(gg, "bullseye"),
            "best_displayed_amount": best(gg, "displayed_amount_at1000"),
            "at_proposed_answer": score(D(proposal["answer"]), cc),
        }
    )
# Audit saved mixture independently, rather than accept earlier claimed optimum.
old = [
    {
        "kind": "uniform",
        "lower": str(D(c) - D("1.5")),
        "upper": str(D(c) + D("1.5")),
        "weight": w,
    }
    for c, w in [
        ("32", ".05"),
        ("39", ".10"),
        ("42", ".15"),
        ("44.5", ".35"),
        ("47", ".20"),
        ("50", ".10"),
        ("55", ".05"),
    ]
]
oldgrid = grid(old)
oldaudit = {
    "best_bullseye": best(oldgrid, "bullseye"),
    "best_displayed_amount": best(oldgrid, "displayed_amount_at1000"),
}
rows = list(csv.DictReader((R / "US2026.csv").open()))


def jsint(v):
    m = re.match(r"^\s*([+-]?\d+)", v or "")
    return int(m.group(1)) if m else 0


fields = ["voted_all", "inperson_all", "accept_all", "request_all"]
current = {
    "rows": len(rows),
    "totals": {k: sum(jsint(x.get(k)) for x in rows) for k in fields},
    "positive_voted_rows": sum(jsint(x.get("voted_all")) > 0 for x in rows),
    "not_updated_today_positive": [
        {k: x[k] for k in ["state", "last_update", "voted_all"]}
        for x in rows
        if x["last_update"] != "10/7/2026" and jsint(x["voted_all"]) > 0
    ],
}
assert sum(D(z["weight"]) for z in cs) == 1
assert cdf(D(0), cs) == 0 and cdf(D(100), cs) == 1
assert D(proposal["bullseye"]) + D(proposal["partial_only"]) + D(proposal["miss"]) == 1
assert oldaudit["best_displayed_amount"][0]["answer"] == "45.2"
report = {
    "created_utc": datetime.now(timezone.utc).isoformat(),
    "kind": "declared_scenario_analytic_integration_not_backtest",
    "current_tracker": current,
    "components": cs,
    "mean": str(mean),
    "quantiles": quant,
    "payout_optima": bp,
    "bullseye_optima": bb,
    "proposal": proposal,
    "sensitivity": sens,
    "saved_mixture_audit": oldaudit,
    "verification": {
        "normalization": True,
        "nonnegative_support": True,
        "old45_2_reproduced": True,
        "cdf_boundaries": True,
    },
}
(R / "calculation-results.json").write_text(json.dumps(report, indent=2) + "\n")
(R / "candidate-grid.json").write_text(json.dumps(g, indent=2) + "\n")
p = {
    "question_id": "Q08",
    "version": "q08-completion-20261007-v1",
    "status": "READY_FOR_RESEARCH_REVIEW_WITH_TIMESTAMP_AND_JUDGMENT_LIMITATIONS",
    "approval_recorded": False,
    "unit": "millions_of_ballots",
    "target_utc": "2026-11-02T17:00:00Z",
    "target_local": "2026-11-02T12:00:00-05:00",
    "information_cutoff_utc": report["created_utc"],
    "forecast_proposal": proposal["answer"],
    "probabilities": {k: proposal[k] for k in ["bullseye", "partial_only", "miss"]},
    "displayed_amount_at_reference_stake": proposal["displayed_amount_at1000"],
    "reference_stake": "1000",
    "physical_distribution": {
        "type": "continuous_mixture_of_uniform_difference_and_uniform",
        "components": cs,
        "cdf_spec": "calculate.py diffcdf/uniformcdf; inclusive band endpoints have zero continuous probability mass",
        "conditional_on": "A UF national headline or contemporaneous official tracker file is available and accepted by resolver",
    },
    "mean": str(mean),
    "quantiles": quant,
    "scenario_inputs": {
        "participation": [[str(x) for x in z] for z in P],
        "reporting_lag": [[str(x) for x in z] for z in L],
        "normal_branch_weight": ".95",
        "stale_snapshot_branch_weight": ".05",
        "independence": "Participation and reporting lag independent within normal branch; simplifying judgment not empirical estimate",
    },
    "outage_risk": {
        "complete_unavailability_probability_judgment": ".02",
        "not_in_outcome_distribution": True,
        "reason": "No official fallback specified; missing outcome cannot be assigned an invented zero or final count",
        "availability_adjusted_scoring": False,
    },
    "verified_aggregation": "Public primary UF JS parses state integer values and sums truthy voted_all across all US.csv rows; update-date flags affect map only, not national inclusion; code says each state row is overwritten with latest update.",
    "exact_historical_noon_anchor": False,
    "empirical_backtest": False,
    "uncertainty_calibrated": False,
    "research_reliability": "low-to-moderate: aggregation verified; participation/latency weights judgmental",
    "accepted_limitations": [
        "2022 about40.8m is secondary approximate midday observation, not exact noon",
        "2018 and2022 final vintages do not identify election-eve noon",
        "Upstream state pipeline not publicly obtained; front-end latest-row carry-forward directly corroborated by code/comment",
        "Current Oct7 count cannot be linearly extrapolated through later voting-window starts",
        "No fitted turnout, latency, outage weights or forecast-error validation",
        "Returned/received not identical to fully accepted in every state; headline governs",
        "Complete outage fallback and displayed-value rounding unspecified",
    ],
    "confidence": None,
    "stake": None,
    "submission": None,
    "source_inventory": "sources.json",
    "code_artifact": "calculate.py",
    "calculation_artifact": "calculation-results.json",
    "human_acceptance_needed": [
        "headline and nearest contemporaneous file resolver treatment",
        "participation and reporting-lag judgment parameters",
        "stale/outage branch handling and independence simplification",
        "use raw millions rather than round actual before scoring",
    ],
}
(R / "proposal.json").write_text(json.dumps(p, indent=2) + "\n")
print(
    json.dumps(
        {
            k: report[k]
            for k in [
                "current_tracker",
                "mean",
                "quantiles",
                "payout_optima",
                "bullseye_optima",
                "proposal",
                "sensitivity",
                "saved_mixture_audit",
            ]
        },
        indent=2,
    )
)
