"""Research-only Q01 arithmetic and explicit judgment scenarios; no decision writes."""

from pathlib import Path
from decimal import Decimal as D
import json, sys, datetime, hashlib

ROOT = Path(".")
sys.dont_write_bytecode = True

from marketmind.models import PayoutDefinition
from marketmind.scoring import distribution_band_probabilities
from marketmind.forecasting.distributions import DiscreteDistribution

OUT = Path(__file__).resolve().parent
values = ["3.0", "3.2", "3.3", "3.4", "3.5", "3.6", "3.7", "3.8", "3.9", "4.0", "4.2"]
profiles = {
    "base_judgment": [
        ".01",
        ".02",
        ".02",
        ".10",
        ".20",
        ".30",
        ".20",
        ".10",
        ".02",
        ".02",
        ".01",
    ],
    "wide_stress": [
        ".025",
        ".05",
        ".05",
        ".125",
        ".15",
        ".20",
        ".15",
        ".125",
        ".05",
        ".05",
        ".025",
    ],
    "narrow_sensitivity": [
        ".005",
        ".01",
        ".01",
        ".05",
        ".25",
        ".35",
        ".25",
        ".05",
        ".01",
        ".01",
        ".005",
    ],
}
profiles["center_down_0.1"] = profiles["base_judgment"]
profiles["center_up_0.1"] = profiles["base_judgment"]
payout = PayoutDefinition(D("1000"), D(".11"), D(".2"), D("2500"), D("1750"), D("0"))
results = {}
for label, weights in profiles.items():
    shift = (
        D("-.1")
        if label == "center_down_0.1"
        else D(".1")
        if label == "center_up_0.1"
        else D("0")
    )
    scenario_values = [str(D(v) + shift) for v in values]
    dist = DiscreteDistribution.from_weights(scenario_values, weights)
    candidates = []
    for candidate in ["3.4", "3.5", "3.6", "3.7", "3.8"]:
        probabilities = distribution_band_probabilities(dist, D(candidate), payout)
        candidates.append(
            {
                "answer": candidate,
                "p_bullseye": str(probabilities[0]),
                "p_partial_only": str(probabilities[1]),
                "p_miss": str(probabilities[2]),
                "expected_displayed_payout_at_1000": str(
                    probabilities[0] * 2500 + probabilities[1] * 1750
                ),
            }
        )
    results[label] = {
        "classification": "ASSUMPTION / ANALYTICAL JUDGMENT; not empirical calibration",
        "distribution": [
            {"value": v, "weight": w} for v, w in zip(scenario_values, weights)
        ],
        "mean": str(sum(v * w for v, w in zip(dist.values, dist.weights))),
        "quantiles": {
            str(p): str(dist.quantile(D(p))) for p in [".05", ".25", ".5", ".75", ".95"]
        },
        "candidate_answers": candidates,
    }

aug = list(map(D, ["4.211", "4.141", "4.182", "4.218", "4.207"]))
sep = list(map(D, ["4.295", "4.455", "4.610", "4.603"]))
a, s = sum(aug) / len(aug), sum(sep) / len(sep)
bridge = [
    {
        "exact_yoy": str(D(i) / 10),
        "implied_sep_index": str(D("324.800") * (1 + D(i) / 1000)),
        "required_nsa_mom": str(
            100 * (D("324.800") * (1 + D(i) / 1000) / D("334.980") - 1)
        ),
    }
    for i in range(33, 40)
]
result = {
    "run_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    "repository_head": "9e403e210b83d5ed9fe08718e68ca5e8b57fd1c4",
    "code_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    "method": "Decimal arithmetic using read-only existing distribution/scoring utilities",
    "backtest_performed": False,
    "scenario_results": results,
    "gasoline_proxy": {
        "august_simple_average": str(a),
        "september_simple_average": str(s),
        "percent_change": str(100 * (s / a - 1)),
        "warning": "weekly unweighted retail proxy, not CPI gasoline nor an independently additive signal",
    },
    "annual_index_bridge": bridge,
}
(OUT / "calculation-results.json").write_text(json.dumps(result, indent=2) + "\n")
print(json.dumps(result, indent=2))
