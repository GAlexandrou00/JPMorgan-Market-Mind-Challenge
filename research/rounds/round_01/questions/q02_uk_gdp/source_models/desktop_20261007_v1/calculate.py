"""Reproduce Q02 judgment/empirical mixture and exact bands; no decision writes."""

import json, hashlib
from pathlib import Path
from fractions import Fraction as F
from collections import defaultdict
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parent
archive_path = ROOT / "preserved-baseline-snapshot.json"
s = json.loads(archive_path.read_text())
records = [r for r in s["records"] if r["status"] == "EXTRACTED"]
# All outcomes were published before the information cutoff. Use explicit first releases.
ys = [F(r["first_release_growth"]) for r in records]
emp = defaultdict(F)
for y in ys:
    for delta, weight in [(F("-.1"), F(".2")), (F(0), F(".6")), (F(".1"), F(".2"))]:
        emp[y + delta] += weight / len(ys)
scen = {F("0"): F(".2"), F(".1"): F(".35"), F(".2"): F(".3"), F(".3"): F(".15")}
q = F(".8")
mu = F(".1")


def mass(y, weights=(F(".6"), F(".3"), F(".1"))):
    k = (y - mu) * 10
    assert k.denominator == 1
    geo = (1 - q) / (1 + q) * q ** abs(k.numerator)
    return (
        weights[0] * emp.get(y, F(0))
        + weights[1] * scen.get(y, F(0))
        + weights[2] * geo
    )


# Geometric tails are analytic, NOT zero probability outside the displayed table.
def bands(answer, weights=(F(".6"), F(".3"), F(".1"))):
    b = sum(mass(answer + F(k, 10), weights) for k in (-1, 0, 1))
    p = sum(mass(answer + F(k, 10), weights) for k in (-2, 2))
    return {
        "bullseye": float(b),
        "partial_only": float(p),
        "miss": float(1 - b - p),
        "displayed_payout_at_1000": float(2500 * b + 1750 * p),
        "exact_fractions": list(map(str, [b, p, 1 - b - p])),
    }


# Audit preserved folds against their stated first-release inputs.
audit = []
for f in s["folds"]:
    tr = [
        r
        for r in records
        if r["period"] < f["target_period"] and r["released_on"] < f["cutoff_proxy"]
    ]
    vals = [F(r["first_release_growth"]) for r in tr]
    pred = {
        "zero": F(0),
        "last_first_release": vals[-1],
        "recent_three_first_release_mean": sum(vals[-3:]) / 3,
        "expanding_first_release_mean": sum(vals) / len(vals),
    }
    assert all(pred[k] == F(v) for k, v in f["predictions"].items())
    audit.append({"target_period": f["target_period"], "passed": True})
mean = (
    F(".6") * sum(ys) / len(ys)
    + F(".3") * sum(y * w for y, w in scen.items())
    + F(".1") * mu
)


# CDF / quantiles including exact geometric left-tail sum.
def cdf(y, weights=(F(".6"), F(".3"), F(".1"))):
    k = int((y - mu) * 10)
    g = q ** (-k) / (1 + q) if k < 0 else 1 - q ** (k + 1) / (1 + q)
    return (
        weights[0] * sum(w for v, w in emp.items() if v <= y)
        + weights[1] * sum(w for v, w in scen.items() if v <= y)
        + weights[2] * g
    )


