"""Actual one-question scenario calculation; analytical only, no repo imports/writers.
Grid kernels are judgment, not fitted survey errors. Finite tails at0/10 represent
all lower/higher outcomes and preserve scoring for candidate answers3.5..5.5.
"""

from pathlib import Path
from datetime import datetime, timezone
from decimal import Decimal as D
import json, math

P = Path(__file__).parent
SCENARIOS = [
    ("weak_domestic_real_value_added", 42, 0.55),
    ("export_led_stabilization", 45, 0.50),
    ("strong_late_quarter_real_output", 48, 0.55),
    ("broad_reporting_or_bridge_error", 44, 0.80),
]
WEIGHTS = [0.25, 0.55, 0.15, 0.05]


def kernel(c, q):
    coef = (1 - q) / (1 + q)
    a = {i: coef * q ** abs(i - c) for i in range(1, 100)}
    a[0] = q**c / (1 + q)  # sum i<=0
    a[100] = q ** (100 - c) / (1 + q)  # sum i>=100
    assert abs(sum(a.values()) - 1) < 1e-12
    return a


def law(w, shift=0, qs=None, centers=None):
    assert abs(sum(w) - 1) < 1e-12
    pm = {i: 0.0 for i in range(101)}
    for j, ((n, c, q), weight) in enumerate(zip(SCENARIOS, w)):
        c = (centers[j] if centers else c) + shift
        q = qs[j] if qs else q
        for i, p in kernel(c, q).items():
            pm[i] += weight * p
    assert abs(sum(pm.values()) - 1) < 1e-12 and min(pm.values()) >= 0
    return pm


def outcomes(l):
    return [{"value": format(D(i) / 10, ".1f"), "probability": p} for i, p in l.items()]


def quant(l, p):
    z = 0
    for i, v in l.items():
        z += v
        if z >= p:
            return i / 10


def stats(l):
    mean = sum(i / 10 * p for i, p in l.items())
    var = sum((i / 10 - mean) ** 2 * p for i, p in l.items())
    return {
        "mean_percent": mean,
        "variance_pp_squared": var,
        "sd_pp": math.sqrt(var),
        "quantiles": {
            str(p): quant(l, p) for p in [0.05, 0.1, 0.25, 0.5, 0.75, 0.9, 0.95]
        },
        "tail_bucket_mass": l[0] + l[100],
    }


def scores(l, a):
    x = D(a)
    b = p = miss = mean = second = 0.0
    for i, prob in l.items():
        d = abs(D(i) / 10 - x)
        if d <= D(".11"):
            pay = 2500
            b += prob
        elif d <= D(".20"):
            pay = 1750
            p += prob
        else:
            pay = 0
            miss += prob
        mean += pay * prob
        second += pay * pay * prob
    assert abs(b + p + miss - 1) < 1e-12
    return {
        "answer": format(x, ".1f"),
        "p_bullseye": b,
        "p_partial_only": p,
        "p_miss": miss,
        "expected_displayed_coins_at_1000": mean,
        "displayed_coin_variance_at_1000": second - mean * mean,
        "displayed_coin_sd_at_1000": math.sqrt(second - mean * mean),
    }


base = law(WEIGHTS)
variants = [
    ("pre_refresh_reference", law([0.30, 0.55, 0.10, 0.05], centers=[42, 44, 47, 44])),
    ("domestic_drag_weights", law([0.50, 0.30, 0.10, 0.10])),
    ("higher_real_export_translation", law([0.10, 0.50, 0.30, 0.10])),
    ("all_centers_minus_0p1", law(WEIGHTS, shift=-1)),
    ("all_centers_plus_0p1", law(WEIGHTS, shift=1)),
    (
        "broader_kernels_and_tail_reserve",
        law([0.25, 0.45, 0.15, 0.15], qs=[0.70, 0.65, 0.70, 0.85]),
    ),
]
answers = [format(D(i) / 10, ".1f") for i in range(35, 56)]
sc = [scores(base, a) for a in answers]
variants_out = []
for name, l in variants:
    candidate = [scores(l, a) for a in answers]
    best = max(candidate, key=lambda a: a["expected_displayed_coins_at_1000"])
    variants_out.append(
        {
            "name": name,
            "outcomes": outcomes(l),
            "statistics": stats(l),
            "candidate_results": candidate,
            "best_candidate": best,
        }
    )
