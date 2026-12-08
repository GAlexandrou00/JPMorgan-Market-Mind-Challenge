"""Frozen, deterministic Round4 predictive law; reads research-data.json only.
Run from an independent directory containing this recipe and its frozen input.
No data acquisition, inference API, competition access, or official record writes.
"""

from pathlib import Path
from decimal import Decimal, localcontext
import json, math, copy, hashlib
from datetime import datetime, timezone
import numpy as np
from scipy.stats import t, lognorm

P = Path(__file__).resolve().parent
frozen = json.loads((P / "research-data.json").read_text())
qid = frozen["question_id"]


def grid(a, b):
    return np.arange(round(a * 10), round(b * 10) + 1, dtype=int) / 10


def student_interval(lo, hi, location, scale, df):
    l = (lo - location) / scale
    h = (hi - location) / scale
    return np.where(l > 0, t.sf(l, df) - t.sf(h, df), t.cdf(h, df) - t.cdf(l, df))


def compute(scenarios):
    g = frozen["grid"]
    support = grid(g["lower"], g["upper"])
    lo = support - 0.05
    hi = support + 0.05
    if qid == "Q01":
        lo[0] = 0
        hi[-1] = 100
    elif qid == "Q03":
        lo[0] = 0
    probs = np.zeros(len(support))
    tails = []
    for s in scenarios:
        if qid == "Q03":
            shape = s["log_scale"]
            sc = math.exp(s["log_location"])
            cdf = lambda x: lognorm.cdf(x, shape, scale=sc)
            sf = lambda x: lognorm.sf(x, shape, scale=sc)
            p = np.where(lo > sc, sf(lo) - sf(hi), cdf(hi) - cdf(lo))
            tail = float(sf(hi[-1]))
            tails.append((0, s["weight"] * tail))
            probs += s["weight"] * p
        else:
            p = student_interval(lo, hi, s["location"], s["scale"], s["df"])
            if qid == "Q01":
                normalizer = float(
                    student_interval(
                        np.array([0.0]),
                        np.array([100.0]),
                        s["location"],
                        s["scale"],
                        s["df"],
                    )[0]
                )
                probs += s["weight"] * p / normalizer
            else:
                probs += s["weight"] * p
                tails.append(
                    (
                        s["weight"]
                        * float(t.cdf((lo[0] - s["location"]) / s["scale"], s["df"])),
                        s["weight"]
                        * float(t.sf((hi[-1] - s["location"]) / s["scale"], s["df"])),
                    )
                )
    assert np.all(np.isfinite(probs)) and np.all(probs >= 0)
    nodes = [
        dict(value=f"{v:.1f}", probability=format(float(w), ".17g"))
        for v, w in zip(support, probs)
        if w > 0
    ]
    if qid == "Q02":
        nodes = (
            [
                dict(
                    value="-1000.0",
                    probability=format(sum(x[0] for x in tails), ".17g"),
                )
            ]
            + nodes
            + [
                dict(
                    value="1000.0", probability=format(sum(x[1] for x in tails), ".17g")
                )
            ]
        )
    if qid == "Q03":
        nodes.append(
            dict(value="1000.0", probability=format(sum(x[1] for x in tails), ".17g"))
        )
    with localcontext() as ctx:
        ctx.prec = 1000
        residual = Decimal(1) - sum(Decimal(n["probability"]) for n in nodes)
        assert abs(residual) < Decimal("1e-12"), residual
        k = max(range(len(nodes)), key=lambda i: Decimal(nodes[i]["probability"]))
        nodes[k]["probability"] = str(Decimal(nodes[k]["probability"]) + residual)
    return nodes


central = compute(frozen["scenarios"])
variants = []
for spec in frozen["stress_specs"]:
    ss = copy.deepcopy(frozen["scenarios"])
    if qid == "Q03":
        old = ss[-1]["weight"]
        new = spec["jump_weight"]
        for s in ss[:-1]:
            s["weight"] *= (1 - new) / (1 - old)
            s["log_location"] += math.log(spec["vol_multiplier"])
            s["log_scale"] *= spec["spread_multiplier"]
        ss[-1]["weight"] = new
        ss[-1]["log_location"] += math.log(spec["vol_multiplier"])
        ss[-1]["log_scale"] *= spec["spread_multiplier"]
    else:
        for s in ss:
            s["location"] += spec["shift"]
            s["scale"] *= spec["scale_multiplier"]
    variants.append(
        dict(
            name=spec["name"],
            method=json.dumps(spec, sort_keys=True),
            outcomes=compute(ss),
        )
    )
g = frozen["candidates"]
candidates = [f"{v:.1f}" for v in grid(g["lower"], g["upper"])]
result = dict(
    question_id=qid,
    data_cutoff=frozen["data_cutoff"],
    outcomes=central,
    variants=variants,
    candidate_answers=candidates,
    assumptions=frozen["assumptions"],
    limitations=frozen["limitations"],
    risk_warnings=frozen["risk_warnings"],
    model="Discrete rounded Student-t scenario mixture"
    if qid != "Q03"
    else "Rounded positive lognormal volatility-regime mixture",
    tail_bucket_answer_domain=frozen["grid"].get("exact_scoring_domain"),
    forecast_precision=1,
    unit=frozen["unit"],
    reproduction=dict(
        recipe_sha256=hashlib.sha256(
            (P / "research-calculate.py").read_bytes()
        ).hexdigest(),
        input_sha256=hashlib.sha256(
            (P / "research-data.json").read_bytes()
        ).hexdigest(),
        empirical_calibration=False,
    ),
)
if qid == "Q02":
    m = sum(s["weight"] * s["location"] for s in frozen["scenarios"])
    v = sum(
        s["weight"]
        * (s["scale"] ** 2 * s["df"] / (s["df"] - 2) + (s["location"] - m) ** 2)
        for s in frozen["scenarios"]
    )
    result["underlying_continuous_moments"] = dict(
        mean=m,
        sd=math.sqrt(v),
        note="Underlying continuous mixture; tail representative atom values must not be used as exact moment estimates.",
    )
if qid == "Q03":
    m = sum(
        s["weight"] * math.exp(s["log_location"] + 0.5 * s["log_scale"] ** 2)
        for s in frozen["scenarios"]
    )
    s2 = sum(
        s["weight"] * math.exp(2 * s["log_location"] + 2 * s["log_scale"] ** 2)
        for s in frozen["scenarios"]
    )
    result["underlying_continuous_moments"] = dict(
        mean=m,
        sd=math.sqrt(s2 - m * m),
        note="Underlying continuous mixture; far tail representative1000 does not identify exact moments.",
    )
(P / "model-output.json").write_text(json.dumps(result, indent=2) + "\n")
print(
    json.dumps(
        dict(
            question_id=qid,
            atoms=len(central),
            variants=len(variants),
            candidates=len(candidates),
            status="COMPLETED",
            official_records_changed=False,
        )
    )
)
