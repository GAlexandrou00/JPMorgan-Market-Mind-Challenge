import sys, json, collections, hashlib
from decimal import Decimal as D, ROUND_HALF_UP
from pathlib import Path
from fractions import Fraction as F

sys.dont_write_bytecode = True
p = Path(__file__).parent
# Parse archive race semantics:435 next-term races including Louisiana nonpartisan, excluding two special-term elections.
history = {}
lists = {}
for suffix in ["before", "after", "final"]:
    meta = json.loads((p / f"ap2024-metadata-{suffix}.json").read_text())
    prog = json.loads((p / f"ap2024-progress-{suffix}.json").read_text())
    hs = {
        k: v
        for k, v in meta.items()
        if v.get("officeID") == "H" and v.get("raceType") != "Special General"
    }
    assert len(hs) == 435
    calls = []
    for k, v in hs.items():
        for c in prog.get(k, {}).get("candidates", []):
            if c.get("winner") == "X":
                calls.append(
                    dict(
                        race_id=k,
                        state=v["statePostal"],
                        district=v.get("seatNum"),
                        party=v["candidates"][c["candidateID"]]["party"],
                        called_at=c.get("calledAt"),
                    )
                )
    lists[suffix] = calls
    history[suffix] = dict(
        races=435,
        called=collections.Counter(c["party"] for c in calls),
        raw_sha256={
            n: hashlib.sha256(
                (p / f"ap2024-{n}-{suffix}.json").read_bytes()
            ).hexdigest()
            for n in ["progress", "metadata"]
        },
    )
    (p / f"ap2024-house-calls-{suffix}.json").write_text(json.dumps(calls, indent=2))
late = [
    c
    for c in lists["final"]
    if c["party"] == "GOP" and c["called_at"] > "2024-11-06T14:00:00.000Z"
]
history["gop_final_uncalled_by_cutoff"] = len(late)
history["late_gop_states"] = collections.Counter(c["state"] for c in late)
history["status"] = (
    "Third-party captured AP-derived feed bracketing cutoff; not certified AP national Won value; contemporary198 differs from reconstructed197."
)
(p / "historical-calculation.json").write_text(json.dumps(history, indent=2))
centers = [
    (188, F(15, 100)),
    (200, F(30, 100)),
    (210, F(35, 100)),
    (222, F(15, 100)),
    (238, F(5, 100)),
]
timing = [(-10, F(1, 10)), (-5, F(2, 10)), (0, F(4, 10)), (5, F(2, 10)), (10, F(1, 10))]


def law(seat_shift=0, delay_shift=0, timing_scale=1):
    joint = []
    mass = collections.defaultdict(F)
    for center, cw in centers:
        for jitter in range(-6, 7):
            seats = center + jitter + seat_shift
            u0 = int(
                (D(23) + D("0.25") * D(seats - 220)).quantize(
                    D(1), rounding=ROUND_HALF_UP
                )
            )
            for e, ew in timing:
                uncalled = max(0, min(seats, u0 + int(e * timing_scale) + delay_shift))
                called = seats - uncalled
                w = cw * F(1, 13) * ew
                joint.append(
                    dict(
                        final_gop=seats,
                        uncalled_gop=uncalled,
                        ap_called_gop=called,
                        weight_numerator=w.numerator,
                        weight_denominator=w.denominator,
                    )
                )
                mass[called] += w
    assert sum(mass.values()) == 1
    return joint, mass


laws = {
    k: law(*v)
    for k, v in {
        "primary": (0, 0, 1),
        "faster_calls": (0, -5, 1),
        "slower_calls": (0, 5, 1),
        "lower_gop_outcome": (-5, 0, 1),
        "higher_gop_outcome": (5, 0, 1),
        "wider_timing": (0, 0, 1.5),
    }.items()
}


def score(a, mass):
    b = sum((w for y, w in mass.items() if abs(y - a) <= 1), F())
    po = sum((w for y, w in mass.items() if 1 < abs(y - a) <= 12), F())
    miss = 1 - b - po
    return dict(
        answer=a,
        bullseye=str(D(b.numerator) / D(b.denominator)),
        partial_only=str(D(po.numerator) / D(po.denominator)),
        miss=str(D(miss.numerator) / D(miss.denominator)),
        weighted_displayed_payout=str(
            D((3500 * b + 2250 * po).numerator) / D((3500 * b + 2250 * po).denominator)
        ),
    )


