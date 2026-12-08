"""Q08 conditional judgment model. Research only; no official-state writer.
Run python3 model.py. Standard library, deterministic, no network or fitted weights.
"""

import json, math, bisect, hashlib
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parent
N = 20000
# (long-duration remaining-arrangement revenue, other/new/short revenue), $m.
# bounds and modes below are analyst judgments, NOT disclosed quarterly contract prices.
PARAM = {
    "persistent_lower": {
        "delayed": ((0, 15, 70), (0, 45, 140)),
        "ordinary": ((0, 45, 110), (20, 95, 210)),
        "batch": ((20, 100, 220), (60, 175, 400)),
    },
    "timing_rebound": {
        "delayed": ((0, 25, 90), (20, 110, 240)),
        "ordinary": ((10, 65, 150), (70, 220, 450)),
        "batch": ((35, 120, 260), (180, 375, 700)),
    },
    "near_old_regime": {
        "delayed": ((0, 35, 110), (60, 180, 360)),
        "ordinary": ((15, 90, 200), (140, 320, 620)),
        "batch": ((50, 160, 287), (250, 500, 950)),
    },
}
TIMING = {
    "persistent_lower": [0.30, 0.55, 0.15],
    "timing_rebound": [0.15, 0.55, 0.30],
    "near_old_regime": [0.10, 0.50, 0.40],
}


def tri(lo, mode, hi):
    # Discrete triangular kernel, one dollar million grid; endpoints nonzero by halfcell convention.
    p = {}
    for y in range(lo, hi + 1):
        if y <= mode:
            w = (y - lo + 0.5) / (mode - lo + 0.5)
        else:
            w = (hi - y + 0.5) / (hi - mode + 0.5)
        p[y] = w
    z = sum(p.values())
    return {v: w / z for v, w in p.items()}


def scale_law(p, fac):
    r = {}
    for v, w in p.items():
        y = int(math.floor(v * fac + 0.5))
        r[y] = r.get(y, 0) + w
    return r


def independent_sum(a, b):
    r = {}
    for x, p in a.items():
        for y, q in b.items():
            r[x + y] = r.get(x + y, 0) + p * q
    return r


def comonotone_sum(a, b):
    # Exact coupling of sorted discrete quantile intervals; keeps marginals.
    aa = sorted(a.items())
    bb = sorted(b.items())
    i = j = 0
    pa = aa[0][1]
    pb = bb[0][1]
    r = {}
    while i < len(aa) and j < len(bb):
        w = min(pa, pb)
        v = aa[i][0] + bb[j][0]
        r[v] = r.get(v, 0) + w
        pa -= w
        pb -= w
        if pa < 1e-14:
            i += 1
            if i < len(aa):
                pa = aa[i][1]
        if pb < 1e-14:
            j += 1
            if j < len(bb):
                pb = bb[j][1]
    z = sum(r.values())
    return {v: w / z for v, w in r.items()}


def combine(items):
    r = {}
    for mass, law in items:
        for v, w in law.items():
            r[v] = r.get(v, 0) + mass * w
    z = sum(r.values())
    assert abs(z - 1) < 1e-9, z
    return {v: w / z for v, w in sorted(r.items()) if w > 0}


def build(
    weights, shift=1, dependence=0.20, risk=0.05, wide_tail=10000, shape="triangular"
):
    core = []
    branches = []
    for regime, wr in zip(PARAM, weights):
        for transfer, wt in zip(["delayed", "ordinary", "batch"], TIMING[regime]):
            # Shared contract-transfer timing governs BOTH components, inducing dependence.
            baseL, baseS = PARAM[regime][transfer]
            for demand, wd in [(0.85, 0.25), (1, 0.50), (1.15, 0.25)]:
                Lraw = scale_law(tri(*baseL), shift * demand)
                L = {}
                for v, p in Lraw.items():
                    L[min(287, v)] = L.get(min(287, v), 0) + p
                S = scale_law(tri(*baseS), shift * demand)
                indep = independent_sum(L, S)
                comono = comonotone_sum(L, S)
                cond = combine([(1 - dependence, indep), (dependence, comono)])
                w = wr * wt * wd
                core.append((w, cond))
                branches.append(
                    {
                        "regime": regime,
                        "transfer": transfer,
                        "shared_contract_volume_factor": demand,
                        "core_probability": w,
                        "unconditional_probability": (1 - risk) * w,
                        "conditional_mean": sum(v * p for v, p in cond.items()),
                    }
                )
    corelaw = combine(core)
    # No omitted tail within these explicitly bounded judgment laws. Broad contaminating law protects against unmodeled contracts.
    # Tail support limits are assumptions, not empirically proved bounds. upper_support stress doubles 10000 to20000.
    uncertainty = combine([(0.80, tri(0, 180, 1200)), (0.20, tri(0, 1000, wide_tail))])
    law = combine([(1 - risk, corelaw), (risk, uncertainty)])
    if shape == "wide_triangular_shape":
        # Alternative transparent judgment kernel, no invalid old-regime residual reuse.
        law = combine([(0.50, law), (0.50, tri(0, 180, 700))])
    return law, branches


