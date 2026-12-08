"""Question-specific frozen-input research recipe. Writes analytical evidence only.

Empirical kernels smooth observed histories; scenario weights are openly judgmental.
No calibration claim, competition calls, numerical decision writer or approval.
"""

from pathlib import Path
from datetime import date, timedelta
from decimal import Decimal as D, localcontext
from collections import defaultdict
import json, math, statistics, random, hashlib
import numpy as np
from scipy.special import ndtr
from marketmind.forecasting.distributions import DiscreteDistribution, normalize_weights
from marketmind.forecasting.candidate_analysis import (
    compare_candidates,
    distribution_moments,
)

P = Path(__file__).resolve().parent
read = lambda n: json.loads((P / n).read_text())


def rounded(x, step):
    return float(D(str(x)).quantize(D(str(step))))


def bandwidth(xs, floor):
    a = np.asarray(xs, float)
    s = float(np.std(a, ddof=1))
    iq = float(np.quantile(a, 0.75) - np.quantile(a, 0.25)) / 1.349
    return max(floor, 0.9 * min(s, iq if iq > 0 else s) * len(a) ** (-0.2))


def law_from_samples(samples, step, bw, weights=None, nonnegative=False):
    """Normal-kernel empirical mixture, not a fitted Gaussian outcome law.

    Grid tails extend >=10 kernel SD beyond every empirical sample. Residual mass
    is explicitly accumulated in edge atoms (tail approximation below 2e-23);
    moments from bucketed edges are approximate. Physical nonnegative targets reflect
    negative kernel mass at zero. Empirical support/tails remain present in every law.
    """
    a = np.asarray(samples, float)
    w = (
        np.ones(len(a)) / len(a)
        if weights is None
        else np.asarray(weights, float) / sum(weights)
    )
    lo = math.floor((float(min(a)) - 10 * bw) / step) * step
    hi = math.ceil((float(max(a)) + 10 * bw) / step) * step
    if nonnegative:
        lo = 0
    grid = np.arange(round(lo / step), round(hi / step) + 1, dtype=int) * step
    edges = np.r_[grid - step / 2, grid[-1] + step / 2]
    cdf = np.zeros(len(edges))
    survival = np.zeros(len(edges))
    # SF differences retain upper-tail mass rather than canceling 1-CDF.
    for x, p in zip(a, w):
        z = (edges - x) / bw
        cdf += p * ndtr(z)
        survival += p * ndtr(-z)
        if nonnegative:
            z2 = (edges + x) / bw
            cdf -= p * ndtr(-z2)
            survival += p * ndtr(-z2)
    if nonnegative:
        cdf = np.where(edges <= 0, 0, cdf)
        survival = np.where(edges <= 0, 1, survival)
    probabilities = np.where(
        edges[:-1] >= float(np.dot(a, w)),
        survival[:-1] - survival[1:],
        cdf[1:] - cdf[:-1],
    )
    probabilities = np.maximum(probabilities, 0)
    if nonnegative:
        probabilities[0] += max(0, cdf[0])
    else:
        probabilities[0] += float(cdf[0])
    probabilities[-1] += float(survival[-1])
    probabilities /= sum(probabilities)
    with localcontext() as ctx:
        ctx.prec = 80
        ww = list(normalize_weights([str(float(p)) for p in probabilities]))
        values = [format(D(str(float(x))).quantize(D(str(step))), "f") for x in grid]
        return [
            {"value": v, "probability": str(p)} for v, p in zip(values, ww) if p > 0
        ]


def mix(laws, weights):
    with localcontext() as ctx:
        ctx.prec = 80
        out = defaultdict(lambda: D(0))
        for law, w in zip(laws, weights):
            for v in law:
                out[D(v["value"])] += D(str(w)) * D(v["probability"])
        vals = sorted(out)
        ww = normalize_weights([out[v] for v in vals])
        return [dict(value=str(v), probability=str(w)) for v, w in zip(vals, ww) if w]


def empirical(xs, step, bw, nonnegative=False):
    return law_from_samples(xs, step, bw, nonnegative=nonnegative)