def objective(a, m):
    return sum(
        (
            w * (3500 if abs(y - a) <= 1 else 2250 if abs(y - a) <= 12 else 0)
            for y, w in m.items()
        ),
        F(),
    )


joint, mass = laws["primary"]
mean = sum(y * w for y, w in mass.items())
point = int(round(float(mean)))
best = max(range(0, 436), key=lambda a: (objective(a, mass), -abs(a - point)))
robust = max(
    range(0, 436),
    key=lambda a: (min(objective(a, m) for _, m in laws.values()), -abs(a - point)),
)
# Primary literal objective selection uses declared subjective physical law; no monetary/stake assertion.
primary = best

from marketmind.forecasting.distributions import DiscreteDistribution
from marketmind.models import PayoutDefinition
from marketmind.scoring import distribution_band_probabilities

values = sorted(mass)
weights = [D(mass[y].numerator) / D(mass[y].denominator) for y in values[:-1]]
weights.append(D(1) - sum(weights, D(0)))
dist = DiscreteDistribution.from_weights([D(y) for y in values], weights)
pay = PayoutDefinition(D(1000), D(1), D(12), D(3500), D(2250), D(0))
bands = distribution_band_probabilities(dist, D(primary), pay)
proposal = dict(
    question_id="Q09",
    status="READY_WITH_JUDGMENT_LIMITS_FOR_HUMAN_REVIEW",
    target=dict(
        authority="AP national GOP Won",
        cutoff="2026-11-04T09:00:00-05:00",
        cutoff_utc="2026-11-04T14:00:00Z",
        uncalled_excluded=True,
        later_calls_ignored=True,
    ),
    primary_admissible_answer=primary,
    physical_mean=float(mean),
    physical_rounded_mean=point,
    physical_method="Subjective joint final-GOP-seat and uncalled-GOP scenario law anchored to current primary ratings/poll and archived AP timing evidence; no calibration claim",
    primary_probabilities=score(primary, mass),
    decimal_band_check=[str(x) for x in bands],
    distribution=dict(
        type="discrete",
        nodes=[
            dict(
                outcome=y,
                weight=str(w),
                weight_numerator=mass[y].numerator,
                weight_denominator=mass[y].denominator,
            )
            for y, w in zip(values, weights)
        ],
    ),
    joint_law=joint,
    assumptions=dict(
        final_seat_centers=[dict(center=c, weight=str(float(w))) for c, w in centers],
        within_center="uniform integer jitter-6 through+6",
        uncalled_mean_rule="round_half_up(23+0.25*(final_gop-220))",
        timing_shocks=[dict(uncalled_shift=e, weight=str(float(w))) for e, w in timing],
        dependence="Shared scenario affects all final seats; uncalled GOP rises with final seats. No435 independent Bernoulli assumption",
    ),
    sensitivity={
        k: dict(
            at_primary=score(primary, m),
            optimal_answer=max(
                range(436), key=lambda a: (objective(a, m), -abs(a - primary))
            ),
        )
        for k, (_, m) in laws.items()
    },
    robust_candidate=robust,
    candidate_comparison=[score(a, mass) for a in range(160, 226)],
    historical=history,
    confidence="low; timing mapping and law weights judgmental, not fitted or calibrated",
    payout_scope="Displayed3500/2250/0 at reference1000 only; scaling and semantics unknown",
    human_approval="not obtained; proposal only; no official record changed",
)
(p / "proposal.json").write_text(json.dumps(proposal, indent=2))
(p / "joint-sensitivity-laws.json").write_text(
    json.dumps({k: v[0] for k, v in laws.items()}, indent=2)
)
print(
    "answer",
    primary,
    "mean",
    float(mean),
    "robust",
    robust,
    proposal["primary_probabilities"],
)
print("sensitivity", proposal["sensitivity"])
print(
    "Rmajority",
    float(
        sum(
            F(n["weight_numerator"], n["weight_denominator"])
            for n in joint
            if n["final_gop"] >= 218
        )
    ),
)
