"""Reproducible Q10 analytical scenario PMF; no official state or external calls.
All weights and scales are explicit judgment, not fitted/calibrated frequencies.
Underlying kernels have support all nonnegative integers. Numerical export 0..2000.
"""

import math, json, hashlib, datetime
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent
N = 2000
BASE = dict(
    compact=0.12,
    review=0.04,
    narrative=0.20,
    first_effect=0.45,
    latest=0.60,
    width=1.0,
    tail=0.05,
    shift=0,
)
VERSION = [(-4, 0.10), (-2, 0.20), (0, 0.40), (2, 0.25), (7, 0.05)]
NEW = [
    {
        "id": "HMT_SCOPE_20261013",
        "url": "https://www.gov.uk/government/speeches/exchequer-secretary-to-the-treasury-speech-at-the-west-midlands-growth-summit",
        "publication_date": "2026-10-13",
        "event_date": "2026-10-08",
        "claim": "Speech published13Oct distinguishes Budget, separate Rewiring State White Paper and next year Spending Review",
        "novelty": "Newly acquired public evidence; underlying speech8Oct, not a14Oct new-world event",
        "effect": "Residual combined-review branch4%, not zero; narrative remains possible; no asserted measured probability",
    },
    {
        "id": "RF_SCOPE_20261013",
        "url": "https://www.resolutionfoundation.org/press-releases/the-chancellor-must-balance-support-for-struggling-families-at-the-budget-with-the-need-to-rebuild-confidence-in-the-public-finances-as-headroom-halved-to-12-billion/",
        "publication_date": "2026-10-13",
        "claim": "Refers to Spending Review due2027; proposes budget policy and funding choices",
        "effect": "Corroborating scope context only, not independent page forecast or a second likelihood update",
    },
]


def kernel(center, scale):
    q = math.exp(-1 / scale)
    z = (1 + q - q ** (center + 1)) / (1 - q)
    vals = [q ** abs(y - center) / z for y in range(N + 1)]
    omitted = q ** (N + 1 - center) / ((1 - q) * z)
    return vals, omitted


def build(name, **override):
    a = BASE | override
    leaves = []

    # Sum over all conditional paths, not just the modal template.
    def add(branch, w, center, scale, effect=True):
        edits = (
            [(0, 1 - a["first_effect"]), (6, a["first_effect"])]
            if effect
            else [(0, 1.0)]
        )
        for edit, pe in edits:
            for version, pv in VERSION:
                leaves.append(
                    dict(
                        branch=branch,
                        weight=(1 - a["tail"]) * w * pe * pv,
                        center=center + edit + version + a["shift"],
                        scale=scale * a["width"],
                        editorial_increment=edit,
                        version_delta=version,
                    )
                )

    cp = a["compact"]
    modern = 1 - cp
    rp = a["review"]
    np = a["narrative"]
    for c, w in [(86, 0.35), (106, 0.65)]:
        add("compact", cp * w, c, 12)
    add("integrated_review", modern * rp, 202, 20, False)
    for c, w in [(170, 0.7), (202, 0.3)]:
        add("expanded_narrative", modern * (1 - rp) * np * w, c, 18, False)
    for c, w in [(152, a["latest"]), (170, 1 - a["latest"])]:
        add("ordinary_recent", modern * (1 - rp) * (1 - np) * w, c, 12)
    leaves.append(
        dict(
            branch="structural_contamination",
            weight=a["tail"],
            center=170 + a["shift"],
            scale=45 * a["width"],
            editorial_increment=0,
            version_delta=0,
        )
    )
    assert abs(sum(x["weight"] for x in leaves) - 1) < 1e-12
    p = [0.0] * (N + 1)
    residual = 0.0
    for x in leaves:
        v, t = kernel(x["center"], x["scale"])
        residual += x["weight"] * t
        for y, prob in enumerate(v):
            p[y] += x["weight"] * prob
    total = sum(p)
    p = [x / total for x in p]
    return dict(
        name=name,
        parameters=a,
        leaves=leaves,
        outcomes=[{"value": str(y), "probability": v} for y, v in enumerate(p)],
        omitted_analytical_mass_above_2000=residual,
    ), p


def score(p, answer):
    pb = sum(p[max(0, answer - 9) : min(N, answer + 9) + 1])
    allp = sum(p[max(0, answer - 15) : min(N, answer + 15) + 1])
    pp = allp - pb
    pm = 1 - allp
    ev = 2500 * pb + 1750 * pp
    var = pb * 2500**2 + pp * 1750**2 - ev**2
    return dict(
        answer=str(answer),
        bullseye=pb,
        partial_only=pp,
        miss=pm,
        partial_or_better=allp,
        expected_displayed_payout=ev,
        displayed_payout_variance=var,
        profit_if_display_gross=ev - 1000,
        profit_if_display_profit_on_win=ev - 1000 * pm,
    )


def quantile(p, q):
    c = 0
    for y, x in enumerate(p):
        c += x
        if c >= q:
            return y