def metrics(errors):
    a = np.asarray(errors, float)
    return dict(
        n=len(a),
        MAE=float(np.mean(abs(a))),
        RMSE=float(np.sqrt(np.mean(a * a))),
        bias_prediction_minus_actual=float(np.mean(a)),
    )


def dated_weekly(data):
    by = {date.fromisoformat(x["date"]): x["value"] for x in data["sp"]}
    vix = {date.fromisoformat(x["date"]): x["value"] for x in data["vix"]}
    rows = []
    for mon in sorted(k for k in by if k.weekday() == 0):
        days = [mon + timedelta(days=i) for i in range(5)]
        fri = mon - timedelta(days=3)
        origin = mon - timedelta(days=6)
        if (
            mon < date(2017, 1, 1)
            or days[-1] > date(2026, 10, 16)
            or fri not in by
            or not all(d in by for d in days)
        ):
            continue
        # Tuesday close in previous week, matching latest complete current information.
        if origin not in vix:
            continue
        prev = by[fri]
        moves = []
        for d in days:
            moves.append(abs(100 * (by[d] / prev - 1)))
            prev = by[d]
        value = max(moves)
        rows.append(
            dict(
                date=mon.isoformat(),
                value=value,
                origin_vix=vix[origin],
                normalized=value / (vix[origin] / math.sqrt(252)),
                earnings_proxy=mon.month in [1, 4, 7, 10] and mon.day >= 22,
            )
        )
    return rows


