"""Research-only reproduction, identity diagnostics and sensitivity; no official writes."""

from pathlib import Path
from decimal import Decimal as D, ROUND_HALF_UP
import json, sys, math, datetime, hashlib

sys.dont_write_bytecode = True
ROOT = Path(".")

from marketmind.models import PayoutDefinition
from marketmind.scoring import distribution_band_probabilities
from marketmind.forecasting.distributions import DiscreteDistribution

OUT = Path(__file__).resolve().parent
history = [
    ("2023Q3", 6),
    ("2023Q4", 15),
    ("2024Q1", 9),
    ("2024Q2", 15),
    ("2024Q3", 20),
    ("2024Q4", 26),
    ("2025Q1", 22),
    ("2025Q2", 24),
    ("2025Q3", 23),
    ("2025Q4", 28),
    ("2026Q1", 25),
    ("2026Q2", 30),
]
folds = []
for i in range(5, len(history)):
    y = D(history[i][1])
    persistence = D(history[i - 1][1])
    roll = persistence + (D(history[i - 1][1]) - D(history[i - 5][1])) / 4
    folds.append(
        {
            "quarter": history[i][0],
            "actual": str(y),
            "persistence_prediction": str(persistence),
            "rolling_prediction": str(roll),
            "persistence_error_prediction_minus_actual": str(persistence - y),
            "rolling_error_prediction_minus_actual": str(roll - y),
        }
    )
metrics = {}
for method in ["persistence", "rolling"]:
    errors = [D(f[method + "_error_prediction_minus_actual"]) for f in folds]
    metrics[method] = {
        "n": len(errors),
        "MAE": str(sum(map(abs, errors)) / len(errors)),
        "RMSE": math.sqrt(float(sum(e * e for e in errors) / len(errors))),
        "bias_prediction_minus_actual": str(sum(errors) / len(errors)),
    }
conditional = {
    "A": {26: ".04", 27: ".12", 28: ".24", 29: ".30", 30: ".20", 31: ".08", 32: ".02"},
    "B": {
        28: ".03",
        29: ".08",
        30: ".18",
        31: ".28",
        32: ".25",
        33: ".12",
        34: ".05",
        35: ".01",
    },
    "C": {
        30: ".02",
        31: ".06",
        32: ".16",
        33: ".28",
        34: ".26",
        35: ".14",
        36: ".06",
        37: ".02",
    },
    "D": {
        24: ".10",
        25: ".10",
        26: ".10",
        27: ".10",
        28: ".05",
        29: ".05",
        30: ".05",
        31: ".05",
        32: ".05",
        33: ".05",
        34: ".05",
        35: ".10",
        36: ".10",
        37: ".05",
    },
}
weights = {
    "base": [".25", ".40", ".25", ".10"],
    "N3_heavy": [".15", ".40", ".35", ".10"],
    "N2_heavy": [".35", ".40", ".15", ".10"],
    "tails_doubled": [".225", ".35", ".225", ".20"],
}
payout = PayoutDefinition(D(1000), D(".62"), D(2), D(3000), D(2000), D(0))


def assess(dist):
    mean = sum(v * w for v, w in zip(dist.values, dist.weights))
    sd = (sum((v - mean) ** 2 * w for v, w in zip(dist.values, dist.weights))).sqrt()
    rows = []
    for k in range(24, 39):
        b, p, m = distribution_band_probabilities(dist, D(k), payout)
        rows.append(
            {
                "answer": str(k),
                "p_bullseye": str(b),
                "p_partial_only": str(p),
                "p_miss": str(m),
                "expected_displayed_payout_at_1000": str(3000 * b + 2000 * p),
            }
        )
    return {
        "distribution": [
            {"value": str(v), "weight": str(w)}
            for v, w in zip(dist.values, dist.weights)
        ],
        "mean": str(mean),
        "sd_diagnostic": str(sd),
        "median": str(dist.quantile(".5")),
        "candidate_answers": rows,
        "best_displayed_payout_answer": max(
            rows, key=lambda x: D(x["expected_displayed_payout_at_1000"])
        )["answer"],
        "best_bullseye_answer": max(rows, key=lambda x: D(x["p_bullseye"]))["answer"],
    }