best = max(sc, key=lambda a: a["expected_displayed_coins_at_1000"])
assumptions = [
    "Judgmental conditional regime weights0.25/0.55/0.15/0.05; regimes are mutually exclusive forecasting scenarios, not independent macro likelihoods.",
    "Scenario centers4.2/4.5/4.8/4.4%; geometric grid decayq0.55/0.50/0.55/0.80; conditional errors geometric, not empirical residuals.",
    "Oct13 PKU HSBC issuer-authored republication of exact Q3 forecast4.5% and stronger nominal customs data modestly tilt prior4.4 toward4.5; real volume/import uncertainty maintains downside branch.",
    "No duplicated multiplication of Nikkei, PKU, PMI, customs, rates or market evidence; overlapping evidence motivates one mixture.",
    "0.0 and10.0 grid endpoints are remote tail buckets preserving contest scoring3.5..5.5; bucket means/variance approximate extremely remote outliers.",
    "0.1percentage-point precision; Decimal inclusive0.11bullseye/0.20partial. Payouts are displayed amounts at1000, not netprofit or official forecasts.",
]
result = {
    "question_id": "Q02",
    "round": 2,
    "run_at": datetime.now(timezone.utc).isoformat(),
    "information_cutoff": "2026-10-14T18:24:29Z",
    "target": "ChinaQ3 2026 realYoY GDP firstprint",
    "model_status": "ANALYTICAL_JUDGMENTAL_SCENARIO_MODEL_ACTUALLY_RUN",
    "outcomes": outcomes(base),
    "variants": variants_out,
    "candidate_answers": answers,
    "candidate_results": sc,
    "statistics": stats(base),
    "recommended_analytical_answer": best["answer"],
    "recommended_answer_metrics": best,
    "components": [
        {
            "name": n,
            "weight": w,
            "center_percent": c / 10,
            "geometric_q": q,
            "conditional_outcomes": outcomes(kernel(c, q)),
        }
        for (n, c, q), w in zip(SCENARIOS, WEIGHTS)
    ],
    "assumptions": assumptions,
    "new_evidence": [
        "Oct13 PKUHSBC thinktank issuer-authored republication forecast standaloneQ3realYoY4.5%; sameforecast existedOct8, notgenuinelynewindependent estimate",
        "Oct14 USDexports36.3 vs Reuters25.5 expectation/imports31vs24.5",
        "Oct14 yuan exports29.6/imports24.6; Q3nominaltotaltrade22.3",
        "Oct14 officialPBoCrepublication: first9mTSFflow27.46tn,2.63tnlessYoY; householdloans-1.03tn, reinforces domesticdrag",
        "Oct14 primarymarketpage4.3–4.6bracket71% versusbuyquote73%; notassumedphysical",
    ],
    "limitations": [
        "No matched historical firstprint survey-error archive; kernels and regimeweights are analystjudgment, notcalibrated.",
        "PKU4.5 Oct13publication republicates olderforecast; underlyinginformationcutoff unknown; notposttradeupdated.",
        "No fresh13–14 exactReutersGDPmedian acquired; PKUforecast notsurveyconsensus.",
        "Exports nominalprices/volumes/domesticvalueadded and imports needseparation; no GDPmultiplier mechanicallyestimated.",
        "Marketendpoint/freshquote discrepancies notresolved; marketPMF not copied.",
        "Modelvariants are sensitivity distributions, notcalibratedprobability of basePMFbeingwrong.",
        "No actualGDP outcome or winningpayoutsemantics validation.",
        "No officialstatewrites or stakes/confidence assigned.",
    ],
}
result["base_answer_stress_range"] = {
    k: [
        min(
            v["candidate_results"][answers.index(best["answer"])][k]
            for v in variants_out
        ),
        max(
            v["candidate_results"][answers.index(best["answer"])][k]
            for v in variants_out
        ),
    ]
    for k in [
        "p_bullseye",
        "p_partial_only",
        "p_miss",
        "expected_displayed_coins_at_1000",
    ]
}
(P / "model-output.json").write_text(json.dumps(result, indent=2) + "\n")
print(
    json.dumps(
        {
            k: result[k]
            for k in [
                "statistics",
                "recommended_analytical_answer",
                "recommended_answer_metrics",
                "base_answer_stress_range",
            ]
        },
        indent=2,
    )
)
print("Variantbest", [(v["name"], v["best_candidate"]["answer"]) for v in variants_out])