def points(p):
    return [{"value": str(v), "probability": w} for v, w in sorted(p.items())]


def compilelaw(p):
    pref = [0.0] * (N + 2)
    for i in range(N + 1):
        pref[i + 1] = pref[i] + p.get(i, 0)
    assert abs(pref[-1] - 1) < 1e-9
    mean = sum(v * w for v, w in p.items())
    var = sum(w * (v - mean) ** 2 for v, w in p.items())
    return pref, mean, var


def score(comp, a):
    c, _, _ = comp

    def band(t):
        return c[min(N, a + t) + 1] - c[max(0, a - t)]

    pb = band(31)
    pp = band(100) - pb
    pm = max(0, 1 - pb - pp)
    ev = 3000 * pb + 2000 * pp
    var = pb * (3000 - ev) ** 2 + pp * (2000 - ev) ** 2 + pm * ev**2
    return {
        "answer": str(a),
        "p_bullseye": pb,
        "p_partial_only": pp,
        "p_miss": pm,
        "p_partial_or_better": pb + pp,
        "p_outside_bullseye": 1 - pb,
        "expected_displayed_payout": ev,
        "displayed_payout_variance": var,
        "displayed_payout_sd": math.sqrt(var),
        "net_if_display_is_gross": ev - 1000,
        "net_if_win_display_is_profit": ev - 1000 * pm,
    }


