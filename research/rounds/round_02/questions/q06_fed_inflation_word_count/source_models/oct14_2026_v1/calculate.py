"""Q06 judgment scenario PMF; reproducible research, no official state writer.

Nonnegative discrete exponential-distance kernels supply explicit tails. Kernel
shape and every branch weight are judgments, not fitted Bayesian likelihoods.
All plausible branches are averaged, never reduced to their modal path.
"""

import copy
import json
import math
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).parent
MAX_COUNT = 400
BASE = {
    "format_weights": [0.30, 0.55, 0.15],
    "format_centres": [5.0, 7.5, 11.5],
    "policy_weights": [0.75, 0.23, 0.02],
    "policy_shifts": [0.0, 1.25, -0.5],
    "focus_weights": [0.35, 0.45, 0.20],
    "focus_shifts": [-0.75, 0.0, 0.75],
    "parameter_shifts": [-1.0, 0.0, 1.0],
    "parameter_weights": [0.25, 0.50, 0.25],
    "kernel_scales": [1.5, 2.5, 4.0],
    "scale_weights": [0.60, 0.30, 0.10],
    "unknown_template_mass": 0.10,
    "unknown_template_centre": 9.0,
    "unknown_template_scale": 6.0,
}


def kernel(centre, scale):
    # Infinite nonnegative support has weights exp(-abs(k-c)/s). Values above
    # MAX_COUNT are computationally omitted, NOT impossible physical outcomes.
    raw = [math.exp(-abs(k - centre) / scale) for k in range(MAX_COUNT + 1)]
    q = math.exp(-1 / scale)
    tail = math.exp(-(MAX_COUNT + 1 - centre) / scale) / (1 - q)
    total = math.fsum(raw) + tail
    tail_probability = tail / total
    # Renormalize represented values; explicit approximation error is exposed.
    represented = math.fsum(raw)
    return [v / represented for v in raw], tail_probability


def law(p):
    pmf = [0.0] * (MAX_COUNT + 1)
    omitted = 0.0
    branches = []
    for fi, (fw, fc) in enumerate(zip(p["format_weights"], p["format_centres"])):
        for pi, (pw, ps) in enumerate(zip(p["policy_weights"], p["policy_shifts"])):
            for ii, (iw, ishift) in enumerate(
                zip(p["focus_weights"], p["focus_shifts"])
            ):
                branch_weight = fw * pw * iw
                branches.append(
                    {
                        "format": ["compact", "continuity", "expanded"][fi],
                        "policy": ["hold", "hike", "unexpected_cut"][pi],
                        "inflation_focus": ["measured", "balanced", "persistent"][ii],
                        "weight": branch_weight,
                        "centre_before_parameter_uncertainty": fc + ps + ishift,
                    }
                )
                for dw, d in zip(p["parameter_weights"], p["parameter_shifts"]):
                    for sw, s in zip(p["scale_weights"], p["kernel_scales"]):
                        w = (1 - p["unknown_template_mass"]) * branch_weight * dw * sw
                        k, t = kernel(fc + ps + ishift + d, s)
                        omitted += w * t
                        for n, v in enumerate(k):
                            pmf[n] += w * v
    k, t = kernel(p["unknown_template_centre"], p["unknown_template_scale"])
    omitted += p["unknown_template_mass"] * t
    for n, v in enumerate(k):
        pmf[n] += p["unknown_template_mass"] * v
    total = math.fsum(pmf)
    assert abs(total - 1) < 1e-12
    return [v / total for v in pmf], omitted, branches


def shifted(pmf, delta):
    r = [0.0] * len(pmf)
    for y, p in enumerate(pmf):
        r[max(0, min(MAX_COUNT, y + delta))] += p
    return r


def rows(pmf):
    return [{"value": str(y), "probability": p} for y, p in enumerate(pmf)]


