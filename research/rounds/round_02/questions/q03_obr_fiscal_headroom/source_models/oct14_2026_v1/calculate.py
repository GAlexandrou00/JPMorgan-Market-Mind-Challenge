"""Analytical judgment tree; no production integration or official numerical writer.
Run from this folder with python3 model.py. Standard library only.
Amounts are integer tenths of GBP billions; probabilities are explicit floats.
"""

from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from datetime import datetime, timezone
import json

OUT = Path(__file__).resolve().parent
MACROS = [(120, 70), (200, 60), (320, 100)]
POLICY_WEIGHTS = [
    (0.15, 0.45, 0.25, 0.15),
    (0.25, 0.35, 0.20, 0.20),
    (0.20, 0.25, 0.20, 0.35),
]
POLICIES = [
    "limited_change",
    "credible_buffer",
    "restore_inherited_buffer",
    "spend_available_room",
]


def rounded(value):
    return int(Decimal(str(value)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def triangular(center, radius):
    weights = {
        x: radius + 1 - abs(x - center)
        for x in range(center - radius, center + radius + 1)
    }
    total = sum(weights.values())
    return {x: w / total for x, w in weights.items()}


def normalize(pmf):
    total = sum(pmf.values())
    return {x: p / total for x, p in sorted(pmf.items()) if p > 0}


def final_center(b, policy, target):
    if policy == "limited_change":
        return b - 20
    if policy == "credible_buffer":
        # Budget response is explicitly conditional on macro headroom.
        # Partial approach to an intended buffer: consolidate when low, spend room when high.
        return rounded(0.35 * b + 0.65 * target)
    if policy == "restore_inherited_buffer":
        return max(b, 236)
    if policy == "spend_available_room":
        return b - min(100, rounded(0.35 * max(0, b)))
    raise ValueError(policy)


def make_pmf(
    macro_weights=(0.30, 0.50, 0.20),
    policy_weights=POLICY_WEIGHTS,
    credible_target=150,
    residual_radius=40,
    tail_weight=0.05,
    tail_bounds=(-100, 600),
    pre_measures=False,
    shift=0,
):
    latent = defaultdict(float)
    for j, (center, radius) in enumerate(MACROS):
        for b, pb in triangular(center, radius).items():
            if pre_measures:
                latent[b] += macro_weights[j] * pb
            else:
                for name, pk in zip(POLICIES, policy_weights[j]):
                    latent[final_center(b, name, credible_target)] += (
                        macro_weights[j] * pb * pk
                    )
    result = defaultdict(float)
    residual = triangular(0, residual_radius)
    for y, p in latent.items():
        for r, pr in residual.items():
            result[y + r + shift] += (1 - tail_weight) * p * pr
    lo, hi = tail_bounds
    for y in range(lo, hi + 1):
        result[y + shift] += tail_weight / (hi - lo + 1)
    return normalize(result)


def outcomes(pmf):
    return [{"value": f"{x / 10:.1f}", "probability": p} for x, p in pmf.items()]


def summary(pmf):
    mean = sum(x / 10 * p for x, p in pmf.items())
    var = sum((x / 10 - mean) ** 2 * p for x, p in pmf.items())
    quantiles = {}
    for q in (0.05, 0.10, 0.25, 0.50, 0.75, 0.90, 0.95):
        acc = 0
        for x, p in pmf.items():
            acc += p
            if acc >= q:
                quantiles[str(q)] = f"{x / 10:.1f}"
                break
    return {
        "mean_gbp_bn": mean,
        "variance_gbp_bn_squared": var,
        "quantiles_gbp_bn": quantiles,
        "probability_negative": sum(p for x, p in pmf.items() if x < 0),
    }


def score(pmf, a):
    bull = sum(p for x, p in pmf.items() if abs(x - a) <= 7)
    partial = sum(p for x, p in pmf.items() if 7 < abs(x - a) <= 50)
    miss = max(0.0, 1 - bull - partial)
    ev = 3500 * bull + 2250 * partial
    var = 3500**2 * bull + 2250**2 * partial - ev**2
    return {
        "answer": f"{a / 10:.1f}",
        "bullseye_probability": bull,
        "partial_only_probability": partial,
        "miss_probability": miss,
        "expected_displayed_coins_at1000": ev,
        "variance_displayed_coins": var,
    }


def main():
    variants = {
        "base": make_pmf(),
        "without_new_mizuho_anchor": make_pmf(
            macro_weights=(0.20, 0.60, 0.20), credible_target=200
        ),
        "mizuho_downside": make_pmf(
            macro_weights=(0.50, 0.40, 0.10),
            policy_weights=[(0.10, 0.60, 0.15, 0.15)] * 3,
        ),
        "buffer_restoration": make_pmf(policy_weights=[(0.15, 0.10, 0.60, 0.15)] * 3),
        "spending_heavy": make_pmf(policy_weights=[(0.15, 0.10, 0.10, 0.65)] * 3),
        "macro_upside": make_pmf(macro_weights=(0.15, 0.45, 0.40)),
        "wide_judgment_heavy_tails": make_pmf(
            residual_radius=70, tail_weight=0.15, tail_bounds=(-200, 800)
        ),
        "pre_measures_interpretation": make_pmf(pre_measures=True),
        "later_year_proxy_shift_plus6": make_pmf(shift=60),
    }
    # Covers every outcome in every stress plus both tolerance widths.
    candidate_grid = list(range(-250, 851))
    tables = {
        name: [score(pmf, a) for a in candidate_grid] for name, pmf in variants.items()
    }
    best = {
        name: max(rows, key=lambda z: z["expected_displayed_coins_at1000"])
        for name, rows in tables.items()
    }
    bull_best = max(tables["base"], key=lambda z: z["bullseye_probability"])
    base_best = best["base"]["answer"]
    selected_index = candidate_grid.index(rounded(float(base_best) * 10))
    selected = {name: rows[selected_index] for name, rows in tables.items()}
    # These describe model disagreement, not confidence bounds.
    envelope = {
        key: {
            "minimum": min(row[key] for row in selected.values()),
            "maximum": max(row[key] for row in selected.values()),
        }
        for key in (
            "bullseye_probability",
            "partial_only_probability",
            "miss_probability",
            "expected_displayed_coins_at1000",
            "variance_displayed_coins",
        )
    }
    # Core method stresses exclude definition-mismatch/later-year interpretation.
    core = [
        name
        for name in variants
        if name not in ("pre_measures_interpretation", "later_year_proxy_shift_plus6")
    ]
    robust = max(
        range(len(candidate_grid)),
        key=lambda i: min(
            tables[n][i]["expected_displayed_coins_at1000"] for n in core
        ),
    )
    assumptions = {
        "classification": "RESEARCHER_JUDGMENT_PHYSICAL_PMF_NOT_EMPIRICALLY_CALIBRATED",
        "macro_components": [
            {
                "center_gbp_bn": c / 10,
                "triangular_halfwidth_gbp_bn": r / 10,
                "probability": w,
            }
            for (c, r), w in zip(MACROS, (0.30, 0.50, 0.20))
        ],
        "conditional_policy_rows": [
            {"macro_regime": j, "policies": dict(zip(POLICIES, w))}
            for j, w in enumerate(POLICY_WEIGHTS)
        ],
        "conditional_policy_functions": {
            "limited_change": "B -2",
            "credible_buffer": "0.35*B +0.65*15; moves toward15 conditional on B",
            "restore_inherited_buffer": "max(B,23.6)",
            "spend_available_room": "B-min(10,0.35*max(0,B))",
        },
        "judgment_residual": "Symmetric triangular ±4bn on0.1grid; subjective OBR scoring/policy uncertainty, not fitted errors",
        "tail_overlay": "5% uniform final outcomes −10 to60bn; out-of-model/rule/uncosted-policy risk judgment, not proven bound",
        "rounding": "Nearest0.1bn half-up; integer-tenth support; official boundary inclusion assumed",
        "payout": "3500 bullseye,2250 partial-only,0 miss reference1000; displayed amount, not verified net profit",
        "target": "Post-measures2029–30 current budget; targetyear/prepost wording still officially unknown",
        "conditional_dependence": "Policy distribution differs by macro regime and policy effects depend on macro level; residual independence conditional on branch is a simplifying assumption",
    }
    result = {
        "question_id": "Q03",
        "round": 2,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "outcomes": outcomes(variants["base"]),
        "variants": [
            {"name": n, "outcomes": outcomes(p), "summary": summary(p)}
            for n, p in variants.items()
            if n != "base"
        ],
        "candidate_answers": [f"{a / 10:.1f}" for a in candidate_grid],
        "assumptions": assumptions,
        "summary": summary(variants["base"]),
        "analytical_proposal": base_best,
        "proposal_basis": "Maximum base expected displayed reward on exhaustive0.1grid; sensitivity-aware research proposal, no official decision",
        "bullseye_only_proposal": bull_best["answer"],
        "bullseye_only_score": bull_best,
        "candidate_scoring": tables,
        "best_by_variant": best,
        "proposal_by_variant": selected,
        "proposal_stress_envelope": envelope,
        "core_maximin_diagnostic": {
            "answer": f"{candidate_grid[robust] / 10:.1f}",
            "minimum_expected_displayed_coins": min(
                tables[n][robust]["expected_displayed_coins_at1000"] for n in core
            ),
            "included_variants": core,
            "not_portfolio_or_stake_optimizer": True,
        },
        "new_evidence": [
            "Oct14Mizuho strategist commentary: current headroom near12bn and conditional credible post-Budget buffer near15bn; acquired indexed full text while direct fetch failed; source quality discounted"
        ],
        "limitations": [
            "No calibrated comparable-vintage errors or backtest skill metrics",
            "All regime/policy/shape/tail weights are researcher judgments",
            "Mizuho is a conditional opinion with prior-target labeling problem, not exactOBRconsensus",
            "Exacttargetyear/prepost precedence/negative entry/corrections/lock unknown",
            "Only October13–14new evidence refresh; earlier verified dossier reused",
            "No fresh complete curve/readyreckoner quantitative bridge",
            "Finite support does not establish impossible outcomes outside it",
        ],
        "state_integrity": {
            "official_records_modified": False,
            "Documents_repos_written": False,
            "stakes_or_confidence_created": False,
            "approved": False,
        },
    }
    for name, pmf in variants.items():
        assert abs(sum(pmf.values()) - 1) < 1e-10, name
        assert all(p >= 0 for p in pmf.values())
    for rows in tables.values():
        assert all(
            abs(
                z["bullseye_probability"]
                + z["partial_only_probability"]
                + z["miss_probability"]
                - 1
            )
            < 1e-10
            for z in rows
        )
    (OUT / "model-output.json").write_text(json.dumps(result, indent=2) + "\n")
    print(
        json.dumps(
            {
                "analytical_proposal": base_best,
                "base_summary": result["summary"],
                "base_score": selected["base"],
                "stress_envelope": envelope,
                "core_maximin": result["core_maximin_diagnostic"],
                "best_by_variant": best,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