profiles = {}
for name, ww in weights.items():
    mass = {}
    for (s, cond), w in zip(conditional.items(), ww):
        assert sum(map(D, cond.values())) == 1
        for k, p in cond.items():
            mass[k] = mass.get(k, D(0)) + D(w) * D(p)
    profiles[name] = assess(
        DiscreteDistribution.from_weights(list(mass), list(mass.values()))
    )
empirical = {}
for method, point in [("persistence", D(30)), ("rolling", D("31.5"))]:
    samples = [point - D(f[method + "_error_prediction_minus_actual"]) for f in folds]
    rounded = [v.quantize(D(1), rounding=ROUND_HALF_UP) for v in samples]
    empirical[method] = {
        "uncentered_actual_minus_prediction_errors": [
            str(-D(f[method + "_error_prediction_minus_actual"])) for f in folds
        ],
        "raw_future_samples": [str(v) for v in samples],
        "rounding": "nearest integer half up, analytical reporting assumption",
        "rounded": assess(
            DiscreteDistribution.from_weights(rounded, [1] * 7, normalize=True)
        ),
    }
# Identity reconciliation: share scenario plus residual wafer denominator; derive required N3 absolute growth.
denominators = {
    "A": [".11", ".135", ".16"],
    "B": [".10", ".125", ".15"],
    "C": [".09", ".115", ".14"],
    "D": [".05", ".13", ".22"],
}
identity = []
for s, cond in conditional.items():
    for k, p in cond.items():
        for gw, w in zip(denominators[s], [".25", ".50", ".25"]):
            growth = D(k) / 30 * (1 + D(gw)) - 1
            for n2 in {"A": [9, 12], "B": [7, 10], "C": [5, 8], "D": [3, 13]}[s]:
                other = D(100 - k - n2)
                g2 = D(n2) / 3 * (1 + D(gw)) - 1
                go = other / 67 * (1 + D(gw)) - 1
                assert abs(
                    30 * (1 + growth) + 3 * (1 + g2) + 67 * (1 + go) - 100 * (1 + D(gw))
                ) < D("1e-20")
                identity.append(
                    {
                        "scenario": s,
                        "reported_share": k,
                        "conditional_share_weight": p,
                        "wafer_growth": gw,
                        "conditional_denominator_weight": w,
                        "N2_share_assumption": n2,
                        "conditional_N2_weight": ".5",
                        "other_node_share": str(other),
                        "joint_conditional_weight": str(D(p) * D(w) * D(".5")),
                        "implied_N3_absolute_growth": str(growth),
                        "implied_N2_absolute_growth": str(g2),
                        "implied_other_wafer_growth": str(go),
                        "N3_share_identity_reconstructed": str(
                            30 * (1 + growth) / (1 + D(gw))
                        ),
                    }
                )
assert all(
    abs(D(x["N3_share_identity_reconstructed"]) - x["reported_share"]) < D("1e-20")
    for x in identity
)
# Hold implied absolute N3 growth fixed while varying denominator by +/-3pp.
denominator_stress = {}
base = profiles["base"]["distribution"]
for shock in ["-.03", ".03"]:
    shifted = [
        (D(x["value"]) * D("1.13") / (D("1.13") + D(shock))).quantize(
            D(1), rounding=ROUND_HALF_UP
        )
        for x in base
    ]
    denominator_stress[shock] = assess(
        DiscreteDistribution.from_weights(shifted, [x["weight"] for x in base])
    )
# 50/50 empirical-error stress only; no weight fitted or adopted.
emp_avg = DiscreteDistribution.from_weights(
    [x["value"] for x in empirical["persistence"]["rounded"]["distribution"]]
    + [x["value"] for x in empirical["rolling"]["rounded"]["distribution"]],
    [D(x["weight"]) / 2 for x in empirical["persistence"]["rounded"]["distribution"]]
    + [D(x["weight"]) / 2 for x in empirical["rolling"]["rounded"]["distribution"]],
    normalize=True,
)
stress_mix = DiscreteDistribution.from_weights(
    [x["value"] for x in base] + list(emp_avg.values),
    [D(x["weight"]) * D(".75") for x in base] + [w * D(".25") for w in emp_avg.weights],
    normalize=True,
)
# Scenario-weight crossover: move mass A -> C keeping B=.40,D=.10.
crossover = []
for transfer in ["0", ".025", ".05", ".075", ".10"]:
    mass = {}
    for (s, cond), w in zip(
        conditional.items(),
        [D(".25") - D(transfer), D(".40"), D(".25") + D(transfer), D(".10")],
    ):
        for k, p in cond.items():
            mass[k] = mass.get(k, D(0)) + w * D(p)
    a = assess(DiscreteDistribution.from_weights(list(mass), list(mass.values())))
    crossover.append(
        {
            "A_to_C_transfer": transfer,
            "best_answer": a["best_displayed_payout_answer"],
            "answers_31_32": [
                x for x in a["candidate_answers"] if x["answer"] in ["31", "32"]
            ],
        }
    )