def score(pmf, a):
    bull = pmf[a]
    partial = math.fsum(p for y, p in enumerate(pmf) if 0 < abs(y - a) <= 3)
    miss = 1 - bull - partial
    ev = 3500 * bull + 2250 * partial
    second = 3500**2 * bull + 2250**2 * partial
    return {
        "answer": str(a),
        "p_bullseye": bull,
        "p_partial_only": partial,
        "p_miss": miss,
        "expected_displayed_return": ev,
        "displayed_return_variance": second - ev**2,
        "displayed_return_sd": math.sqrt(max(0, second - ev**2)),
    }


def describe(pmf):
    mean = math.fsum(y * p for y, p in enumerate(pmf))
    var = math.fsum((y - mean) ** 2 * p for y, p in enumerate(pmf))
    c = 0.0
    quantiles = {}
    for y, p in enumerate(pmf):
        c += p
        for q in [0.025, 0.1, 0.5, 0.9, 0.975]:
            if str(q) not in quantiles and c >= q:
                quantiles[str(q)] = y
    scores = [score(pmf, a) for a in range(MAX_COUNT + 1)]
    return {
        "mean": mean,
        "variance": var,
        "mode": max(range(len(pmf)), key=lambda y: pmf[y]),
        "quantiles": quantiles,
        "best_answer_by_expected_displayed_return": max(
            scores, key=lambda x: x["expected_displayed_return"]
        ),
        "candidate_scores": [s for s in scores if 3 <= int(s["answer"]) <= 15],
        "p_below_3": sum(pmf[:3]),
        "p_above_15": sum(pmf[16:]),
    }


main, omitted, branches = law(BASE)
variants = []


def add(name, changes):
    p = copy.deepcopy(BASE)
    p.update(changes)
    pmf, tail, _ = law(p)
    variants.append(
        {
            "name": name,
            "parameters": p,
            "outcomes": rows(pmf),
            "omitted_upper_tail_probability": tail,
            "summary": describe(pmf),
        }
    )


add("compact_format_dominates", {"format_weights": [0.60, 0.35, 0.05]})
add("expanded_format_dominates", {"format_weights": [0.10, 0.50, 0.40]})
add(
    "greater_persistent_inflation_focus",
    {"focus_weights": [0.15, 0.30, 0.55], "focus_shifts": [-0.75, 0, 1.5]},
)
add("hike_heavy", {"policy_weights": [0.43, 0.55, 0.02]})
add(
    "pre_CPI_focus_counterfactual_not_prior_approved_law",
    {"focus_weights": [0.50, 0.40, 0.10]},
)
add(
    "wide_parameter_and_unknown_counts",
    {
        "kernel_scales": [2.5, 4.0, 6.0],
        "unknown_template_mass": 0.25,
        "unknown_template_scale": 9.0,
    },
)
add("prior_count_weight_sensitivity_july_led", {"format_centres": [4.5, 6.0, 10.0]})
add(
    "prior_count_weight_sensitivity_september_led", {"format_centres": [6.0, 9.0, 13.0]}
)
for delta in [-1, 1]:
    pmf = shifted(main, delta)
    variants.append(
        {
            "name": f"segmentation_or_revision_shift_{delta:+}",
            "outcomes": rows(pmf),
            "summary": describe(pmf),
            "assumption": "Stress count convention changes by one; not evidence a discrepancy exists.",
        }
    )

summary = describe(main)
answer = int(summary["best_answer_by_expected_displayed_return"]["answer"])
stress_scores = [
    {"variant": v["name"], **score([r["probability"] for r in v["outcomes"]], answer)}
    for v in variants
]
robust = []
for a in range(3, 16):
    vals = [
        score([r["probability"] for r in v["outcomes"]], a)["expected_displayed_return"]
        for v in variants
    ]
    robust.append(
        {
            "answer": str(a),
            "minimum_variant_expected_displayed_return": min(vals),
            "maximum_variant_expected_displayed_return": max(vals),
        }
    )