quant = {
    str(p): str(next(F(k, 10) for k in range(-100, 101) if cdf(F(k, 10)) >= F(str(p))))
    for p in [0.05, 0.1, 0.25, 0.5, 0.75, 0.9, 0.95]
}
weights_sensitivity = {
    "baseline_only": (F(1), F(0), F(0)),
    "more_base_rate": (F(".8"), F(".1"), F(".1")),
    "more_current_signal": (F(".4"), F(".5"), F(".1")),
    "double_tail_reserve": (F(".5"), F(".3"), F(".2")),
}
report = {
    "created_at": datetime.now(timezone.utc).isoformat(),
    "run_kind": "real_isolated_calculation_of_explicit_judgment_mixture",
    "first_release_sample_count": len(ys),
    "sample_mean": float(sum(ys) / len(ys)),
    "sample_records": records,
    "preserved_fold_audit": audit,
    "historical_metrics": s["metrics"],
    "empirical_kernel": {"-.1": ".2", "0": ".6", ".1": ".2"},
    "weights": {
        "smoothed_first_release_empirical": ".6",
        "current_indicator_scenarios": ".3",
        "blue_book_and_unknown_tail_reserve": ".1",
    },
    "scenario_component": [
        {"outcome": str(float(y)), "mass": str(float(w))} for y, w in scen.items()
    ],
    "tail_component": {
        "kind": "two_sided_geometric_on_0.1_grid",
        "center": ".1",
        "q": ".8",
        "formula": "P(Y=0.1+0.1*k)=(1-q)/(1+q)*q**abs(k), integer k",
    },
    "mean": float(mean),
    "quantiles_exact_fraction_strings": quant,
    "positive_probability": float(1 - cdf(F(0))),
    "negative_probability": float(cdf(F("-.1"))),
    "zero_probability": float(mass(F(0))),
    "central_mass_table": [
        {"outcome": str(float(F(k, 10))), "mass": float(mass(F(k, 10)))}
        for k in range(-10, 11)
    ],
    "outside_central_table_mass": float(cdf(F("-1.1")) + 1 - cdf(F("1"))),
    "candidate_bands": {str(float(F(k, 10))): bands(F(k, 10)) for k in range(-2, 5)},
    "sensitivity_at_proposed_point": {
        k: bands(F(".1"), w) for k, w in weights_sensitivity.items()
    },
    "limitations": [
        "18 extracted months of 31 requested, Jan2024-Jun2025; missingness is HTTP availability not random sampling.",
        "Unconditional first-release outcomes are a base rate, not vintage-survey errors.",
        "Kernel and mixture weights are declared analytical judgments, not fitted or backtest-calibrated.",
        "Geometric reserve explicitly judgmental; no claim of historical tail calibration.",
        "Original 12-fold backtest uses seven-day proxy cutoff; no improvement claim for this new mixture.",
    ],
}
(ROOT / "calculation-results.json").write_text(json.dumps(report, indent=2) + "\n")
summary = {
    "question_id": "Q02",
    "version": "q02-research-completion-20261007-v1",
    "status": "calculation_only",
    "information_cutoff_utc": "2026-10-07T17:59:15.755927+00:00",
    "forecast_proposal": "0.1",
    "unit": "percentage_points",
    "resolution_source": "ONS first-published August2026 monthly GDP bulletin, MGDP/ECYX cross-check",
    "resolution_scheduled_at": "2026-10-15T07:00:00+01:00",
    "lock_confirmed": False,
    "consensus_value": None,
    "consensus_weight": "0",
    "mean": report["mean"],
    "probabilities": bands(F(".1")),
    "confidence_slider": None,
    "stake": None,
    "submission": None,
    "distribution_spec": {
        "kind": "empirical_plus_scenario_plus_geometric_mixture",
        "weights": report["weights"],
        "historical_artifact": "preserved-baseline-snapshot.json",
        "kernel": report["empirical_kernel"],
        "scenarios": report["scenario_component"],
        "tail": report["tail_component"],
    },
    "calculation_artifact": "calculation-results.json",
    "accepted_limitations": report["limitations"],
}
(ROOT / "proposal.json").write_text(json.dumps(summary, indent=2) + "\n")
print(
    json.dumps(
        {
            k: report[k]
            for k in [
                "mean",
                "quantiles_exact_fraction_strings",
                "positive_probability",
                "candidate_bands",
                "sensitivity_at_proposed_point",
                "outside_central_table_mass",
            ]
        },
        indent=2,
    )
)
# Exact finite bucket bridge to existing production scoring, read-only imports.
import sys
from decimal import Decimal as D

sys.dont_write_bytecode = True

from marketmind.models import PayoutDefinition
from marketmind.scoring import distribution_band_probabilities
from marketmind.forecasting.distributions import DiscreteDistribution

