"""Q05 analytical distribution. Standard-library exact CDF lattice integration.
No official writes. Uncertainty assumptions are judgmental, not calibrated.
Run: python3 round2-modeling-20261014/Q05/model.py
"""

from pathlib import Path
import json, math, datetime, hashlib

P = Path(__file__).resolve().parent
H = P / "tga-history.json"
history = json.loads(H.read_text())
changes = [x["change_billions"] for x in history["calculations"]["changes"]]
LIMIT = 2500


def cdf(x, mu, b):
    return 0.5 * math.exp((x - mu) / b) if x < mu else 1 - 0.5 * math.exp(-(x - mu) / b)


def laplace(mu, b):
    # Round continuous balances to nearest whole billion; ties have zero mass.
    # Clip physically negative draws to0, overflow to2500, report end masses.
    z = {i: cdf(i + 0.5, mu, b) - cdf(i - 0.5, mu, b) for i in range(1, LIMIT)}
    z[0] = cdf(0.5, mu, b)
    z[LIMIT] = 1 - cdf(LIMIT - 0.5, mu, b)
    return z


def mix(branches):
    assert abs(sum(w for _, w in branches) - 1) < 1e-12
    out = {i: 0.0 for i in range(LIMIT + 1)}
    for dist, w in branches:
        for i, p in dist.items():
            out[i] += w * p
    assert abs(sum(out.values()) - 1) < 1e-10
    return out


def law(shift=0, error_scale=1, weights=(0.80, 0.15, 0.05), regimes=(0.75, 0.15, 0.10)):
    # Wrightson cash forecast reconstructed as878+44+32−5=949.
    # Each regime applies a SHARED flow surprise, not independent daily noise.
    conditional = [
        (laplace(949 + shift, 20 * error_scale), regimes[0]),
        (laplace(919 + shift, 30 * error_scale), regimes[1]),
        (laplace(979 + shift, 25 * error_scale), regimes[2]),
    ]
    bridge = mix(conditional)
    # Existing real two-week cash changes are not forecast residuals.
    # This branch deliberately represents failure of calendar conditioning.
    fallback = mix(
        [
            (laplace(920.214 + x + shift, 12 * error_scale), 1 / len(changes))
            for x in changes
        ]
    )
    # Broad operational/regime reserve, centered on updated professional anchor.
    tail = laplace(949 + shift, 100 * error_scale)
    return mix([(bridge, weights[0]), (fallback, weights[1]), (tail, weights[2])])


def scoring(dist, a):
    b = sum(p for y, p in dist.items() if abs(y - a) <= 28)
    q = sum(p for y, p in dist.items() if 28 < abs(y - a) <= 50)
    m = 1 - b - q
    e = 2500 * b + 1750 * q
    v = 2500**2 * b + 1750**2 * q - e**2
    return {
        "answer": str(a),
        "p_bullseye": b,
        "p_partial_only": q,
        "p_miss": m,
        "expected_displayed_coins_at_1000": e,
        "displayed_coin_variance": v,
        "displayed_coin_sd": math.sqrt(max(0, v)),
    }


def quantile(dist, q):
    s = 0
    for y, p in sorted(dist.items()):
        s += p
        if s >= q:
            return y
    return LIMIT


def summary(dist):
    mean = sum(y * p for y, p in dist.items())
    v = sum((y - mean) ** 2 * p for y, p in dist.items())
    return {
        "mean_bn": mean,
        "variance_bn2": v,
        "sd_bn": math.sqrt(v),
        "quantiles_bn": {
            str(q): quantile(dist, q)
            for q in [0.025, 0.05, 0.10, 0.25, 0.50, 0.75, 0.90, 0.95, 0.975]
        },
        "mass_at_physical_floor": dist[0],
        "mass_at_upper_overflow_bucket": dist[LIMIT],
    }


def rows(d):
    return [{"value": str(y), "probability": p} for y, p in sorted(d.items()) if p > 0]


base = law()
candidates = list(range(850, 1021))
best = max(
    candidates, key=lambda a: scoring(base, a)["expected_displayed_coins_at_1000"]
)
variants = [
    ("anchor_down_20", law(shift=-20)),
    ("anchor_up_20", law(shift=20)),
    ("forecast_error_1_5x", law(error_scale=1.5)),
    ("forecast_error_2x", law(error_scale=2)),
    (
        "combined_down20_error1_5_tail10",
        law(shift=-20, error_scale=1.5, weights=(0.75, 0.15, 0.10)),
    ),
    ("fallback_30pct", law(weights=(0.65, 0.30, 0.05))),
    ("tail_10pct", law(weights=(0.75, 0.15, 0.10))),
    ("downside_regime_30pct", law(regimes=(0.60, 0.30, 0.10))),
    ("professional_bridge_only", law(weights=(1, 0, 0))),
    ("persistence_empirical_only", law(weights=(0, 1, 0))),
]
stress = []
for name, d in variants:
    a = max(candidates, key=lambda a: scoring(d, a)["expected_displayed_coins_at_1000"])
    stress.append(
        {
            "name": name,
            "at_base_answer": scoring(d, best),
            "variant_best_answer": str(a),
            "variant_best_score": scoring(d, a),
            "distribution_summary": summary(d),
        }
    )