payload = {
    "question_id": "Q06",
    "created_at": datetime.now(timezone.utc).isoformat(),
    "information_cutoff": "2026-10-14T19:15:02Z",
    "method": "Uncalibrated explicit judgment mixture of nonnegative integer exponential-distance kernels; no likelihood fitting or fake backtest.",
    "outcomes": rows(main),
    "variants": variants,
    "candidate_answers": [str(a) for a in range(3, 16)],
    "parameters": BASE,
    "branches": branches,
    "branch_weight_sum": math.fsum(b["weight"] for b in branches),
    "summary": summary,
    "provisional_research_answer": str(answer),
    "reference_stake": 1000,
    "bullseye_displayed_coins": 3500,
    "partial_displayed_coins": 2250,
    "stress_at_provisional_answer": stress_scores,
    "robust_candidate_comparison": robust,
    "omitted_upper_tail_probability": omitted,
    "assumptions": [
        "Format centres5/7.5/11.5 and weights30/55/15 reflect July6, June7, and September11 with two SEP-summary mentions excluded diagnostically (9), not fitted coefficients.",
        "Hold/hike/cut75/23/2 are judgment policy branches, not independently verified fresh market probabilities; policy shifts are weak judgmental count effects.",
        "Focus35/45/20 averages measured, balanced, and persistent communication cases after hot headline/core CPI; no most-probable-path shortcut.",
        "Parameter-location shifts -1/0/+1 with25/50/25, scale mixture1.5/2.5/4 with60/30/10, and10% broad unknown-template mass express model uncertainty.",
        "Multiplication of branch weights is a simplifying judgment factorisation, not an empirical independence claim; policy-focus dependence tested via stresses.",
        "Case-insensitive exact whole-word opening count; Q&A and inflationary excluded; conventions unresolved are stressed rather than treated verified.",
        "Unbounded mathematical upper tails represented to400; omitted mass explicitly bounded, not physical maximum400.",
    ],
    "new_evidence": [
        {
            "source": "https://www.federalreserve.gov/monetarypolicy/beigebook202610-summary.htm",
            "published_at": "2026-10-14T14:00:00-04:00",
            "observations_through": "2026-10-05",
            "facts": "Three districts robust price growth, eight moderate, one modest; four reported faster increases; oil pressure widespread; contracts may transmit more future price pressure; aggregate consumer/employment little changed.",
            "model_channel": "Qualitatively corroborates existing balanced and persistent inflation branches. No PMF change: old observation window and common energy shock overlap already incorporated CPI/energy evidence; anecdotal contact report is not chair drafting guidance or count likelihood.",
        },
        {
            "source": "https://www.bls.gov/news.release/cpi.nr0.htm",
            "published_at": "2026-10-14T08:30:00-04:00",
            "facts": "September headline0.6%MoM3.7%YoY; core0.3%MoM2.6%YoY; gasoline9.1%MoM supplied over half headline increase.",
            "model_channel": "Retain both sustained-inflation explanation and energy-relative-price qualification; modest shift to persistent focus versus no-CPI counterfactual, never one token per surprise.",
        },
        {
            "source": "https://www.federalreserve.gov/newsevents.htm",
            "accessed_date": "2026-10-14",
            "facts": "Latest retrieved official speech list endsOct8; no new prepared chair policy speech onOct13–14 verified. Waller discussion listedOct13; not a new chair opening.",
            "model_channel": "No direct template replacement.",
        },
    ],
    "limitations": [
        "Only three current-chair opening counts7/6/11, one no-SEP comparator; all predictive probabilities uncalibrated judgment.",
        "No exact-target professional forecast or matched traded integer law acquired.",
        "Kernel shape/scale and tail contamination are transparent assumptions, not identified by data.",
        "Oct14 BeigeBook initially inaccessible through direct opens but later verified through official landing-page HTML link; observations throughOct5 and overlapping energy evidence provide contextual corroboration without new PMF mass.",
        "First-published prepared versus final spoken transcript/corrections, case/hyphenation remain unresolved.",
        "Unknown gross-versus-profit semantics: report expected DISPLAYED coins and payout variance only, not net profit or official allocation.",
        "No official forecast, stake, confidence, approvals, submissions, app/site or Documents repository writes.",
    ],
}
(ROOT / "model-output.json").write_text(json.dumps(payload, indent=2) + "\n")
print(
    json.dumps(
        {
            "summary": summary,
            "stress": stress_scores,
            "robust": robust,
            "tail": omitted,
        },
        indent=2,
    )
)