payout = PayoutDefinition(D("1000"), D(".11"), D(".2"), D("2500"), D("1750"), D("0"))
vals = [F("-1.1")] + [F(k, 10) for k in range(-10, 11)] + [F("1.1")]
raw = [cdf(F("-1.1"))] + [mass(F(k, 10)) for k in range(-10, 11)] + [1 - cdf(F("1"))]
assert sum(raw) == 1
weights = [D(x.numerator) / D(x.denominator) for x in raw]
weights[12] = D(1) - sum(weights[:12] + weights[13:], D(0))
finite = DiscreteDistribution(
    tuple(D(x.numerator) / D(x.denominator) for x in vals), tuple(weights)
)
checks = {}
for k in range(-2, 5):
    a = D(k) / D(10)
    got = distribution_band_probabilities(finite, a, payout)
    expected = bands(F(k, 10))
    assert all(
        abs(float(got[i]) - expected[n]) < 1e-12
        for i, n in enumerate(["bullseye", "partial_only", "miss"])
    )
    checks[str(a)] = {
        "bullseye": str(got[0]),
        "partial_only": str(got[1]),
        "miss": str(got[2]),
    }
summary["finite_scoring_distribution"] = [
    {"value": str(y), "weight": str(w), "tail_bucket": i in (0, len(vals) - 1)}
    for i, (y, w) in enumerate(zip(finite.values, finite.weights))
]
summary["finite_tail_bucket_contract"] = (
    "-1.1 represents Y<=-1.1; +1.1 represents Y>=+1.1, not atoms of the physical model. Exact contest bands only for supplied candidates -0.2 through+0.4; expand grid before other candidates."
)
summary["decimal_scoring_checks"] = checks
(ROOT / "proposal.json").write_text(json.dumps(summary, indent=2) + "\n")
provenance = {}
for name in [
    "preserved-baseline-snapshot.json",
]:
    provenance[name] = {
        "sha256": hashlib.sha256((ROOT / name).read_bytes()).hexdigest(),
        "bytes": (ROOT / name).stat().st_size,
    }
sources = [
    (
        "ONS ECYX",
        "https://www.ons.gov.uk/economy/grossdomesticproductgdp/timeseries/ecyx/mgdp",
        "2026-09-11",
        "direct target identifier/current vintage",
    ),
    (
        "ONS ECY2",
        "https://www.ons.gov.uk/economy/grossdomesticproductgdp/timeseries/ecy2/mgdp",
        "2026-09-11",
        "rounded index, not substitute growth",
    ),
    (
        "ONS July GDP",
        "https://www.ons.gov.uk/economy/grossdomesticproductgdp/bulletins/gdpmonthlyestimateuk/july2026",
        "2026-09-11",
        "hard GDP momentum and October entire-series revision announcement",
    ),
    (
        "ONS Q2 national accounts",
        "https://www.ons.gov.uk/economy/grossdomesticproductgdp/bulletins/quarterlynationalaccounts/apriltojune2026",
        "2026-09-30",
        "Blue Book2026 methodology; complete indicative monthly path not acquired",
    ),
    (
        "ONS August retail",
        "https://www.ons.gov.uk/businessindustryandtrade/retailindustry/bulletins/retailsales/august2026",
        "2026-09-18",
        "hard component +0.5%",
    ),
    (
        "ONS BICS",
        "https://www.ons.gov.uk/businessindustryandtrade/business/businessservices/bulletins/businessinsightsandimpactontheukeconomy/24september2026",
        "2026-09-24",
        "turnover proxy28percent lower",
    ),
    (
        "S&P August flash",
        "https://www.spglobal.com/market-intelligence/en/news-insights/research/2026/08/uk-flash-pmi-signals-stronger-economic-growth-and-improved-confidence-in-august",
        "2026-08-21",
        "PMI52.5, quarterly signal only",
    ),
    (
        "S&P September flash",
        "https://www.spglobal.com/market-intelligence/en/news-insights/research/2026/09/uk-flash-pmi-signals-slower-growth-and-rising-inflation-in-september",
        "2026-09-23",
        "later-month proxy context",
    ),
    (
        "NIESR GDP tracker",
        "https://niesr.ac.uk/publications/growth-surprises-risks-remain",
        "2026-09-11",
        "public Q3 forecast0.7; exact August not acquired",
    ),
]
source_report = {
    "calculated_at_utc": report["created_at"],
    "source_basis": "Sources retained from the original research; this calculation makes no network requests",
    "sources": [
        {"name": n, "url": u, "published_date": d, "published_time": None, "use": v}
        for n, u, d, v in sources
    ],
    "preserved_hashes": provenance,
    "consensus": "No eligible exact-target survey was retained; the calculation assigns zero survey weight",
}
(ROOT / "sources.json").write_text(json.dumps(source_report, indent=2) + "\n")
print(
    "Decimal scoring matched all 7 candidates; distribution and input hashes saved."
)