assumptions = [
    "Professional projected cash is treated as closing TGA proxy for Wednesday H4.1; common-date reconciliation unavailable.",
    "Calendar bridge center878+44+32−5=949; forecast quantities, not realized cash.",
    "Within calendar branch shared regimes: ordinary75%center949, downside15%center919, upside10%center979. Regime deviations represent correlated receipt/outlay errors.",
    "Conditional operational errors use discretized Laplace scales20/30/25bn. These scales are analytical judgments, NOT estimated Wrightson forecast errors.",
    "Top-level bridge80%, unconditional historical fallback15%, broad tails5%; not fitted weights or independent evidence multiplication.",
    "Historical fallback now starts at Oct13 actual920.214bn and uses six overlapping two-week cash changes despite eight-day target horizon, plus Laplace12bn. It represents missed calendar conditioning, NOT calibrated analyst error.",
    "Broad reserve Laplace100bn; probabilities outside0..2500 clipped to endpoint buckets and separately reported.",
    "Confidence is not assigned and does not enter modeled reward. Bonuses excluded. Round2 scaling/gross-v-profit remain unknown.",
    "All branch uncertainty is averaged into full PMF before scoring; no lucky scenario selected.",
]
news = [
    {
        "date": "2026-10-14",
        "source": "https://www.wrightson.com/commentary/treasury-commentary-for-wednesday-october-14-2026",
        "claim": "Projected Oct21 cash949bn; projected Oct14cash878bn; Oct15principal lessinterest44bn and Oct20net32bn.",
    },
    {
        "date": "2026-10-13",
        "source": "https://www.wrightson.com/commentary/treasury-commentary-for-tuesday-october-13-2026",
        "claim": "Previous projected Oct21cash956bn. Oct14publication reduces path by7bn. Revision is NOT realized forecast error.",
    },
]
limits = [
    "No archived actual-minus-Wrightson errors acquired; all claimed band probabilities are conditional model judgments.",
    "October13 DTS acquired at final check: closing920.214bn. Daily cash is a proxy for H4.1 Wednesday TGA; same-day reconciliation unverified.",
    "Six historical errors are overlapping cash CHANGES, not comparable analyst errors; tiny effective sample.",
    "No production rolling-vintage backtest performed; existing descriptive persistence MAE57.307bn is not cash-bridge skill.",
    "Projection source definition match and corrections/tie rounding need resolution checks.",
    "Choice of branch weights and errors materially changes payouts; predictive coverage is not calibrated.",
    "Separate downside/upside cash regimes do not establish calibrated dependence with other questions.",
]
output = {
    "schema_version": 1,
    "question_id": "Q05",
    "information_cutoff": "2026-10-14T22:39:17.902434+00:00",
    "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    "status": "NUMERICAL_RESEARCH_PROPOSAL_ONLY",
    "outcomes": rows(base),
    "variants": [{"name": n, "outcomes": rows(d)} for n, d in variants],
    "candidate_answers": [str(a) for a in candidates],
    "proposed_answer": str(best),
    "base_summary": summary(base),
    "score_at_proposed_answer": scoring(base, best),
    "candidate_scores": [scoring(base, a) for a in candidates],
    "stress_results": stress,
    "assumptions": assumptions,
    "new_evidence": news,
    "limitations": limits,
    "conditional_branch_parameters": {
        "top_level": {
            "calendar_bridge": 0.80,
            "empirical_missed_calendar": 0.15,
            "broad_operational_tails": 0.05,
        },
        "calendar_regimes": [
            {"name": "ordinary", "weight": 0.75, "center": 949, "laplace_scale_bn": 20},
            {"name": "downside", "weight": 0.15, "center": 919, "laplace_scale_bn": 30},
            {"name": "upside", "weight": 0.10, "center": 979, "laplace_scale_bn": 25},
        ],
    },
    "cash_bridge": {
        "start_oct14_projected": 878,
        "net_financing_after_interest_oct15": 44,
        "net_financing_oct20": 32,
        "implied_nondebt_net_flow_to_oct21": -5,
        "target": 949,
    },
    "input_history_sha256": hashlib.sha256(H.read_bytes()).hexdigest(),
    "payout_interpretation": "Expected DISPLAYED coins at reference1000; neither assumed profit nor arbitrary stake return",
    "baselines": {
        "stale_wednesday_persistence": 886,
        "old_external_experimental_projection": 961,
        "latest_professional_projection": 949,
    },
    "official_state_mutated": False,
}
(P / "model-output.json").write_text(json.dumps(output, indent=2) + "\n")
print(
    json.dumps(
        {
            "proposal": best,
            "summary": output["base_summary"],
            "score": output["score_at_proposed_answer"],
            "stresses": [
                {
                    "name": x["name"],
                    "best": x["variant_best_answer"],
                    "at_base": x["at_base_answer"],
                }
                for x in stress
            ],
        },
        indent=2,
    )
)