robust = {}
for label, pp in [
    (
        "structural_plus_25percent_empirical_stress",
        list(profiles.values())
        + list(denominator_stress.values())
        + [assess(stress_mix)],
    ),
    (
        "expanded_including_each_full_empirical_comparator",
        list(profiles.values())
        + list(denominator_stress.values())
        + [assess(stress_mix)]
        + [x["rounded"] for x in empirical.values()],
    ),
]:
    rows = []
    for k in range(24, 39):
        evs = [
            D(
                next(x for x in a["candidate_answers"] if x["answer"] == str(k))[
                    "expected_displayed_payout_at_1000"
                ]
            )
            for a in pp
        ]
        rows.append(
            {
                "answer": str(k),
                "worst_displayed_payout": str(min(evs)),
                "maximum_regret": str(
                    max(
                        max(
                            D(x["expected_displayed_payout_at_1000"])
                            for x in a["candidate_answers"]
                        )
                        - e
                        for a, e in zip(pp, evs)
                    )
                ),
            }
        )
    robust[label] = {
        "candidate_results": rows,
        "maximin_answer": max(rows, key=lambda x: D(x["worst_displayed_payout"]))[
            "answer"
        ],
        "minimax_regret_answer": min(rows, key=lambda x: D(x["maximum_regret"]))[
            "answer"
        ],
    }
guidance = {
    "consolidated_Q3_NTD_billion_low": str(D("44.6") * 32),
    "high": str(D("45.8") * 32),
    "consolidated_growth_low": str(D("44.6") * 32 / D("1270.38") - 1),
    "high_growth": str(D("45.8") * 32 / D("1270.38") - 1),
    "July_August_sum_NTD_billion": str(D("467.580") + D("514.806")),
    "implied_September_guidance_low": str(D("44.6") * 32 - D("467.580") - D("514.806")),
    "implied_September_guidance_high": str(
        D("45.8") * 32 - D("467.580") - D("514.806")
    ),
    "annual_2025_wafer_consolidated_ratio": str(D("3272553.5") / D("3809054.3")),
}
result = {
    "run_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    "code_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    "repository_head": "9e403e210b83d5ed9fe08718e68ca5e8b57fd1c4",
    "historical_evaluation": "actual retrospective availability-ordered baseline calculation; not archived analyst-vintage backtest",
    "history": history,
    "folds": folds,
    "baseline_metrics": metrics,
    "current_baselines": {"persistence": "30", "rolling": "31.5"},
    "scenario_conditionals": conditional,
    "scenario_weights": weights,
    "profiles": profiles,
    "uncentered_empirical_error_comparators": empirical,
    "empirical_25percent_stress": assess(stress_mix),
    "identity_reconciliation": identity,
    "identity_warning": "Reverse identity diagnostic; denominator probabilities are explicit judgment and do not independently validate N3 scenario probabilities.",
    "denominator_stress": denominator_stress,
    "weight_crossover": crossover,
    "guidance_arithmetic": guidance,
    "robust_comparison": robust,
    "identity_distribution_method": "conditional share weights times conditional denominator weights; required numerator growth derived exactly for each joint node; probabilities assumed, not fitted",
}
(OUT / "calculation-results.json").write_text(json.dumps(result, indent=2) + "\n")
print(
    json.dumps(
        {
            "metrics": metrics,
            "base_mean": profiles["base"]["mean"],
            "base_best": profiles["base"]["best_displayed_payout_answer"],
            "base31": [
                x for x in profiles["base"]["candidate_answers"] if x["answer"] == "31"
            ],
            "empirical_stress_best": result["empirical_25percent_stress"][
                "best_displayed_payout_answer"
            ],
            "crossover": crossover,
            "denominator_stress_best": {
                k: v["best_displayed_payout_answer"]
                for k, v in denominator_stress.items()
            },
        },
        indent=2,
    )
)