def main():
    configs = [
        ("central", dict(weights=[0.70, 0.25, 0.05])),
        ("lower_regime_heavier", dict(weights=[0.85, 0.13, 0.02])),
        ("timing_rebound_heavier", dict(weights=[0.50, 0.40, 0.10])),
        ("centers_20pct_lower", dict(weights=[0.70, 0.25, 0.05], shift=0.80)),
        ("centers_20pct_higher", dict(weights=[0.70, 0.25, 0.05], shift=1.20)),
        (
            "strong_component_dependence",
            dict(weights=[0.70, 0.25, 0.05], dependence=0.80),
        ),
        ("model_risk_10pct", dict(weights=[0.70, 0.25, 0.05], risk=0.10)),
        ("tail_support_20000", dict(weights=[0.70, 0.25, 0.05], wide_tail=20000)),
        (
            "wide_judgment_error_law",
            dict(weights=[0.70, 0.25, 0.05], shape="wide_triangular_shape"),
        ),
    ]
    laws = {}
    branch = None
    for name, kw in configs:
        laws[name], br = build(**kw)
        if name == "central":
            branch = br
    compiled = {k: compilelaw(v) for k, v in laws.items()}
    # Entire integer answer domain covering every law support plus100. Nonnegative reported revenue assumption.
    answers = list(range(N + 1))
    best = {}
    rows = {}
    for name, c in compiled.items():
        scored = [score(c, a) for a in answers]
        best[name] = {
            "payout": max(
                scored, key=lambda r: (r["expected_displayed_payout"], r["p_bullseye"])
            ),
            "bullseye": max(
                scored, key=lambda r: (r["p_bullseye"], r["expected_displayed_payout"])
            ),
        }
        rows[name] = scored
    a = int(best["central"]["payout"]["answer"])
    # robust regret alternative amongst answers; this is analysis, no optimizer state mutation.
    minimax = min(
        answers,
        key=lambda x: max(
            best[k]["payout"]["expected_displayed_payout"]
            - rows[k][x]["expected_displayed_payout"]
            for k in laws
        ),
    )
    check = sorted(
        set(
            [a, minimax, 146, 263, 398, 417]
            + [
                int(b[z]["answer"])
                for b in best.values()
                for z in ["payout", "bullseye"]
            ]
        )
    )
    candidate_summary = []
    for x in check:
        allrows = [rows[k][x] for k in laws]
        r = rows["central"][x].copy()
        r["stress_ranges"] = {
            key: [min(z[key] for z in allrows), max(z[key] for z in allrows)]
            for key in [
                "p_bullseye",
                "p_partial_only",
                "p_miss",
                "expected_displayed_payout",
            ]
        }
        r["worst_variant_regret"] = max(
            best[k]["payout"]["expected_displayed_payout"]
            - rows[k][x]["expected_displayed_payout"]
            for k in laws
        )
        candidate_summary.append(r)

    def quant(p, prob):
        c = 0
        for v, w in sorted(p.items()):
            c += w
            if c >= prob:
                return v

    summaries = {
        k: {
            "mean": c[1],
            "variance": c[2],
            "sd": math.sqrt(c[2]),
            "quantiles": {
                str(q): quant(laws[k], q)
                for q in [0.01, 0.05, 0.10, 0.25, 0.50, 0.75, 0.90, 0.95, 0.99]
            },
            "prob_above_1000": sum(w for v, w in laws[k].items() if v > 1000),
            "prob_above_1500": sum(w for v, w in laws[k].items() if v > 1500),
            "total_mass": sum(laws[k].values()),
        }
        for k, c in compiled.items()
    }
    result = {
        "question_id": "Q08",
        "round": 2,
        "status": "JUDGMENT_PMF_UNCALIBRATED_RESEARCH_PROPOSAL",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "information_cutoff": "2026-10-14T18:54:58Z",
        "outcome_unit": "USD millions",
        "outcome_grid": "whole USD million, nonnegative",
        "outcomes": points(laws["central"]),
        "variants": [
            {"name": k, "outcomes": points(v), "configuration": dict(configs)[k]}
            for k, v in laws.items()
            if k != "central"
        ],
        "candidate_answers": [str(x) for x in answers],
        "central_research_answer": str(a),
        "robust_regret_alternative": str(minimax),
        "best_answers_by_variant": best,
        "selected_candidate_analysis": candidate_summary,
        "distribution_summaries": summaries,
        "conditional_tree": branch,
        "assumptions": {
            "status": "ALL probabilities and component bounds are analyst judgments, not calibrated or issuer-disclosed quarterly revenues.",
            "regime_weights": [0.70, 0.25, 0.05],
            "justification": "Persistent lower monetization dominates because Q2 is the first full quarter after federal-rule effective date and both contract restrictions and revenue collapse were disclosed. Timing rebound remains25%; old-regime return5% protects regional surviving programs and lumpiness, not presumed repeal reversal. No new line-specific Oct13–14 fact updates these weights.",
            "conditional_transfer_weights": TIMING,
            "component_parameters": PARAM,
            "shared_contract_volume_factors": [
                {"factor": 0.85, "probability": 0.25},
                {"factor": 1, "probability": 0.50},
                {"factor": 1.15, "probability": 0.25},
            ],
            "conditional_component_coupling": "80% independent +20% comonotonic conditional on common regulation, transfer and volume nodes. Strong-dependence variant raises comonotonic share to80%.",
            "model_uncertainty_weight": 0.05,
            "model_uncertainty_laws": "Within5%:80% discrete triangular(0,180,1200),20% triangular(0,1000,10000). This1% wide-support mass is a conservative judgment unusual-contract tail, NOT measured probability model is wrong.",
            "support": "Every positive integer mass to10000 central retained. 20000-support sensitivity included. Beyond chosen support not identified, not proven impossible. No tail window extraction or censoring.",
            "legacy_stock_cap": "Existing long-duration component capped at287m, including factor stresses; new contracts modeled in other component.",
            "new_long_contracts": "Other/new/short component can include new long contracts; existingRPO component is a restricted legacy stock, neither220/4 norall future credits.",
            "cross_question_dependencies": "Closed-quarter credits can share prior global-demand and European-USD-conversion uncertainty with Q02/Q09, but future GDP/FX outcomes do not mechanically change Q3 recognized revenue. No estimated cross-question correlation; transfer timing is dominant idiosyncratic risk.",
        },
        "new_evidence": [
            {
                "publication": "2026-10-13",
                "source": "Zacks earnings preview",
                "finding": "Fresh aggregate consensus, no direct credit-line number.",
                "quantitative_weight_adjustment": 0,
            },
            {
                "publication": "2026-10-14",
                "source": "Zacks/OANDA previews",
                "finding": "Fresh margin/operational framing repeats old Q2 figure; target mismatch and source error flagged.",
                "quantitative_weight_adjustment": 0,
            },
        ],
        "limitations": [
            "Uncalibrated analyst weights/component supports; confidential geography/price/transfer data unavailable.",
            "Triangular density is transparent elicitation kernel, not empirically identified accounting-revenue law.",
            "Onlyone full post-April quarter; twelve-quarter errors cannot validate this regime.",
            "Finite judgment support is a modeling assumption, stressed to20000, not a hard economic bound.",
            "Negative credit-revenue correction possible in principle but not supported by acquired history; nonnegative grid assumed.",
            "Scoring gross/profit semantics and exact official boundary inclusivity unconfirmed.",
            "Regret sensitivity is not a statistical confidence interval or probability PMF is wrong.",
            "Late issuer disclosures may change evidence before actual lock; no schedules activated.",
        ],
        "verification": {
            "masses_normalized": True,
            "all_branches_summed": True,
            "no_stake_confidence_official_writes": True,
            "historical_errors_not_used_in_any_PMF": True,
            "model_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        },
    }
    (ROOT / "model-output.json").write_text(json.dumps(result, indent=2) + "\n")
    print(
        json.dumps(
            {
                "answer": a,
                "robust": minimax,
                "central_summary": summaries["central"],
                "selected": candidate_summary,
                "best": best,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