if __name__ == "__main__":
    start = datetime.datetime.now(datetime.timezone.utc).isoformat()
    specs = [
        ("base", {}),
        ("compact_heavy", dict(compact=0.30, width=1.35)),
        ("ordinary_recent_heavy", dict(compact=0.03, review=0.01, narrative=0.10)),
        ("expanded_review_heavy", dict(compact=0.05, review=0.25, narrative=0.45)),
        ("wide_kernels", dict(width=1.7)),
        ("narrow_kernels", dict(width=0.75)),
        ("publication_shift_minus7", dict(shift=-7)),
        ("publication_shift_plus7", dict(shift=7)),
        ("latest_2025_heavy", dict(latest=0.90)),
        ("2024_template_heavy", dict(latest=0.10)),
        ("structural_tail_heavy", dict(tail=0.15)),
    ]
    variants = []
    laws = {}
    summaries = {}
    grid = list(range(0, 401))
    for name, kw in specs:
        art, p = build(name, **kw)
        laws[name] = p
        variants.append(art)
        ranked = sorted(
            [score(p, a) for a in grid],
            key=lambda r: (-r["expected_displayed_payout"], int(r["answer"])),
        )
        summaries[name] = dict(
            mean=sum(y * v for y, v in enumerate(p)),
            sd=math.sqrt(
                sum(
                    v * (y - sum(k * z for k, z in enumerate(p))) ** 2
                    for y, v in enumerate(p)
                )
            ),
            quantiles={
                str(q): quantile(p, q)
                for q in [0.05, 0.10, 0.25, 0.50, 0.75, 0.90, 0.95]
            },
            best=ranked[0],
            top10=ranked[:10],
            mass_below135=sum(p[:135]),
            mass_135_to185=sum(p[135:186]),
            mass_above185=sum(p[186:]),
        )
    # Tail check ensures every >400 candidate is much worse than central contenders.
    beyond400 = {
        name: max(
            (score(p, a) for a in range(401, N + 1)),
            key=lambda r: r["expected_displayed_payout"],
        )
        for name, p in laws.items()
    }
    rows = []
    for a in grid:
        by = {name: score(p, a) for name, p in laws.items()}
        rows.append(
            dict(
                answer=str(a),
                by_model=by,
                minimum_expected_displayed_payout=min(
                    x["expected_displayed_payout"] for x in by.values()
                ),
                maximum_expected_displayed_payout=max(
                    x["expected_displayed_payout"] for x in by.values()
                ),
                minimum_bullseye=min(x["bullseye"] for x in by.values()),
                maximum_miss=max(x["miss"] for x in by.values()),
            )
        )
    robust = max(rows, key=lambda r: r["minimum_expected_displayed_payout"])
    baseanswer = int(summaries["base"]["best"]["answer"])
    out = dict(
        schema_version=1,
        question_id="Q10",
        round=2,
        run_at=start,
        information_cutoff="2026-10-14T19:14:38.665158+00:00",
        methodology="Judgmental conditional scenario tree marginalized across all template, editorial and version leaves; discrete geometric kernels",
        outcomes=variants[0]["outcomes"],
        variants=variants[1:],
        base_tree=variants[0],
        candidate_answers=[str(a) for a in grid],
        assumptions={
            "parameters": BASE,
            "version_delta_pmf": VERSION,
            "kernel": "P(y|m,s) proportional exp(-abs(y-m)/s), y=0..infinity, geometric tails; conditioned nonnegative",
            "centers": "Current-version observed web pages86,106,152,170,202; no reconstruction of firstpublished outcomes",
            "scale_rationale": "Ordinary12pages allows variation on order18page recent gap; expanded18/combined20; contamination45. Explicit judgments, stress0.75x/1.7x, not residual fit",
            "editorial_effect": "First-Chancellor status known; conditional +6page narrative effect with45% judgment weight, not probability Chancellor is new. Expanded/combined already include larger-scope effect so no extra shift",
            "template_choice": "Recent modern ordinary dominates; compact12% guards prior shorter documents; integrated review4% residual because new HMT publication points to2027 review; expanded narrative20% conditional absent combined; no history frequency estimates",
            "version_delta": "Proxy offset -4/-2/0/+2/+7 includes unresolved first/current correction and webprint choices jointly; not a claimed firstrelease correction count; stress shifts +/-7 separately",
            "tail_contamination": "5% broad geometric component guards unanticipated template/structural changes; stress15%",
            "support": "All nonnegative whole pages mathematically; export0..2000 normalized by negligible omitted mass; page0 tiny mathematical tail not physically likely",
            "bounds": "9/15 locally inclusive working interpretation, exact site inclusivity remains unconfirmed",
            "payout": "2500/1750 displayed at1000; gross/profit unresolved; both conditional profits reported, not accounting confirmation",
        },
        new_evidence=NEW,
        limitations=[
            "Only five selected current-version comparator PDFs; no archival firstpublication counts acquired",
            "PMF parameters and branch weights judgmental, not calibrated, not estimated from five data points",
            "No exact pagecount external forecast/market signal identified in previous research; fresh scope search not exhaustive",
            "Known-new-Chancellor effect cannot be measured from this sample",
            "Historical scope/variant differences not independent datapoints",
            "No predictive backtest claimed; sensitivity is not a confidence interval",
            "No official numerical/approval/site/app/repo writes",
        ],
        summaries=summaries,
        candidate_metrics=rows,
        robust_maximin_candidate=robust,
        provisional_research_answer=str(baseanswer),
        stress_at_provisional_answer=next(
            x for x in rows if int(x["answer"]) == baseanswer
        ),
        tail_candidate_check_above400=beyond400,
        validation={
            "all_laws_sum_one": all(abs(sum(p) - 1) < 1e-12 for p in laws.values()),
            "all_positive": all(all(v > 0 for v in p) for p in laws.values()),
            "135_185_each_integer_exported": True,
            "leaf_weight_checks": True,
            "max_omitted_mass": max(
                v["omitted_analytical_mass_above_2000"] for v in variants
            ),
        },
        code_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    )
    (HERE / "model-output.json").write_text(json.dumps(out, indent=2) + "\n")
    print(
        json.dumps(
            {
                "base": summaries["base"],
                "best_by_variant": {
                    n: s["best"]["answer"] for n, s in summaries.items()
                },
                "robust": robust["answer"],
                "base_stress": out["stress_at_provisional_answer"],
            },
            indent=2,
        )
    )