def build(d):
    q = d["question_id"]
    o = d["observations"]
    s = d["step"]
    variants = []
    diagnostics = {}
    tree = []

    def variant(name, law, why):
        variants.append(dict(name=name, outcomes=law, interpretation=why))

    if q == "Q01":
        # Exact first-release calendar surprises, not revised previous values.
        err = [x["actual"] - x["forecast"] for x in o["forecast_history"]]
        b = bandwidth(err, 0.35)
        anchors = [-0.2, 2.0]
        weights = [0.7, 0.3]

        def at(aa, ww, scale=1):
            return mix([empirical([z + a for z in err], s, b * scale) for a in aa], ww)

        central = at(anchors, weights)
        tree = [
            dict(
                path="Current vendor point anchor; survey cutoff unknown",
                weight=0.7,
                anchor=-0.2,
            ),
            dict(
                path="Aircraft recognition upside not reliably mapped from jet counts",
                weight=0.3,
                anchor=2.0,
            ),
        ]
        variant(
            "aircraft_dominant",
            at(anchors, [0.4, 0.6], 1.3),
            "Aircraft mapping/news may matter more; not an independent signal on top of an assumed fresh consensus.",
        )
        variant(
            "vendor_only",
            at([-0.2], [1]),
            "No material aircraft translation beyond the vendor information set.",
        )
        variant(
            "broader_errors",
            at(anchors, weights, 2),
            "Small sample and uncertain forecast vintages demand greater dispersion.",
        )
        alternate = [x["actual"] - x["forecast"] for x in o["alternate_history"]]
        variant(
            "alternate_vendor_errors",
            mix(
                [
                    empirical(
                        [e + a for e in alternate],
                        s,
                        max(0.4, bandwidth(alternate, 0.4)),
                    )
                    for a in anchors
                ],
                weights,
            ),
            "Different calendar forecast snapshots disagree; not independent replicate evidence.",
        )
        diagnostics = dict(
            forecast_error_sample=len(err),
            kernel_bandwidth=b,
            error_baseline=metrics([-e for e in err]),
            validation="Descriptive actual-minus-vendor forecast errors. Historical snapshot publication times not recovered; no validated current-horizon calibration.",
        )
    elif q == "Q02":
        qo = o["qoq"]
        by = {x["quarter"]: x["value"] for x in qo}
        errs = []
        for a, b in zip(qo, qo[1:]):
            if (
                a["value"] is not None
                and b["value"] is not None
                and not a["quarter"].startswith(("2020", "2021"))
                and not b["quarter"].startswith(("2020", "2021"))
            ):
                errs.append(b["value"] - a["value"])
        med = float(np.median(errs))
        errs = [e - med for e in errs]
        bw = bandwidth(errs, 0.08)
        anchor = o["yoy_latest"]
        prior = o["prior_year_qoq"]

        def transform(qa, scale=1, revision=0.05):
            samples = []
            for e in errs:
                for r in [-revision, 0, revision]:
                    samples.append(
                        100
                        * (
                            (1 + anchor / 100)
                            * (1 + (qa + scale * e) / 100)
                            / (1 + prior / 100)
                            - 1
                        )
                        + r
                    )
            return empirical(samples, s, bw)

        central = transform(0.3)
        tree = [
            dict(
                path="ECB headline Q3 q/q0.3; current Q2 YoY and prior-year Q3 denominator",
                weight=1,
            )
        ]
        variant(
            "underlying_ex_ireland_0p2",
            transform(0.2),
            "ECB adjusted growth is0.2, not headline0.3; alternate Irish contribution.",
        )
        variant(
            "flat_qoq",
            transform(0, 1.2, 0.1),
            "Heat/energy/Irish GDP reversal; broader first-release mapping.",
        )
        variant("strong_qoq", transform(0.5), "Upside demand/export contribution.")
        variant(
            "greater_forecast_error",
            transform(0.3, 1.7, 0.15),
            "Persistence forecast errors transported to ECB anchor are not matched professional forecast errors.",
        )
        # A genuine chronological persistence benchmark, current revised history only.
        diagnostics = dict(
            error_sample=len(errs),
            kernel_bandwidth=bw,
            quarterly_persistence_errors=metrics(errs),
            validation="Observation-dated baseline only; current revised history and transported persistence errors do not establish first-flash forecast skill.",
        )
        if "market_snapshot" in o:
            prior_law = central
            markets = o["market_snapshot"]["event"]["markets"]
            quotes = [float(json.loads(m["outcomePrices"])[0]) for m in markets]
            total = sum(quotes)
            masses = [x / total for x in quotes]

            def bin_index(v):
                if v < 0:
                    return 0
                if v < 0.35:
                    return 1
                if v < 0.75:
                    return 2
                if v < 1.15:
                    return 3
                if v < 1.55:
                    return 4
                if v < 1.95:
                    return 5
                return 6

            def market_law(uniform=False):
                groups = [
                    [x for x in prior_law if bin_index(float(x["value"])) == j]
                    for j in range(7)
                ]
                out = []
                for j, g in enumerate(groups):
                    den = sum(float(x["probability"]) for x in g)
                    for x in g:
                        conditional = (
                            1 / len(g)
                            if uniform and j not in [0, 6]
                            else float(x["probability"]) / den
                        )
                        out.append(
                            dict(
                                value=x["value"],
                                probability=str(masses[j] * conditional),
                            )
                        )
                return mix([out], [1])

            ml = market_law()
            central = mix([prior_law, ml], [0.7, 0.3])
            variant(
                "no_market_information",
                prior_law,
                "Prior macro model unchanged; reject uncalibrated and overlapping prediction-market information.",
            )
            variant(
                "market_weight_60_percent",
                mix([prior_law, ml], [0.4, 0.6]),
                "Greater weight on directly matched market; judgmental blend, not calibrated Bayesian likelihood.",
            )
            variant(
                "uniform_within_market_bins",
                mix([prior_law, market_law(True)], [0.7, 0.3]),
                "Market only identifies bins, not within-bin values; uniform bounded-bin shape alternative.",
            )
            tree = [
                dict(path="Macro prior", weight=0.7),
                dict(
                    path="Normalized matching prediction-market bin midquotes with prior conditional within-bin shape",
                    weight=0.3,
                ),
            ]
            diagnostics.update(
                market_midquote_sum=total,
                market_normalized_bins=masses,
                market_snapshot_updated=o["market_snapshot"]["event"]["updatedAt"],
                market_weight_basis="Judgment30%; no historical calibration or independence claim; raw bin prices sum to"
                + str(total),
            )
    elif q == "Q03":
        rows = dated_weekly(o)
        latest = o["vix"][-1]["value"]
        daily = latest / math.sqrt(252)
        allv = [r["normalized"] * daily for r in rows]
        event = [r["normalized"] * daily for r in rows if r["earnings_proxy"]]
        b = bandwidth(allv, 0.08)

        def at(scale=1, eventweight=0.4):
            return mix(
                [
                    empirical([v * scale for v in allv], s, b, True),
                    empirical([v * scale for v in event], s, b, True),
                ],
                [1 - eventweight, eventweight],
            )

        central = at()
        tree = [
            dict(
                path="All complete five-session weeks, normalized by pre-origin VIX",
                weight=0.6,
            ),
            dict(
                path="Late January/April/July/October earnings calendar proxy",
                weight=0.4,
            ),
        ]
        variant(
            "quiet_week",
            at(0.8, 0.2),
            "Lower physical volatility/risk premium; ordinary-event outcomes.",
        )
        variant(
            "shock_week",
            at(1.4, 0.7),
            "Fed/earnings/GDP surprise and common volatility regime.",
        )
        variant(
            "earnings_proxy_only",
            at(1, 1),
            "Proxy event subset is imperfect and small; no exact FOMC match claimed.",
        )
        # Walk-forward median forecasts use only earlier normalized maxima.
        er = []
        raw = []
        for i in range(104, len(rows)):
            past = rows[max(0, i - 208) : i]
            er.append(
                float(np.median([r["normalized"] for r in past]))
                * rows[i]["origin_vix"]
                / math.sqrt(252)
                - rows[i]["value"]
            )
            raw.append(float(np.median([r["value"] for r in past])) - rows[i]["value"])
        diagnostics = dict(
            complete_weeks=len(rows),
            earnings_proxy_weeks=len(event),
            latest_closed_vix=latest,
            kernel_bandwidth=b,
            VIX_scaled_walk_forward=metrics(er),
            unscaled_median_walk_forward=metrics(raw),
            validation="Chronological price history, no dividend-adjusted close. VIX-to-physical scaling and future event mixture remain assumptions.",
        )
    elif q == "Q04":
        # Uniform branch ranges are transparent judgments about a published forecast,
        # not a Gaussian fallback or a distribution of realized 2027 inflation.
        branches = [(1.8, 2.2, 0.25), (2.1, 2.6, 0.5), (2.5, 3.3, 0.25)]

        def branchlaw(bs):
            laws = []
            ww = []
            for lo, hi, w in bs:
                xx = [
                    round(z / 10, 1) for z in range(round(lo * 10), round(hi * 10) + 1)
                ]
                laws.append(empirical(xx, s, 0.035))
                ww.append(w)
            return mix(laws, ww)

        central = branchlaw(branches)
        tree = [
            dict(path=p, lower=a, upper=b, weight=w)
            for p, (a, b, w) in zip(
                [
                    "Faster disinflation/tighter conditioning",
                    "Moderate persistence",
                    "Persistent energy/second-round risks",
                ],
                branches,
            )
        ]
        variant(
            "disinflation",
            branchlaw([(1.6, 2.1, 0.5), (2.0, 2.5, 0.4), (2.5, 3.0, 0.1)]),
            "Weaker employment, high conditioning rates, indirect effects fail to emerge.",
        )
        variant(
            "persistence",
            branchlaw([(2.0, 2.4, 0.15), (2.4, 2.9, 0.55), (2.9, 3.6, 0.3)]),
            "Energy and food persistence, fiscal/VAT surprises before publication.",
        )
        variant(
            "broad_forecast_change",
            branchlaw([(1.5, 3.8, 1)]),
            "Published point projection changes are unidentified; no calibrated monthly transition law.",
        )
        diagnostics = dict(
            july_2027Q4_modal=2.1,
            september_near_term_forecast_Q12027=4.2,
            validation="Judgmental forecast-of-forecast law; historical revisions insufficient for calibration. Range weights are not sourced probabilities.",
        )
    elif q == "Q05":
        rr = o["pairs"]
        recent = [r["value"] for r in rr if r["release_month"] >= "2024-01"]
        allv = [r["value"] for r in rr]
        new = [r["value"] for r in rr if r["release_month"] >= "2026-03"]
        b = bandwidth(recent, 8)
        central = empirical(recent, s, b)
        tree = [
            dict(
                path="Joint same-release old-month second revision plus new-month first revision",
                weight=1,
                sample=len(recent),
            )
        ]
        variant(
            "all_2022_onward",
            empirical(allv, s, bandwidth(allv, 8)),
            "Longer sample, different recent downward-revision regime.",
        )
        variant(
            "new_2026_method",
            empirical(new, s, max(b, 12)),
            "Birth/death methodology changed in2026; sample remains very small.",
        )
        variant(
            "wider_tail_regime",
            empirical([1.5 * z for z in recent], s, b * 1.5),
            "Late response/seasonal adjustment errors materially larger.",
        )
        er0 = []
        erm = []
        for i in range(18, len(rr)):
            history = [r["value"] for r in rr[max(0, i - 24) : i]]
            actual = rr[i]["value"]
            er0.append(-actual)
            erm.append(float(np.median(history)) - actual)
        diagnostics = dict(
            pair_sample=len(rr),
            recent_sample=len(recent),
            kernel_bandwidth=b,
            zero_revision_walk_forward=metrics(er0),
            rolling_median_walk_forward=metrics(erm),
            validation="Paired revision columns retain within-release dependence. Excludes February benchmark pairs and shutdown missing values. No annual benchmark error used as ordinary monthly revision.",
        )
    elif q == "Q06":
        rr = o["rates"]
        names = [n for n in rr if n != "Bulgaria"]
        current = np.array([rr[n][-1] for n in names])
        arr = np.array([rr[n] for n in names])
        dd = np.diff(arr, axis=1)
        projected = [float(np.ptp(current + dd[:, i])) for i in range(dd.shape[1])]
        center = float(np.ptp(current))
        b = max(0.15, bandwidth(projected, 0.15))

        def at(bw=b, extra=0.15, pop="legacy"):
            ss = projected
            if pop == "current":
                aa = np.array(list(rr.values()))
                ss = [
                    float(np.ptp(aa[:, -1] + np.diff(aa, axis=1)[:, i]))
                    for i in range(5)
                ]
            return mix(
                [
                    empirical(ss, s, bw, True),
                    empirical([center - 1, center + 1.5], s, 0.4, True),
                ],
                [1 - extra, extra],
            )

        central = at()
        tree = [
            dict(
                path="Historical joint country-vector monthly change",
                weight=0.85,
                projected_ranges=projected,
            ),
            dict(
                path="Greater convergence or divergence",
                weight=0.15,
                outcomes=[center - 1, center + 1.5],
            ),
        ]
        variant(
            "current_21_members",
            at(pop="current"),
            "Bulgaria included; preserve official site20-member wording separately.",
        )
        variant(
            "flash_vintage_noise",
            at(bw=0.5, extra=0.3),
            "Final-to-flash proxy error and extreme-country switches.",
        )
        variant(
            "energy_divergence",
            mix([at(), empirical([4.5, 5, 5.5], s, 0.35, True)], [0.5, 0.5]),
            "Heterogeneous energy pass-through widens the national range.",
        )
        diagnostics = dict(
            current_legacy20_range=center,
            current_21_range=float(np.ptp(np.array(list(rr.values()))[:, -1])),
            joint_transition_sample=5,
            validation="Five current-vintage monthly transitions are not independent national observations. No measured flash prediction-error distribution; membership/date discrepancy disclosed.",
        )
    elif q == "Q07":
        obs = o["weekly"]
        vv = [r["value"] for r in obs]
        changes = np.diff(vv)
        last = vv[-1]
        allv = list(changes[-208:])
        conditional = [
            float(changes[i])
            for i in range(max(1, len(changes) - 208), len(changes))
            if changes[i - 1] > 0
        ]
        b = bandwidth(allv, 0.10)

        def at(window=208, momentum=0.5, scale=1, shift=0):
            a = list(changes[-window:])
            cc = [
                float(changes[i])
                for i in range(max(1, len(changes) - window), len(changes))
                if changes[i - 1] > 0
            ]
            return mix(
                [
                    empirical([last + shift + scale * z for z in a], s, b, True),
                    empirical([last + shift + scale * z for z in cc], s, b, True),
                ],
                [1 - momentum, momentum],
            )

        central = at()
        tree = [
            dict(path="All recent weekly changes", weight=0.5),
            dict(path="Changes following a prior weekly build", weight=0.5),
        ]
        variant("one_year", at(window=52), "Recent oil-flow regime only; small sample.")
        variant(
            "persistence",
            at(momentum=0),
            "Recent builds need not continue; no deterministic drift.",
        )
        variant(
            "reversal",
            at(scale=1.25, shift=-0.7),
            "Pipeline/refinery/reversal shock; downside shift0.7m and wider changes.",
        )
        variant(
            "continuing_builds",
            at(scale=1.15, shift=0.8),
            "Current two large builds persist beyond the historical conditional mean.",
        )
        er0 = []
        erm = []
        erc = []
        for i in range(209, len(changes)):
            hist = changes[i - 208 : i]
            cond = [
                float(changes[j]) for j in range(i - 208 + 1, i) if changes[j - 1] > 0
            ]
            actual = changes[i]
            er0.append(-actual)
            erm.append(float(np.median(hist)) - actual)
            erc.append(
                (
                    float(np.median(cond))
                    if changes[i - 1] > 0
                    else float(np.median(hist))
                )
                - actual
            )
        diagnostics = dict(
            latest_stock=last,
            last_weekly_change=float(changes[-1]),
            change_sample=208,
            conditional_build_sample=len(conditional),
            kernel_bandwidth=b,
            persistence_walk_forward=metrics(er0),
            median_change_walk_forward=metrics(erm),
            conditional_walk_forward=metrics(erc),
            validation="Current EIA history; weekly publication lag respected by one-step target construction, but historical release vintages not recovered. Momentum mixture equal-weight judgment, not fitted calibration.",
        )
    elif q == "Q08":
        rng = random.Random(310821)
        base = o["baseline_all_segments"]
        samples = []
        component_samples = [[], [], []]
        # Uniform ranges express undisclosed transactions, not measured frequencies.
        for k, (plo, phi, w) in enumerate(
            [(-5, 5, 0.25), (5, 20, 0.55), (20, 35, 0.20)]
        ):
            for j in range(15000):
                ocf = rng.uniform(8, 14)
                capex = rng.uniform(4, 7)
                buybacks = rng.uniform(3.3, 9)
                financing = rng.uniform(-3, 2)
                net_equity_buys = rng.uniform(plo, phi)
                component_samples[k].append(
                    base + ocf - capex - 6.8 - buybacks + financing - net_equity_buys
                )

        def at(ww, shift=0, scale=1):
            return mix(
                [
                    empirical(
                        [base + (x - base) * scale + shift for x in aa], s, 0.5, True
                    )
                    for aa in component_samples
                ],
                ww,
            )

        central = at([0.25, 0.55, 0.2])
        tree = [
            dict(path=p, weight=w, net_equity_purchase_range=[lo, hi])
            for p, (lo, hi, w) in zip(
                ["Pause/net sales", "Continued deployment", "Accelerated deployment"],
                [(-5, 5, 0.25), (5, 20, 0.55), (20, 35, 0.2)],
            )
        ]
        variant(
            "cash_accumulation",
            at([0.65, 0.3, 0.05], shift=3.3),
            "Equity deployment pauses; July buyback report uncertain, so add it back.",
        )
        variant(
            "heavy_deployment",
            at([0.05, 0.35, 0.6], shift=-3),
            "More equity buys, buybacks or less operating cash.",
        )
        variant(
            "wider_cashflows",
            at([0.25, 0.55, 0.2], scale=1.5),
            "Unreported transactions and financing are not identifiable from public equity marks.",
        )
        diagnostics = dict(
            baseline_all_segments=base,
            insurance_other_cash=35.096,
            treasury_bills=324.905,
            rail_utilities_cash=5.513,
            known_July_acquisition=6.8,
            seed=310821,
            draws=45000,
            validation="Judgmental cash-flow scenarios; no calibration or complete current holdings roll-forward. July buyback3.3 is secondary reporting, explicitly reversed in stress. No stock-market gains treated as cash inflow.",
        )
    elif q == "Q09":

        def at(ww):
            values = [2.2, 2.3, 2.4, 2.5, 2.6, 2.7, 2.8]
            core = [
                dict(value=str(v), probability=str(D(str(w))))
                for v, w in zip(values, ww)
            ]
            tails = [
                dict(value=str(v), probability=".25") for v in [1.5, 2.0, 3.0, 3.5]
            ]
            return mix([core, tails], [0.98, 0.02])

        central = at([0.01, 0.02, 0.28, 0.44, 0.18, 0.05, 0.02])
        tree = [
            dict(
                path="Core source-guided law",
                weight=0.98,
                conditional_support=[2.2, 2.3, 2.4, 2.5, 2.6, 2.7, 2.8],
                conditional_weights=[0.01, 0.02, 0.28, 0.44, 0.18, 0.05, 0.02],
            ),
            dict(
                path="Unanticipated forecast change",
                weight=0.02,
                conditional_support=[1.5, 2.0, 3.0, 3.5],
                conditional_weights=[0.25, 0.25, 0.25, 0.25],
            ),
        ]
        variant(
            "unchanged_despite_sources",
            at([0.01, 0.04, 0.50, 0.30, 0.10, 0.04, 0.01]),
            "Anonymous source guidance may not result in a changed median.",
        )
        variant(
            "greater_upward_revision",
            at([0.01, 0.01, 0.10, 0.30, 0.38, 0.15, 0.05]),
            "Longer energy pass-through or weaker yen raises the projection further.",
        )
        variant(
            "source_guidance_unreliable",
            at([0.08, 0.12, 0.25, 0.25, 0.15, 0.10, 0.05]),
            "Broader uncertainty in board aggregation and unlegislated fiscal measures.",
        )
        diagnostics = dict(
            july_FY2027_median=2.4,
            validation="Explicit judgmental discrete forecast-of-forecast law, anchored in July table and Oct20Reuters sources. Not a surveyed numeric consensus or calibrated transition probability.",
        )
    elif q == "Q10":
        counts = o["counts"]
        recent = [x["AI"] for x in counts[-3:]]
        allv = [x["AI"] for x in counts]
        b = max(5, bandwidth(recent, 5))

        def at(shift=0, bwmult=1):
            return mix(
                [
                    empirical([x + shift for x in recent], s, b * bwmult, True),
                    empirical([x + shift + 10 for x in recent], s, b * bwmult, True),
                    empirical([x + shift - 10 for x in recent], s, b * bwmult, True),
                ],
                [0.6, 0.25, 0.15],
            )

        central = at()
        tree = [
            dict(path="Recent full-call level", weight=0.6, counts=recent),
            dict(path="Greater AI emphasis", weight=0.25, shift=10),
            dict(path="Less AI emphasis", weight=0.15, shift=-10),
        ]
        variant(
            "all_official_calls",
            empirical(allv, s, max(6, bandwidth(allv, 6)), True),
            "Older nonconsecutive calls used for level dispersion only.",
        )
        variant(
            "large_q_and_a_change",
            at(0, 2),
            "Analyst questions and management word choice vary materially.",
        )
        variant(
            "AI_intensive_call",
            at(12, 1.3),
            "Product/capex news increases repeated AI terminology.",
        )
        variant(
            "less_AI_repetition",
            at(-12, 1.3),
            "More finance/antitrust discussion; language shifts toward product names.",
        )
        diagnostics = dict(
            full_transcript_counts=counts,
            kernel_bandwidth=b,
            validation="Five actual whole-transcript counts; only three consecutive recent calls. No credible historical out-of-sample count calibration; full call differs from CEO blog excerpt.",
        )
    else:
        raise ValueError(q)
    return central, variants, diagnostics, tree


if __name__ == "__main__":
    d = read("research-data.json")
    central, variants, diagnostics, tree = build(d)
    output = dict(
        question_id=d["question_id"],
        candidate_answers=d["candidate_answers"],
        assumptions=d["assumptions"],
        outcomes=central,
        variants=variants,
        diagnostics=diagnostics,
        scenario_tree=tree,
    )
    (P / "model-output.json").write_text(
        json.dumps(output, separators=(",", ":")) + "\n"
    )
    print(
        json.dumps(
            dict(
                question=d["question_id"],
                atoms=len(central),
                stress_laws=len(variants),
                diagnostics=diagnostics,
            ),
            default=str,
        )
    )
