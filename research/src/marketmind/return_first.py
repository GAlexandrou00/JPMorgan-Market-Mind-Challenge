"""Deterministic expected-profit-first allocation proposals; no decision writes.

CVaR uses the full finite joint law, including a fractional quantile atom. A
dependence assumption must be named explicitly; marginals cannot identify it.
SciPy is loaded only when optimization is requested (analysis extra).
"""

from dataclasses import dataclass, field, replace
from decimal import Decimal, localcontext
from itertools import product, combinations
from math import prod, isfinite, ceil
from typing import Mapping

from .models import decimal

D = Decimal
EVENTS = ("bullseye", "partial_only", "miss")


@dataclass(frozen=True)
class Opportunity:
    question_id: str
    probabilities: tuple[Decimal, Decimal, Decimal]
    gross_per_coin: tuple[Decimal, Decimal, Decimal]
    minimum: Decimal
    maximum: Decimal
    optional: bool = True
    fixed_stake: Decimal | None = None
    current_stake: Decimal = D(0)
    event_names: tuple[str, ...] = EVENTS

    def __post_init__(self):
        probabilities = tuple(decimal(v) for v in self.probabilities)
        if probabilities and all(D(0) <= p <= 1 for p in probabilities):
            with localcontext() as ctx:
                ctx.prec = max(
                    80,
                    max(
                        min(10000, len(p.as_tuple().digits) - p.as_tuple().exponent)
                        for p in probabilities
                    )
                    + 10,
                )
                if abs(sum(probabilities, D(0)) - 1) <= D("1e-12"):
                    repaired = list(probabilities)
                    largest = max(range(len(repaired)), key=repaired.__getitem__)
                    repaired[largest] = 1 - sum(
                        repaired[:largest] + repaired[largest + 1 :], D(0)
                    )
                    probabilities = tuple(repaired)
        object.__setattr__(self, "probabilities", probabilities)
        object.__setattr__(
            self, "gross_per_coin", tuple(decimal(v) for v in self.gross_per_coin)
        )
        for name in ("minimum", "maximum", "current_stake"):
            object.__setattr__(self, name, decimal(getattr(self, name)))
        if self.fixed_stake is not None:
            object.__setattr__(self, "fixed_stake", decimal(self.fixed_stake))

    @property
    def expected_gross_per_coin(self):
        with localcontext() as ctx:
            ctx.prec = 80
            return sum(
                (p * r for p, r in zip(self.probabilities, self.gross_per_coin)), D(0)
            )


def parse_opportunities(data):
    """Require explicit supported/conditional accounting; do not alter YAML gates."""
    if data.get("schema_version") != 1:
        raise ValueError("Unsupported allocation input schema")
    mechanics = data.get("mechanics", {})
    conditional = mechanics.get("status") == "conditional"
    if mechanics.get("status") not in {"verified", "conditional"} or not mechanics.get(
        "evidence"
    ):
        raise ValueError("Accounting/scaling evidence and status required")
    if conditional and data.get("allow_conditional_planning") is not True:
        raise ValueError("Conditional planning must be explicitly enabled")
    if mechanics.get("scaling") != "proportional" or mechanics.get(
        "payout_semantics"
    ) not in {"gross", "profit"}:
        raise ValueError("Supported proportional scaling and payout semantics required")
    raw = data.get("questions")
    if not isinstance(raw, list) or not raw:
        raise ValueError("Nonempty question set required")
    result = []
    for r in raw:
        qid = r["question_id"]
        if not isinstance(qid, str) or not qid.strip():
            raise ValueError("Question ID required")
        p = tuple(decimal(r["probabilities"][e]) for e in EVENTS)
        if any(x < 0 or x > 1 for x in p) or abs(sum(p) - 1) > D("1e-9"):
            raise ValueError("Exclusive event probabilities must sum to one")
        # Only a bounded serialization residual is repaired at the largest atom.
        with localcontext() as ctx:
            ctx.prec = 80
            p = list(p)
            j = max(range(3), key=p.__getitem__)
            p[j] = D(1) - sum(p[:j] + p[j + 1 :], D(0))
        ref = decimal(r.get("reference_stake", 1000))
        rewards = tuple(decimal(r["displayed_payouts"][e]) for e in EVENTS)
        if ref <= 0 or any(x < 0 for x in rewards) or rewards[2] != 0:
            raise ValueError(
                "Nonnegative payouts, positive reference and zero miss payout required"
            )
        gross = tuple(x / ref for x in rewards)
        if mechanics["payout_semantics"] == "profit":
            gross = (gross[0] + 1, gross[1] + 1, D(0))
        if not gross[0] >= gross[1] >= gross[2]:
            raise ValueError("Expected contest tier payout ordering")
        lo, hi = decimal(r["minimum_stake"]), decimal(r["maximum_stake"])
        if not D(0) <= lo <= hi:
            raise ValueError("Invalid stake bounds")
        result.append(Opportunity(qid, tuple(p), gross, lo, hi))
    if len({x.question_id for x in result}) != len(result):
        raise ValueError("Duplicate question IDs")
    return tuple(sorted(result, key=lambda x: x.question_id))


def maximum_expected_return(opportunities, bankroll, quantum):
    """Exact linear optimum on the declared stake grid; stable ID tie break."""
    bankroll, quantum = decimal(bankroll), decimal(quantum)
    if bankroll <= 0 or quantum <= 0:
        raise ValueError("Positive bankroll and planning quantum required")
    if any(
        x / quantum != (x / quantum).to_integral_value()
        for x in [bankroll, *[v for q in opportunities for v in (q.minimum, q.maximum)]]
    ):
        raise ValueError("Budget and bounds must lie on the declared planning grid")
    stakes = {q.question_id: q.minimum for q in opportunities}
    left = bankroll - sum(stakes.values())
    if left < 0 or sum(q.maximum for q in opportunities) < bankroll:
        raise ValueError("Infeasible full-deployment budget/bounds")
    for q in sorted(
        opportunities, key=lambda x: (-x.expected_gross_per_coin, x.question_id)
    ):
        add = min(left, q.maximum - q.minimum)
        stakes[q.question_id] += add
        left -= add
    assert left == 0
    return stakes


def joint_scenarios(opportunities, mode, *, max_states=100000, explicit_states=None):
    """Enumerate all positive atoms; never sample or silently trim small tails."""
    import numpy as np

    for q in opportunities:
        if (
            len(q.probabilities) != len(q.gross_per_coin)
            or not q.probabilities
            or any(v < 0 or v > 1 for v in q.probabilities)
            or any(v < 0 for v in q.gross_per_coin)
            or abs(sum(q.probabilities, D(0)) - 1) > D("1e-12")
        ):
            raise ValueError("Invalid complete payout marginal")
    if mode == "provided_joint":
        if (
            not isinstance(explicit_states, list)
            or not explicit_states
            or len(explicit_states) > max_states
        ):
            raise ValueError("Bounded complete joint scenario table required")
        weights, returns = [], []
        for state in explicit_states:
            p = decimal(state["probability"])
            if not D(0) < p <= 1 or set(state["events"]) != {
                q.question_id for q in opportunities
            }:
                raise ValueError("Invalid joint state probability or question coverage")
            row = []
            for q in opportunities:
                event = state["events"][q.question_id]
                if event not in q.event_names:
                    raise ValueError("Unknown joint event")
                row.append(float(q.gross_per_coin[q.event_names.index(event)]))
            if float(p) == 0:
                raise ValueError("Joint probability underflows numerical solver")
            weights.append(float(p))
            returns.append(row)
    elif mode == "independence_assumption":
        choices = []
        with localcontext() as ctx:
            ctx.prec = 80
            for q in opportunities:
                merged = {}
                for probability, gross in zip(q.probabilities, q.gross_per_coin):
                    if probability:
                        merged[gross] = merged.get(gross, D(0)) + probability
                choices.append(
                    [(probability, gross) for gross, probability in merged.items()]
                )
        if prod(map(len, choices)) > max_states:
            raise ValueError(
                "Exact joint law exceeds state limit; provide a justified smaller joint law"
            )
        weights, returns = [], []
        with localcontext() as ctx:
            ctx.prec = 80
            for state in product(*choices):
                p = prod(v[0] for v in state)
                if float(p) == 0:
                    raise ValueError(
                        "Joint probability underflows numerical solver; no tail may be dropped"
                    )
                weights.append(float(p))
                returns.append([float(v[1]) for v in state])
    elif mode == "comonotonic_stress":
        # Common rank of unfavorable/favorable outcomes, with each marginal intact.
        with localcontext() as ctx:
            ctx.prec = max(
                80,
                max(
                    min(10000, len(p.as_tuple().digits) - p.as_tuple().exponent)
                    for q in opportunities
                    for p in q.probabilities
                )
                + 10,
            )
            ranked = []
            cuts = {D(0), D(1)}
            for q in opportunities:
                upto = D(0)
                marginal = []
                for j in sorted(
                    range(len(q.probabilities)),
                    key=lambda j: (q.gross_per_coin[j], q.event_names[j]),
                ):
                    if not q.probabilities[j]:
                        continue
                    upto += q.probabilities[j]
                    cuts.add(upto)
                    marginal.append((upto, q.gross_per_coin[j]))
                ranked.append(marginal)
            cuts = sorted(cuts)
            weights, returns = [], []
            for lo, hi in zip(cuts, cuts[1:]):
                if hi == lo:
                    continue
                u = (lo + hi) / 2
                returns.append(
                    [
                        float(next(value for cut, value in marginal if u < cut))
                        for marginal in ranked
                    ]
                )
                weight = float(hi - lo)
                if weight == 0:
                    raise ValueError(
                        "Joint probability underflows numerical solver; no tail may be dropped"
                    )
                weights.append(weight)
    else:
        raise ValueError("Explicit supported dependence mode required")
    p, r = np.asarray(weights), np.asarray(returns)
    if (
        not np.isfinite(r).all()
        or not np.isfinite(p).all()
        or abs(float(p.sum()) - 1) > 1e-12
    ):
        raise ValueError("Invalid numerical joint law")
    # Verify every payout marginal, not just the joint expectation.
    for i, q in enumerate(opportunities):
        for value in set(q.gross_per_coin):
            expected = sum(
                p0 for p0, r0 in zip(q.probabilities, q.gross_per_coin) if r0 == value
            )
            if abs(float(p[r[:, i] == float(value)].sum()) - float(expected)) > 1e-10:
                raise ValueError("Joint law does not preserve payout marginals")
    return p, r


def tail_metrics(probabilities, gross_returns, stakes, bankroll, alpha):
    import numpy as np

    b, alpha = float(bankroll), float(alpha)
    if not 0 < alpha < 1:
        raise ValueError("CVaR confidence must be strictly between zero and one")
    gross = gross_returns @ np.asarray(stakes, dtype=float)
    loss = b - gross
    mean = float(np.dot(probabilities, gross))
    tail = 1 - alpha
    order = np.argsort(-loss, kind="stable")
    left = tail
    total = 0.0
    var = float(loss[order[0]])
    for j in order:
        used = min(left, float(probabilities[j]))
        total += used * float(loss[j])
        left -= used
        if used:
            var = float(loss[j])
        if left <= 1e-15:
            break
    if left > 1e-12:
        raise ValueError("Incomplete tail probability")
    return dict(
        expected_gross=mean,
        expected_net=mean - b,
        payout_standard_deviation=float(
            np.sqrt(np.dot(probabilities, (gross - mean) ** 2))
        ),
        probability_net_loss=float(probabilities[gross < b - 1e-8].sum()),
        probability_losing_half_bankroll=float(
            probabilities[gross <= b / 2 + 1e-8].sum()
        ),
        value_at_risk_loss=var,
        conditional_value_at_risk_loss=total / tail,
        cvar_confidence=alpha,
        states=len(probabilities),
    )


def expected_net(opportunities, stakes, bankroll):
    with localcontext() as ctx:
        ctx.prec = 80
        return (
            sum(
                (
                    stakes[q.question_id] * q.expected_gross_per_coin
                    for q in opportunities
                ),
                D(0),
            )
            - bankroll
        )


def minimize_tail_risk(
    opportunities, bankroll, quantum, profit_floor, joint, alpha, *, time_limit=120
):
    """Integer-grid CVaR linear program. Refuse unproved/failed solver results."""
    import numpy as np
    import scipy
    from scipy.optimize import linprog
    from scipy.sparse import csr_matrix, eye, hstack, vstack

    b, tick = float(bankroll), float(quantum)
    p, returns = joint
    n, m = len(opportunities), len(p)
    tail = 1 - float(alpha)
    if not 0 < tail < 1:
        raise ValueError("Invalid CVaR level")
    # x = integer tick counts, eta and z = loss fractions of bankroll.
    c = np.r_[np.zeros(n), 1.0, p / tail]
    a = hstack(
        [
            csr_matrix(-returns * tick / b),
            csr_matrix(-np.ones((m, 1))),
            -eye(m, format="csr"),
        ],
        format="csr",
    )
    mu = np.array([float(q.expected_gross_per_coin) for q in opportunities])
    floor_row = csr_matrix(np.r_[-mu * tick / b, np.zeros(1 + m)].reshape(1, -1))
    a = vstack([a, floor_row], format="csr")
    rhs = np.r_[-np.ones(m), -(b + float(profit_floor)) / b]
    eq = csr_matrix(np.r_[np.full(n, tick / b), np.zeros(1 + m)].reshape(1, -1))
    bounds = (
        [
            (float(q.minimum / quantum), float(q.maximum / quantum))
            for q in opportunities
        ]
        + [(None, None)]
        + [(0, None)] * m
    )
    result = linprog(
        c,
        A_ub=a,
        b_ub=rhs,
        A_eq=eq,
        b_eq=[1.0],
        bounds=bounds,
        integrality=np.r_[np.ones(n, dtype=int), np.zeros(1 + m, dtype=int)],
        method="highs",
        options={
            "time_limit": time_limit,
            "mip_rel_gap": 0.0,
            "primal_feasibility_tolerance": 1e-9,
            "dual_feasibility_tolerance": 1e-9,
        },
    )
    if not result.success or result.status != 0:
        raise ValueError("CVaR allocation not solved to optimality: " + result.message)
    stakes = {
        q.question_id: D(int(round(result.x[i]))) * quantum
        for i, q in enumerate(opportunities)
    }
    if sum(stakes.values()) != bankroll or any(
        not q.minimum <= stakes[q.question_id] <= q.maximum for q in opportunities
    ):
        raise ValueError("Solver result violates exact coin constraints")
    if expected_net(opportunities, stakes, bankroll) < profit_floor - D("0.000001"):
        raise ValueError("Solver violates exact expected-profit floor")
    return stakes, dict(
        status="OPTIMAL_WITH_NUMERICAL_TOLERANCES",
        solver="SciPy HiGHS MILP",
        scipy_version=scipy.__version__,
        objective_cvar_loss_fraction=float(result.fun),
        mip_gap=float(getattr(result, "mip_gap", 0)),
        expected_profit_validation_tolerance_coins="0.000001",
        note="Fixed inputs/configuration, complete deterministic enumeration, stable question order, no Monte Carlo. Alternative identical optima may differ across solver versions.",
    )


def propose_allocation(data):
    """Pure analytical output; no files, approvals or competition actions."""
    if data.get("schema_version") == 2:
        return propose_shadow_allocation(data)
    opportunities = parse_opportunities(data)
    bankroll, quantum = (
        decimal(data["bankroll"]),
        decimal(data["planning_coin_quantum"]),
    )
    policy = data["policy"]
    alpha = decimal(policy["cvar_confidence"])
    epsilon = decimal(policy["maximum_expected_profit_sacrifice_fraction"])
    required_reduction = decimal(policy["minimum_relative_cvar_improvement"])
    if (
        not D(0) <= epsilon < 1
        or not D(0) <= required_reduction <= 1
        or not D(0) < alpha < 1
    ):
        raise ValueError("Invalid risk/return policy")
    baseline = maximum_expected_return(opportunities, bankroll, quantum)
    maximum = expected_net(opportunities, baseline, bankroll)
    permitted = max(D(0), maximum) * epsilon
    floor = maximum - permitted
    mode = policy["dependence_mode"]
    joint = joint_scenarios(
        opportunities, mode, explicit_states=data.get("joint_states")
    )
    base_metrics = tail_metrics(
        *joint, [baseline[q.question_id] for q in opportunities], bankroll, alpha
    )
    candidate, solver = minimize_tail_risk(
        opportunities,
        bankroll,
        quantum,
        floor,
        joint,
        alpha,
        time_limit=int(policy.get("solver_time_limit_seconds", 120)),
    )
    metrics = tail_metrics(
        *joint, [candidate[q.question_id] for q in opportunities], bankroll, alpha
    )
    reduction = (
        base_metrics["conditional_value_at_risk_loss"]
        - metrics["conditional_value_at_risk_loss"]
    )
    relative = reduction / max(
        abs(base_metrics["conditional_value_at_risk_loss"]), 1e-9
    )
    # Risk tie: never spend the profit budget for no risk benefit.
    selected_candidate = reduction > 1e-6 and relative + 1e-12 >= float(
        required_reduction
    )
    selected = candidate if selected_candidate else baseline
    stress = joint_scenarios(opportunities, "comonotonic_stress")
    chosen_metrics = metrics if selected_candidate else base_metrics
    return dict(
        schema_version=1,
        status="CONDITIONAL_PROPOSAL"
        if data["mechanics"]["status"] == "conditional"
        else "PROPOSAL_ONLY",
        objective="expected_profit_first_then_tail_risk_with_explicit_profit_budget",
        policy=dict(policy),
        planning_coin_quantum=quantum,
        planning_grid_is_competition_rule=False,
        maximum_expected_net=maximum,
        allowed_expected_profit_sacrifice=permitted,
        expected_net_floor=floor,
        selected_plan="risk_reduced_within_profit_budget"
        if selected_candidate
        else "maximum_expected_profit",
        stakes=selected,
        maximum_expected_profit_stakes=baseline,
        risk_candidate_stakes=candidate,
        selected_expected_net=expected_net(opportunities, selected, bankroll),
        selected_expected_profit_sacrifice=maximum
        - expected_net(opportunities, selected, bankroll),
        maximum_expected_profit_metrics=base_metrics,
        risk_candidate_metrics=metrics,
        selected_metrics=chosen_metrics,
        candidate_relative_cvar_improvement=relative,
        solver=solver,
        comonotonic_stress_metrics=tail_metrics(
            *stress, [selected[q.question_id] for q in opportunities], bankroll, alpha
        ),
        question_statistics=[
            dict(
                question_id=q.question_id,
                expected_gross_per_1000=q.expected_gross_per_coin * 1000,
                expected_net_per_1000=(q.expected_gross_per_coin - 1) * 1000,
                p_bullseye=q.probabilities[0],
                p_partial_only=q.probabilities[1],
                p_miss=q.probabilities[2],
            )
            for q in opportunities
        ],
        warnings=[
            "Probabilities/means are research estimates, not calibrated by optimization.",
            "Marginal event probabilities do not determine dependence or portfolio loss risk.",
            "Independence, when selected, is an explicit unverified working assumption; comonotonic stress is not an estimated probability law.",
            "Risk thresholds and planning coin grid are declared preference/convention choices, not learned competition rules.",
            "Approved/submitted entries, official confidence and result histories are not changed.",
        ],
        official_records_changed=False,
    )


# Schema 2 is a separate proposed/shadow policy. Legacy schema 1 remains unchanged.
@dataclass(frozen=True)
class AllocationConstraints:
    bankroll: Decimal
    quantum: Decimal
    cash_retained: bool
    full_deployment: bool = False
    commitments: Mapping[str, Decimal] = field(default_factory=dict)
    opportunity_scope: str = "ALL_CONFIGURED_QUESTIONS"

    def __post_init__(self):
        from types import MappingProxyType

        object.__setattr__(self, "bankroll", decimal(self.bankroll))
        object.__setattr__(self, "quantum", decimal(self.quantum))
        object.__setattr__(
            self,
            "commitments",
            MappingProxyType({k: decimal(v) for k, v in self.commitments.items()}),
        )
        if self.bankroll <= 0 or self.quantum <= 0:
            raise ValueError("Positive bankroll and quantum required")
        if (
            type(self.cash_retained) is not bool
            or type(self.full_deployment) is not bool
        ):
            raise ValueError(
                "Explicit boolean accounting and full-deployment rules required"
            )
        if (
            self.bankroll / self.quantum
            != (self.bankroll / self.quantum).to_integral_value()
        ):
            raise ValueError("Bankroll must lie on coin grid")
        if not self.opportunity_scope:
            raise ValueError("Named opportunity-set scope required")


@dataclass(frozen=True)
class SoftPolicy:
    lambda_: Decimal = D(".10")
    kappa: Decimal = D(2)
    alpha: Decimal = D(".95")
    tau: Decimal = D(0)
    knot_spacing: Decimal = D(".005")
    utility_gap: Decimal = D("1e-7")
    time_limit: float = 180.0
    max_calls: int = 31
    policy_id: str = "P0_SHADOW_V1"

    def __post_init__(self):
        for name in ("lambda_", "kappa", "alpha", "tau", "knot_spacing", "utility_gap"):
            object.__setattr__(self, name, decimal(getattr(self, name)))
        if (
            self.lambda_ < 0
            or self.kappa < 0
            or not 0 < self.alpha < 1
            or self.knot_spacing <= 0
            or self.utility_gap < 0
            or isinstance(self.time_limit, bool)
            or not isfinite(self.time_limit)
            or self.time_limit <= 0
            or type(self.max_calls) is not int
            or self.max_calls < 1
        ):
            raise ValueError("Invalid soft-policy parameter")


def _ordered_valid(opportunities, constraints):
    q = tuple(sorted(opportunities, key=lambda x: x.question_id))
    if not q or len({x.question_id for x in q}) != len(q):
        raise ValueError("Nonempty unique opportunity IDs required")
    if set(constraints.commitments) - {x.question_id for x in q}:
        raise ValueError("Commitment outside named opportunity set")
    for x in q:
        if not isinstance(x.question_id, str) or not x.question_id:
            raise ValueError("Question ID required")
        p = tuple(decimal(v) for v in x.probabilities)
        g = tuple(decimal(v) for v in x.gross_per_coin)
        if (
            not p
            or len(p) != len(g)
            or len(p) != len(x.event_names)
            or len(set(x.event_names)) != len(p)
            or any(v < 0 or v > 1 for v in p)
            or abs(sum(p, D(0)) - 1) > D("1e-12")
            or any(v < 0 for v in g)
        ):
            raise ValueError("Invalid complete opportunity law")
        lo, hi = decimal(x.minimum), decimal(x.maximum)
        if not D(0) <= lo <= hi or type(x.optional) is not bool:
            raise ValueError("Invalid legal stake domain")
        vals = [lo, hi, decimal(x.current_stake)]
        if x.fixed_stake is not None:
            vals.append(decimal(x.fixed_stake))
        if x.question_id in constraints.commitments:
            vals.append(decimal(constraints.commitments[x.question_id]))
        if any(
            v / constraints.quantum != (v / constraints.quantum).to_integral_value()
            for v in vals
        ):
            raise ValueError("Official stake bounds/commitments must lie on grid")
        for v in vals[2:]:
            if v != 0 and not lo <= v <= hi:
                raise ValueError("Commitment/current stake outside legal domain")
        if x.fixed_stake is not None and x.question_id in constraints.commitments:
            if decimal(x.fixed_stake) != decimal(
                constraints.commitments[x.question_id]
            ):
                raise ValueError("Conflicting fixed commitments")
    return q


def _fixed(q, constraints):
    return (
        decimal(constraints.commitments[q.question_id])
        if q.question_id in constraints.commitments
        else (decimal(q.fixed_stake) if q.fixed_stake is not None else None)
    )


def _exact_feasible(opportunities, constraints, stakes):
    if set(stakes) != {q.question_id for q in opportunities}:
        raise ValueError("Stake vector does not cover opportunity set")
    total = D(0)
    for q in opportunities:
        x = decimal(stakes[q.question_id])
        fixed = _fixed(q, constraints)
        if (
            x < 0
            or (x != 0 and not q.minimum <= x <= q.maximum)
            or (not q.optional and x < q.minimum)
        ):
            raise ValueError("Illegal zero-or-minimum stake")
        if x / constraints.quantum != (x / constraints.quantum).to_integral_value():
            raise ValueError("Off-quantum stake")
        if fixed is not None and x != fixed:
            raise ValueError("Fixed commitment changed")
        total += x
    if total > constraints.bankroll or (
        constraints.full_deployment and total != constraints.bankroll
    ):
        raise ValueError("Budget/full-deployment constraint violated")
    return total


def _mean_coins(opportunities, constraints, stakes):
    with localcontext() as ctx:
        ctx.prec = 80
        stakes = {qid: decimal(value) for qid, value in stakes.items()}
        spent = sum(stakes.values(), D(0))
        return (
            sum(
                (
                    stakes[q.question_id] * q.expected_gross_per_coin
                    for q in opportunities
                ),
                D(0),
            )
            + (constraints.bankroll - spent if constraints.cash_retained else D(0))
            - constraints.bankroll
        )


def validate_fixed_plan(opportunities, constraints, stakes):
    """Exact legal/mean verification needs frozen marginals, not a joint law."""
    q = _ordered_valid(opportunities, constraints)
    values = {qid: decimal(value) for qid, value in stakes.items()}
    spent = _exact_feasible(q, constraints, values)
    return {
        "spent": spent,
        "unspent": constraints.bankroll - spent,
        "expected_net": _mean_coins(q, constraints, values),
    }


def _mean_tie_group(group, low, upper, total_low, total_high, *, deadline=None):
    """Exact minimum changed-count then lexicographic solution in a flat block."""
    eligible = [
        x
        for x in group
        if low[x.question_id] <= x.current_stake <= upper[x.question_id]
    ]
    for count in range(len(eligible), -1, -1):
        best = None
        for unchanged in combinations(eligible, count):
            if deadline is not None and __import__("time").monotonic() >= deadline:
                raise TimeoutError("Exact mean tie enumeration deadline exhausted")
            fixed = {x.question_id: x.current_stake for x in unchanged}
            lo = {
                x.question_id: fixed.get(x.question_id, low[x.question_id])
                for x in group
            }
            hi = {
                x.question_id: fixed.get(x.question_id, upper[x.question_id])
                for x in group
            }
            target = max(sum(lo.values(), D(0)), total_low)
            if target > min(sum(hi.values(), D(0)), total_high):
                continue
            left = target - sum(lo.values(), D(0))
            candidate = dict(lo)
            for x in reversed(group):
                take = min(left, hi[x.question_id] - candidate[x.question_id])
                candidate[x.question_id] += take
                left -= take
            key = (
                sum(candidate[x.question_id] != x.current_stake for x in group),
                tuple(candidate[x.question_id] for x in group),
            )
            if best is None or key < best[0]:
                best = (key, candidate)
        if best is not None:
            return best[1]
    raise ValueError("No feasible mean-optimum tie block")


def solve_mean(opportunities, constraints, *, minimize=False, deadline=None):
    """Exact disjunctive linear solve by support enumeration (at most 20 questions).

    Conditional on a support, the remaining box/budget LP is solved by sorted
    coefficients. Every endpoint and comparison uses Decimal, including optional
    entry gaps; this is not minimum-first greedy across optional opportunities.
    """
    q = _ordered_valid(opportunities, constraints)
    if len(q) > 20:
        raise ValueError("Exact mean support enumeration exceeds 20-question policy")
    choices = []
    for x in q:
        fixed = _fixed(x, constraints)
        choices.append(
            (bool(fixed),)
            if fixed is not None
            else ((False, True) if x.optional and x.minimum else (True,))
        )
    best = None
    with localcontext() as ctx:
        ctx.prec = 80
        for active in product(*choices):
            if deadline is not None and __import__("time").monotonic() >= deadline:
                raise TimeoutError("Exact mean enumeration deadline exhausted")
            low = {}
            upper = {}
            for x, z in zip(q, active):
                fixed = _fixed(x, constraints)
                low[x.question_id] = (
                    fixed if fixed is not None else (x.minimum if z else D(0))
                )
                upper[x.question_id] = (
                    fixed if fixed is not None else (x.maximum if z else D(0))
                )
            left = constraints.bankroll - sum(low.values(), D(0))
            if left < 0 or (
                constraints.full_deployment
                and sum(upper.values(), D(0)) < constraints.bankroll
            ):
                continue
            stakes = dict(low)
            coefficient = {
                x.question_id: x.expected_gross_per_coin
                - (1 if constraints.cash_retained else 0)
                for x in q
            }
            # For equal coefficients, fill later IDs first to minimize lexicographic stakes.
            ordered = sorted(
                q,
                key=lambda x: (
                    coefficient[x.question_id] * (1 if minimize else -1),
                    tuple(-ord(c) for c in x.question_id),
                ),
            )
            for x in ordered:
                c = coefficient[x.question_id]
                if not constraints.full_deployment and (c >= 0 if minimize else c <= 0):
                    continue
                add = min(left, upper[x.question_id] - stakes[x.question_id])
                stakes[x.question_id] += add
                left -= add
            if constraints.full_deployment and left:
                continue
            # Fill order establishes the exact mean. Flat coefficient blocks
            # still need the declared changed-count/lexicographic tie contract.
            for value in sorted(set(coefficient.values())):
                group = [x for x in q if coefficient[x.question_id] == value]
                total = sum((stakes[x.question_id] for x in group), D(0))
                high = total
                if value == 0 and not constraints.full_deployment:
                    outside = sum(
                        (
                            stakes[x.question_id]
                            for x in q
                            if coefficient[x.question_id] != value
                        ),
                        D(0),
                    )
                    high = constraints.bankroll - outside
                    total = sum((low[x.question_id] for x in group), D(0))
                stakes.update(
                    _mean_tie_group(group, low, upper, total, high, deadline=deadline)
                )
            _exact_feasible(q, constraints, stakes)
            mean = _mean_coins(q, constraints, stakes)
            changed = sum(stakes[x.question_id] != x.current_stake for x in q)
            key = (
                mean if minimize else -mean,
                changed,
                tuple(stakes[x.question_id] for x in q),
            )
            if best is None or key < best[0]:
                best = (key, stakes, mean)
    if best is None:
        raise ValueError("Infeasible legal opportunity set")
    return {
        "stakes": best[1],
        "expected_net": best[2],
        "lower_bound": best[2],
        "upper_bound": best[2],
        "status": "EXACT_SUPPORT_ENUMERATION",
        "supports_considered": prod(map(len, choices)),
        "opportunity_scope": constraints.opportunity_scope,
        "minimized": minimize,
    }


def fractional_cvar(values, probabilities, alpha):
    """Fractional-boundary upper-tail mean; raw or clipped loss is caller-owned."""
    import numpy as np

    v = np.asarray(values, dtype=float)
    p = np.asarray(probabilities, dtype=float)
    a = float(decimal(alpha))
    if (
        v.ndim != 1
        or p.shape != v.shape
        or not len(v)
        or not np.isfinite(v).all()
        or not np.isfinite(p).all()
        or (p < 0).any()
        or abs(float(p.sum()) - 1) > 1e-12
        or not 0 < a < 1
    ):
        raise ValueError("Invalid CVaR law")
    tail = 1 - a
    left = tail
    total = 0.0
    for j in np.argsort(-v, kind="stable"):
        take = min(left, float(p[j]))
        total += take * float(v[j])
        left -= take
        if left <= 1e-15:
            break
    if left > 1e-12:
        raise ValueError("Incomplete CVaR mass")
    return total / tail


def shadow_metrics(opportunities, constraints, joint, stakes, policy, maximum_mean):
    import numpy as np

    stakes = {qid: decimal(value) for qid, value in stakes.items()}
    q = _ordered_valid(opportunities, constraints)
    spent = _exact_feasible(q, constraints, stakes)
    p, g = _validate_joint(q, joint)
    b = float(constraints.bankroll)
    gross = g @ np.array([float(stakes[x.question_id]) for x in q])
    if constraints.cash_retained:
        gross += float(constraints.bankroll - spent)
    r = gross / b - 1
    mean = _mean_coins(q, constraints, stakes)
    m = float(mean / constraints.bankroll)
    d = float(maximum_mean / constraints.bankroll) - m
    if d < -1e-10:
        raise ValueError("Invalid maximum-mean reference")
    d = max(d, 0.0)
    down = fractional_cvar(np.maximum(float(policy.tau) - r, 0), p, policy.alpha)
    raw = fractional_cvar(-r, p, policy.alpha)
    # Loss indicators are discontinuous. A float-rounded near-zero profit must
    # not contradict the exact Decimal expected-profit/accounting contract.
    lookup = [{float(value): value for value in x.gross_per_coin} for x in q]
    retained = constraints.bankroll - spent if constraints.cash_retained else D(0)
    loss_mask = []
    half_mask = []
    with localcontext() as ctx:
        ctx.prec = 80
        for state in g:
            exact_gross = retained + sum(
                (
                    lookup[i][float(value)] * stakes[x.question_id]
                    for i, (x, value) in enumerate(zip(q, state))
                ),
                D(0),
            )
            loss_mask.append(exact_gross < constraints.bankroll)
            half_mask.append(exact_gross <= constraints.bankroll / 2)
    return {
        "expected_net": mean,
        "expected_gross": mean + constraints.bankroll,
        "unspent": constraints.bankroll - spent,
        "normalized_mean": m,
        "mean_sacrifice": d,
        "shortfall_cvar": down,
        "shortfall_cvar_coins": down * b,
        "raw_loss_cvar": raw,
        "raw_loss_cvar_coins": raw * b,
        "utility": m - float(policy.lambda_) * down - float(policy.kappa) * d * d,
        "probability_net_loss": float(p[np.asarray(loss_mask)].sum()),
        "probability_losing_half_bankroll": float(p[np.asarray(half_mask)].sum()),
        "loss_indicator_arithmetic": "DECIMAL_COIN_VALUES",
        "maximum_question_exposure": float(max(stakes.values()) / constraints.bankroll),
        "maximum_factor_exposure": None,
        "factor_exposure_status": "NO_VERIFIED_FACTOR_EXPOSURE_MAP",
        "states": len(p),
    }


def _validate_joint(opportunities, joint):
    import numpy as np

    p, g = np.asarray(joint[0], dtype=float), np.asarray(joint[1], dtype=float)
    if (
        p.ndim != 1
        or g.shape != (len(p), len(opportunities))
        or not len(p)
        or not np.isfinite(p).all()
        or not np.isfinite(g).all()
        or (p <= 0).any()
        or (g < 0).any()
        or abs(float(p.sum()) - 1) > 1e-12
    ):
        raise ValueError("Invalid full finite joint law")
    tolerance = 1e-10
    if len(joint) == 3:
        metadata = joint[2]
        if metadata.get("kind") != "IID_SAMPLED_PHYSICAL_COPULA_V1":
            raise ValueError("Unregistered approximate joint law")
        count = metadata.get("sample_size")
        counts = np.asarray(metadata.get("sample_counts"))
        if (
            type(count) is not int
            or count not in {65536, 131072, 262144, 524288, 1048576}
            or counts.shape != p.shape
            or not np.issubdtype(counts.dtype, np.integer)
            or (counts <= 0).any()
            or int(counts.sum()) != count
            or not np.allclose(p, counts / count, rtol=0, atol=1e-15)
        ):
            raise ValueError("Sampled joint table/count identity mismatch")
        from math import sqrt, log

        cells = sum(len(set(q.gross_per_coin)) for q in opportunities)
        delta = metadata.get("family_delta")
        looks = metadata.get("looks")
        if (
            isinstance(delta, bool)
            or not isinstance(delta, (int, float))
            or not 0 < delta <= 1e-4
            or looks != 5
        ):
            raise ValueError("Invalid sampled marginal error spending")
        tolerance = sqrt(log(2 * cells / (delta / looks)) / (2 * count))
        if abs(tolerance - float(metadata.get("marginal_tolerance", -1))) > 1e-15:
            raise ValueError("Uncertified sampled marginal tolerance")
    for i, q in enumerate(opportunities):
        for value in set(q.gross_per_coin):
            expected = sum(
                (
                    p0
                    for p0, g0 in zip(q.probabilities, q.gross_per_coin)
                    if g0 == value
                ),
                D(0),
            )
            if (
                abs(float(p[g[:, i] == float(value)].sum()) - float(expected))
                > tolerance
            ):
                raise ValueError("Joint law does not preserve frozen marginals")
    return p, g


class _SolveBudget:
    def __init__(self, policy, *, deadline=None):
        import time

        self.start = time.monotonic()
        self.policy = policy
        self.calls = 0
        self.deadline = min(
            self.start + policy.time_limit,
            deadline if deadline is not None else float("inf"),
        )

    def remaining(self):
        import time

        if self.calls >= self.policy.max_calls:
            raise TimeoutError("Allocation optimization-call budget exhausted")
        left = min(
            self.policy.time_limit - (time.monotonic() - self.start),
            self.deadline - time.monotonic(),
        )
        if left <= 0.001:
            raise TimeoutError("Allocation compute deadline exhausted")
        self.calls += 1
        return left


def _soft_problem(q, constraints, joint, policy, mmax, mmin, *, refine_at=None):
    """Sparse scenario epigraph; never an O(states**2) dense auxiliary block."""
    import numpy as np
    from scipy.sparse import csr_matrix, hstack, vstack, eye

    b = float(constraints.bankroll)
    tick = float(constraints.quantum)
    p, g = _validate_joint(q, joint)
    n = len(q)
    m = len(p)
    # k[n], active[n], changed[n], eta, h[m], sacrifice d, chord square v
    eta = 3 * n
    h0 = eta + 1
    di = h0 + m
    vi = di + 1
    size = vi + 1
    lower = np.zeros(size)
    upper = np.full(size, np.inf)
    integ = np.r_[np.ones(3 * n, dtype=int), np.zeros(m + 3, dtype=int)]
    upper[n : 3 * n] = 1
    for i, x in enumerate(q):
        upper[i] = float(x.maximum / constraints.quantum)
        if not x.optional:
            lower[n + i] = 1
        fixed = _fixed(x, constraints)
        if fixed is not None:
            lower[i] = upper[i] = float(fixed / constraints.quantum)
            lower[n + i] = upper[n + i] = int(fixed > 0)
    rows = []
    lbs = []
    ubs = []

    def row(entries, lo=-np.inf, hi=np.inf):
        rows.append(
            csr_matrix(
                (
                    [v for _, v in entries],
                    ([0] * len(entries), [i for i, _ in entries]),
                ),
                shape=(1, size),
            )
        )
        lbs.append(lo)
        ubs.append(hi)

    for i, x in enumerate(q):
        row([(i, 1), (n + i, -float(x.maximum / constraints.quantum))], hi=0)
        row([(i, -1), (n + i, float(x.minimum / constraints.quantum))], hi=0)
        big = float(x.maximum / constraints.quantum)
        cur = float(x.current_stake / constraints.quantum)
        row([(i, 1), (2 * n + i, -big)], hi=cur)
        row([(i, -1), (2 * n + i, -big)], hi=-cur)
    row(
        [(i, tick / b) for i in range(n)],
        lo=1 if constraints.full_deployment else -np.inf,
        hi=1,
    )
    mu = (
        np.array(
            [
                float(x.expected_gross_per_coin)
                - (1 if constraints.cash_retained else 0)
                for x in q
            ]
        )
        * tick
        / b
    )
    const = 0.0 if constraints.cash_retained else -1.0
    row(
        [(i, float(v)) for i, v in enumerate(mu)] + [(di, 1)],
        lo=mmax - const,
        hi=mmax - const,
    )
    dmax = max(0.0, mmax - mmin)
    upper[di] = dmax + 1e-12
    # h >= tau - R - eta, all h/eta >= 0.
    scenarios = hstack(
        [
            csr_matrix(-(g - (1 if constraints.cash_retained else 0)) * tick / b),
            csr_matrix((m, 2 * n)),
            csr_matrix(-np.ones((m, 1))),
            -eye(m, format="csr"),
            csr_matrix((m, 2)),
        ],
        format="csr",
    )
    rows.append(scenarios)
    lbs.extend([-np.inf] * m)
    ubs.extend([const - float(policy.tau)] * m)
    h = float(policy.knot_spacing)
    count = max(1, ceil(dmax / h))
    knots = np.linspace(0, dmax, count + 1)
    refined_interval = None
    if refine_at is not None and dmax > 0 and h > 0.001:
        index = min(
            len(knots) - 2,
            max(0, int(np.searchsorted(knots, refine_at, side="right")) - 1),
        )
        a, z = float(knots[index]), float(knots[index + 1])
        refined_interval = (a, z)
        local = np.linspace(a, z, max(1, ceil((z - a) / 0.001)) + 1)
        knots = np.unique(np.r_[knots, local])
    max_spacing = 0.0
    for a, z in zip(knots, knots[1:]):
        max_spacing = max(max_spacing, float(z - a))
        row([(di, a + z), (vi, -1)], hi=a * z)
    c = np.zeros(size)
    c[:n] = -mu
    c[eta] = float(policy.lambda_)
    c[h0:di] = float(policy.lambda_) * p / (1 - float(policy.alpha))
    c[vi] = float(policy.kappa)
    matrix = vstack(rows, format="csr")
    return {
        "c": c,
        "A": matrix,
        "lb": np.asarray(lbs),
        "ub": np.asarray(ubs),
        "lower": lower,
        "upper": upper,
        "integrality": integ,
        "mean": mu,
        "const": const,
        "eta": eta,
        "h0": h0,
        "di": di,
        "vi": vi,
        "p": p,
        "n": n,
        "size": size,
        "max_spacing": max_spacing,
        "knots": knots,
        "refined_interval": refined_interval,
        "matrix_nnz": matrix.nnz,
        "matrix_bytes": matrix.data.nbytes
        + matrix.indices.nbytes
        + matrix.indptr.nbytes,
    }


def _run_milp(problem, objective, budget, extra=()):
    import numpy as np
    from scipy.optimize import milp, Bounds, LinearConstraint
    from scipy.sparse import vstack, csr_matrix

    a = problem["A"]
    lb = problem["lb"]
    ub = problem["ub"]
    if extra:
        a = vstack(
            [a, *[csr_matrix(v.reshape(1, -1)) for v, _, _ in extra]], format="csr"
        )
        lb = np.r_[lb, *[lo for _, lo, _ in extra]]
        ub = np.r_[ub, *[hi for _, _, hi in extra]]
    result = milp(
        objective,
        integrality=problem["integrality"],
        bounds=Bounds(problem["lower"], problem["upper"]),
        constraints=LinearConstraint(a, lb, ub),
        options={"time_limit": budget.remaining(), "mip_rel_gap": 0.0},
    )
    if (
        result.x is None
        or result.fun is None
        or not np.isfinite(result.fun)
        or not np.isfinite(result.x).all()
    ):
        raise ValueError("No finite feasible MILP incumbent: " + result.message)
    dual = getattr(result, "mip_dual_bound", None)
    if dual is None or not np.isfinite(dual) or dual > result.fun + 1e-7:
        raise ValueError("Missing/inconsistent solver dual bound")
    return result


def solve_soft(
    opportunities,
    constraints,
    joint,
    policy=None,
    *,
    budget=None,
    mean_floor=None,
    risk_ceiling=None,
    objective="utility",
):
    """Bounded P0/chord MILP plus deterministic bounded lexicographic solves.

    A finite bound permits conditional output after a time limit. Only a proven
    solution with the recorded PWL envelope is numerically verified. All returned
    portfolios are independently rescored using the exact square and atom CVaR.
    """
    import numpy as np
    import scipy

    policy = policy or SoftPolicy()
    q = _ordered_valid(opportunities, constraints)
    budget = budget or _SolveBudget(policy)
    maximum = solve_mean(q, constraints, deadline=budget.deadline)
    minimum = solve_mean(q, constraints, minimize=True, deadline=budget.deadline)
    mmax = float(maximum["expected_net"] / constraints.bankroll)
    mmin = float(minimum["expected_net"] / constraints.bankroll)
    problem = _soft_problem(q, constraints, joint, policy, mmax, mmin)
    extra = []
    n = len(q)
    c = problem["c"].copy()
    tol = float(policy.utility_gap)
    risk = np.zeros(problem["size"])
    risk[problem["eta"]] = 1
    risk[problem["h0"] : problem["di"]] = problem["p"] / (1 - float(policy.alpha))
    mean = np.zeros(problem["size"])
    mean[:n] = problem["mean"]
    if mean_floor is not None:
        extra.append(
            (
                mean,
                float(decimal(mean_floor) / constraints.bankroll)
                - problem["const"]
                - float(D("0.000001") / constraints.bankroll),
                np.inf,
            )
        )
    if risk_ceiling is not None:
        extra.append((risk, -np.inf, float(decimal(risk_ceiling))))
    if objective == "mean":
        c = -mean
    elif objective == "risk":
        c = risk
    elif objective != "utility":
        raise ValueError("Unknown frontier objective")
    first = _run_milp(problem, c, budget, extra)
    result = first
    refinement = "NOT_RUN_NO_REMAINING_WORKLOAD_OR_REQUIRED_REFINEMENT"
    if (
        objective == "utility"
        and policy.kappa > 0
        and problem["max_spacing"] > 0.001
        and budget.calls < policy.max_calls
        and __import__("time").monotonic() < budget.deadline
    ):
        refined = _soft_problem(
            q,
            constraints,
            joint,
            policy,
            mmax,
            mmin,
            refine_at=float(first.x[problem["di"]]),
        )
        try:
            refined_first = _run_milp(refined, refined["c"], budget, extra)
        except (TimeoutError, ValueError):
            refinement = "NOT_COMPLETED_BOUNDED_LOCAL_REFINEMENT"
        else:
            problem = refined
            c = problem["c"].copy()
            first = refined_first
            result = first
            refinement = "REFINED_INITIAL_SELECTED_CELL_TO_AT_MOST_0.001"
    tie_status = "UNRESOLVED"
    tie_calls = 0
    gap = max(0.0, float(first.fun - first.mip_dual_bound))
    if first.status == 0 and gap <= tol:
        extra.append((c, -np.inf, float(first.fun) + tol))
        objectives = []
        if objective != "mean":
            objectives.append(-mean)
        if objective != "risk":
            objectives.append(risk)
        changed = np.zeros(problem["size"])
        changed[2 * n : 3 * n] = 1
        objectives.append(changed)
        for i in range(n):
            lex = np.zeros(problem["size"])
            lex[i] = 1
            objectives.append(lex)
        try:
            for obj in objectives:
                candidate = _run_milp(problem, obj, budget, extra)
                if (
                    candidate.status != 0
                    or float(candidate.fun - candidate.mip_dual_bound) > tol
                ):
                    break
                result = candidate
                tie_calls += 1
                extra.append(
                    (
                        obj,
                        -np.inf,
                        float(candidate.fun)
                        + (1e-7 if np.array_equal(obj, changed) else tol),
                    )
                )
            else:
                tie_status = "RESOLVED_BOUNDED_LEXICOGRAPHIC"
        except TimeoutError:
            pass
    stakes = {
        x.question_id: D(int(round(result.x[i]))) * constraints.quantum
        for i, x in enumerate(q)
    }
    _exact_feasible(q, constraints, stakes)
    if any(abs(result.x[i] - round(result.x[i])) > 1e-6 for i in range(n)):
        raise ValueError("Fractional integer incumbent")
    metrics = shadow_metrics(
        q, constraints, joint, stakes, policy, maximum["expected_net"]
    )
    if mean_floor is not None and metrics["expected_net"] < decimal(mean_floor) - D(
        "0.000001"
    ):
        raise ValueError("Exact mean floor violated")
    if (
        risk_ceiling is not None
        and metrics["shortfall_cvar"] > float(decimal(risk_ceiling)) + 1e-7
    ):
        raise ValueError("Actual CVaR exceeds frontier ceiling")
    pwl = float(policy.kappa) * problem["max_spacing"] ** 2 / 4
    knot_index = min(
        len(problem["knots"]) - 2,
        max(
            0,
            int(
                np.searchsorted(
                    problem["knots"], metrics["mean_sacrifice"], side="right"
                )
            )
            - 1,
        ),
    )
    local_spacing = float(
        problem["knots"][knot_index + 1] - problem["knots"][knot_index]
    )
    utility_upper = None
    utility_bound = None
    if objective == "utility":
        utility_upper = problem["const"] - float(first.mip_dual_bound) + pwl
        if metrics["utility"] > utility_upper + tol:
            raise ValueError(
                "Exact incumbent utility exceeds its purported solver upper bound"
            )
        # Include the actually rescored/rounded incumbent, not merely the
        # solver's original incumbent before bounded tie refinement.
        utility_bound = max(gap + pwl + tol, utility_upper - metrics["utility"])
    verified = first.status == 0 and gap <= tol and tie_status.startswith("RESOLVED")
    return {
        "stakes": stakes,
        "activation": {qid: value > 0 for qid, value in stakes.items()},
        "metrics": metrics,
        "maximum_mean": maximum,
        "minimum_mean": minimum,
        "status": "VERIFIED_NUMERICAL" if verified else "APPROXIMATE_WITH_BOUND",
        "solver": {
            "name": "SciPy HiGHS MILP",
            "scipy_version": scipy.__version__,
            "status": int(first.status),
            "optimized_objective": objective,
            "objective": float(first.fun),
            "dual_bound": float(first.mip_dual_bound),
            "absolute_gap": gap,
            "pwl_utility_error_bound": pwl if objective == "utility" else None,
            "total_utility_error_bound": utility_bound,
            "certified_utility_upper_bound": utility_upper,
            "reference_mean_error": 0,
            "d_max": mmax - mmin,
            "global_max_knot_spacing": problem["max_spacing"],
            "local_knot_spacing": local_spacing,
            "local_refinement": refinement,
            "refined_interval": problem["refined_interval"],
            "matrix_nnz": problem["matrix_nnz"],
            "sparse_matrix_bytes": problem["matrix_bytes"],
            "scenario_count": len(problem["p"]),
            "tie_status": tie_status,
            "tie_solves": tie_calls,
            "optimization_calls": budget.calls,
            "wall_seconds": __import__("time").monotonic() - budget.start,
            "coin_quantum": str(constraints.quantum),
            "exact_square_rescored": True,
        },
        "opportunity_scope": constraints.opportunity_scope,
        "policy_id": policy.policy_id,
        "policy_adoption": "PROVISIONAL_SHADOW_NOT_LIVE",
        "fixed_answer_optimization": True,
    }


def shadow_frontier(
    opportunities, constraints, joint, policy=None, *, selected=None, budget=None
):
    """Bounded epsilon-constraint grid plus deterministic adaptive bisection.

    The displayed frontier is always sampled. A coverage certificate is emitted
    only when every declared risk-ceiling cell has a finite optimality proof (or
    a certified infeasibility proof), with solver error explicitly propagated.
    """
    import time

    policy = policy or SoftPolicy()
    reuse_budget = budget is not None
    budget = budget or _SolveBudget(policy)
    maximum = (
        selected["maximum_mean"]
        if selected is not None
        else solve_mean(opportunities, constraints, deadline=budget.deadline)
    )
    minimum = (
        selected["minimum_mean"]
        if selected is not None
        else solve_mean(
            opportunities, constraints, minimize=True, deadline=budget.deadline
        )
    )
    points = []
    unsolved = []
    infeasible = []
    if selected is None:
        selected = solve_soft(opportunities, constraints, joint, policy, budget=budget)
    elif not reuse_budget:
        budget.calls = selected["solver"]["optimization_calls"]
        budget.start -= selected["solver"]["wall_seconds"]
        budget.deadline = min(budget.deadline, budget.start + policy.time_limit)
    points.append({"kind": "selected_soft", "result": selected})
    q = _ordered_valid(opportunities, constraints)
    maxmetrics = shadow_metrics(
        q, constraints, joint, maximum["stakes"], policy, maximum["expected_net"]
    )
    points.append(
        {
            "kind": "pure_mean",
            "result": {
                "stakes": maximum["stakes"],
                "metrics": maxmetrics,
                "status": maximum["status"],
            },
        }
    )
    risk_lower = None
    try:
        result = solve_soft(
            q, constraints, joint, policy, budget=budget, objective="risk"
        )
        points.append({"kind": "minimum_downside_then_mean", "result": result})
        risk_lower = result["solver"]["dual_bound"]
    except (TimeoutError, ValueError) as error:
        unsolved.append({"kind": "minimum_downside_then_mean", "reason": str(error)})
    # R >= -1 under the declared legal budget and nonnegative gross payouts.
    # The aspirational tau=.25 case therefore requires coverage through 1.25.
    cmax = max(D(0), D(1) + policy.tau)
    risk_grid = sorted({cmax * D(i) / 10 for i in range(11)})
    cells = [("risk_ceiling", v) for v in risk_grid]
    cells += [
        (
            "mean_floor",
            minimum["expected_net"]
            + D(str(f)) * (maximum["expected_net"] - minimum["expected_net"]),
        )
        for f in (0, 0.25, 0.5, 0.75, 1)
    ]

    def solve_cell(kind, limit, adaptive=False):
        if (
            kind == "risk_ceiling"
            and risk_lower is not None
            and float(limit) < risk_lower - 1e-7
        ):
            infeasible.append(
                {
                    "kind": kind,
                    "limit": limit,
                    "status": "PROVEN_INFEASIBLE",
                    "minimum_cvar_lower_bound": risk_lower,
                    "adaptive": adaptive,
                }
            )
            return
        try:
            result = solve_soft(
                q,
                constraints,
                joint,
                policy,
                budget=budget,
                objective="mean" if kind == "risk_ceiling" else "risk",
                **{kind: limit},
            )
            points.append(
                {"kind": kind, "limit": limit, "adaptive": adaptive, "result": result}
            )
        except (TimeoutError, ValueError) as error:
            unsolved.append(
                {
                    "kind": kind,
                    "limit": limit,
                    "adaptive": adaptive,
                    "reason": str(error),
                }
            )

    for kind, limit in cells:
        solve_cell(kind, limit)
    # Adjacent high-utility / abruptly changing portfolios get the remaining
    # workload. This exploration changes no objective, law, or preference.
    adaptive = []
    for _ in range(4):
        if budget.calls >= policy.max_calls or time.monotonic() >= budget.deadline:
            break
        candidates = []
        for kind in ("risk_ceiling", "mean_floor"):
            ordered = sorted(
                (p for p in points if p["kind"] == kind), key=lambda p: p["limit"]
            )
            for left, right in zip(ordered, ordered[1:]):
                gap = right["limit"] - left["limit"]
                if gap <= 0:
                    continue
                midpoint = (right["limit"] + left["limit"]) / 2
                if any(
                    p["kind"] == kind and p.get("limit") == midpoint
                    for p in points + unsolved + infeasible
                ):
                    continue
                high = max(
                    left["result"]["metrics"]["utility"],
                    right["result"]["metrics"]["utility"],
                )
                abrupt = sum(
                    left["result"]["stakes"][x.question_id]
                    != right["result"]["stakes"][x.question_id]
                    for x in q
                )
                normalized = float(
                    gap / (constraints.bankroll if kind == "mean_floor" else D(1))
                )
                candidates.append((-high, -abrupt, -normalized, kind, midpoint))
        if not candidates:
            break
        _, _, _, kind, midpoint = min(candidates)
        adaptive.append(
            {
                "kind": kind,
                "limit": midpoint,
                "routing": "ADJACENT_HIGH_UTILITY_OR_STAKE_CHANGE",
            }
        )
        solve_cell(kind, midpoint, True)
    unique = {tuple(p["result"]["stakes"][x.question_id] for x in q): p for p in points}
    nondominated = []
    for p in unique.values():
        a = p["result"]["metrics"]
        if not any(
            b["result"]["metrics"]["normalized_mean"] >= a["normalized_mean"] - 1e-12
            and b["result"]["metrics"]["shortfall_cvar"] <= a["shortfall_cvar"] + 1e-12
            and (
                b["result"]["metrics"]["normalized_mean"] > a["normalized_mean"] + 1e-12
                or b["result"]["metrics"]["shortfall_cvar"]
                < a["shortfall_cvar"] - 1e-12
            )
            for b in unique.values()
        ):
            nondominated.append(p)
    solved_risks = sorted(
        {
            D(0),
            cmax,
            *[p["limit"] for p in points + infeasible if p["kind"] == "risk_ceiling"],
        }
    )
    largest = max(
        (float(b - a) for a, b in zip(solved_risks, solved_risks[1:])), default=0.0
    )
    risk_points = [p for p in points if p["kind"] == "risk_ceiling"]
    coverage_complete = not any(p["kind"] == "risk_ceiling" for p in unsolved) and all(
        p["result"]["solver"]["status"] == 0
        and p["result"]["solver"]["absolute_gap"] <= float(policy.utility_gap)
        for p in risk_points
    )
    mean_error = max(
        (
            p["result"]["solver"]["absolute_gap"] + float(policy.utility_gap)
            for p in risk_points
        ),
        default=0.0,
    )
    dmax = float(
        (maximum["expected_net"] - minimum["expected_net"]) / constraints.bankroll
    )
    coverage_bound = (
        float(policy.lambda_) * largest
        + (1 + 2 * float(policy.kappa) * dmax) * mean_error
        + float(policy.lambda_) * 1e-7
        if coverage_complete
        else None
    )
    return {
        "points": points,
        "nondominated": nondominated,
        "unsolved_cells": unsolved,
        "infeasible_cells": infeasible,
        "status": "SAMPLED_CAPPED" if unsolved else "SOLVED_DECLARED_GRID",
        "risk_grid_max": str(cmax),
        "largest_remaining_risk_gap": largest,
        "coverage_utility_bound": coverage_bound,
        "coverage_bound_includes_solver_error": coverage_bound is not None,
        "adaptive_bisections": adaptive,
        "adaptive_status": "RUN"
        if adaptive
        else "NOT_RUN_NO_REMAINING_WORKLOAD_OR_REGION",
        "optimization_calls": budget.calls,
        "weighted_sweep_claimed_complete": False,
    }


def policy_sensitivities(
    opportunities, constraints, joint, policy=None, *, deadline=None
):
    """Nominated P0 and one-factor policies; no averaging across preferences."""
    policy = policy or SoftPolicy()
    variants = {}
    for name, values in (
        ("lambda_", (".0", ".025", ".05", ".10", ".20", ".40")),
        ("kappa", ("0", "2", "10")),
        ("alpha", (".90", ".95", ".99")),
        ("tau", ("0", ".25")),
    ):
        for value in values:
            v = decimal(value)
            if v == getattr(policy, name):
                continue
            key = f"{name}={v}"
            try:
                variant = replace(policy, **{name: v})
                variants[key] = solve_soft(
                    opportunities,
                    constraints,
                    joint,
                    variant,
                    budget=_SolveBudget(variant, deadline=deadline),
                )
            except (ValueError, TimeoutError) as e:
                variants[key] = {"status": "NOT_OPTIMIZED", "reason": str(e)}
    return {
        "one_factor": variants,
        "full_cross_product": "NOT_RUN_BOUNDED_WORKLOAD",
        "interpretation": "Separate provisional preferences, never probabilities",
    }


def alternative_diagnostics(
    opportunities,
    constraints,
    stakes,
    alternatives,
    *,
    central_mean=None,
    deadline=None,
):
    """Fixed-answer same-feasible-set regret, including zero-stake opportunities."""
    stakes = {qid: decimal(value) for qid, value in stakes.items()}
    central = _ordered_valid(opportunities, constraints)
    _exact_feasible(central, constraints, stakes)
    central_mean = (
        decimal(central_mean)
        if central_mean is not None
        else _mean_coins(central, constraints, stakes)
    )
    out = []
    for alternative in alternatives:
        laws = tuple(sorted(alternative["opportunities"], key=lambda x: x.question_id))
        if [x.question_id for x in laws] != [x.question_id for x in central]:
            raise ValueError(
                "Alternative comparator must include the SAME opportunity set, including unfunded questions"
            )
        for old, new in zip(central, laws):
            if (
                old.minimum,
                old.maximum,
                old.optional,
                old.fixed_stake,
                old.current_stake,
            ) != (
                new.minimum,
                new.maximum,
                new.optional,
                new.fixed_stake,
                new.current_stake,
            ):
                raise ValueError("Alternative changes feasible set")
        fixed = _mean_coins(laws, constraints, stakes)
        affected = [
            x.question_id
            for x, y in zip(central, laws)
            if (x.probabilities, x.gross_per_coin)
            != (y.probabilities, y.gross_per_coin)
        ]
        if not alternative.get("evidence_basis") or alternative.get("scope") not in {
            "ONE_QUESTION_AT_A_TIME",
            "SIMULTANEOUS_VECTOR",
        }:
            raise ValueError("Alternative evidence basis and vector scope required")
        try:
            solved = solve_mean(laws, constraints, deadline=deadline)
            status = "EXACT_MEAN_REGRET"
        except TimeoutError:
            # Relax budget/activation coupling to bound every remaining opportunity.
            # The fixed plan itself supplies a valid feasible lower bound.
            coefficient = [
                x.expected_gross_per_coin - (1 if constraints.cash_retained else 0)
                for x in laws
            ]
            upper = sum(
                (
                    max(D(0), c) * min(x.maximum, constraints.bankroll)
                    for x, c in zip(laws, coefficient)
                ),
                D(0),
            )
            upper -= D(0) if constraints.cash_retained else constraints.bankroll
            solved = {
                "status": "NOT_OPTIMIZED",
                "lower_bound": fixed,
                "upper_bound": max(fixed, upper),
                "reason": "GLOBAL_COMPUTE_DEADLINE",
                "bound_kind": "RELAXED_INDIVIDUAL_CAPS",
                "opportunity_scope": constraints.opportunity_scope,
            }
            status = "NOT_OPTIMIZED_WITH_BOUND"
        out.append(
            {
                "scenario_id": alternative["scenario_id"],
                "scope": alternative["scope"],
                "evidence_basis": alternative["evidence_basis"],
                "affected_questions": affected,
                "fixed_plan_mean": fixed,
                "mean_change": fixed - central_mean,
                "funded_negative_edges": [
                    x.question_id
                    for x in laws
                    if stakes[x.question_id] > 0 and x.expected_gross_per_coin < 1
                ],
                "opportunity_scope": constraints.opportunity_scope,
                "comparator": solved,
                "regret_lower": max(D(0), solved["lower_bound"] - fixed),
                "regret_upper": max(D(0), solved["upper_bound"] - fixed),
                "status": status,
                "structural_frequency": None,
            }
        )
    priorities = sorted(out, key=lambda x: (-x["regret_upper"], x["scenario_id"]))
    return {
        "alternatives": out,
        "optional_risk_priority": [x["scenario_id"] for x in priorities[:3]],
        "risk_reoptimization_cap": 3,
        "optional_risk_reoptimization": "NOT_RUN_BOUNDED_WORKLOAD",
        "all_alternatives_rescored": True,
    }


def _parse_shadow(data):
    allowed = {
        "schema_version",
        "bankroll",
        "planning_coin_quantum",
        "mechanics",
        "policy",
        "questions",
        "joint_states",
        "allow_conditional_planning",
        "commitments",
        "full_deployment",
        "opportunity_scope",
        "missing_questions",
        "alternatives",
        "include_frontier",
        "include_sensitivities",
        "configured_question_ids",
        "compute_budget_seconds",
        "sampled_joint_recipe",
    }
    if set(data) - allowed:
        raise ValueError(
            "Unknown allocation input fields: " + ",".join(sorted(set(data) - allowed))
        )
    mechanics = data.get("mechanics", {})
    if mechanics.get("status") not in {"verified", "conditional"} or not mechanics.get(
        "evidence"
    ):
        raise ValueError("Accounting/scaling evidence required")
    if (
        mechanics.get("status") == "conditional"
        and data.get("allow_conditional_planning") is not True
    ):
        raise ValueError("Conditional planning must be explicitly enabled")
    if mechanics.get("scaling") != "proportional" or mechanics.get(
        "payout_semantics"
    ) not in {"gross", "profit"}:
        raise ValueError("Supported scaling and payout semantics required")
    if type(mechanics.get("cash_retained")) is not bool:
        raise ValueError("Explicit cash-retained or forfeited accounting required")
    raw = data.get("questions")
    if not isinstance(raw, list) or not raw:
        raise ValueError("Nonempty questions required")
    qs = []
    for r in raw:
        if set(r) - {
            "question_id",
            "probabilities",
            "displayed_payouts",
            "reference_stake",
            "minimum_stake",
            "maximum_stake",
            "optional",
            "fixed_stake",
            "current_stake",
            "answer_ref",
            "law_hash",
            "probability_denominator",
        }:
            raise ValueError("Unknown opportunity fields")
        if r.get("probability_denominator", "UNCONDITIONAL") not in {
            "UNCONDITIONAL",
            "GIVEN_VALID_RESOLUTION",
        }:
            raise ValueError("Unadmitted opportunity probability denominator")
        events = tuple(e for e in (*EVENTS, "void") if e in r["probabilities"])
        if set(events) != set(r["probabilities"]) or not set(EVENTS) <= set(events):
            raise ValueError("Complete exclusive events required")
        ps = tuple(decimal(r["probabilities"][e]) for e in events)
        ref = decimal(r.get("reference_stake", "1000"))
        if ref <= 0:
            raise ValueError("Positive reference stake required")
        gs = tuple(decimal(r["displayed_payouts"][e]) / ref for e in events)
        if mechanics["payout_semantics"] == "profit":
            gs = tuple(
                g + 1
                if e in {"bullseye", "partial_only"}
                else (D(0) if e == "miss" else g)
                for e, g in zip(events, gs)
            )
        if gs[2] != 0:
            raise ValueError("Miss gross must be zero")
        qs.append(
            Opportunity(
                r["question_id"],
                ps,
                gs,
                decimal(r["minimum_stake"]),
                decimal(r["maximum_stake"]),
                r.get("optional", True),
                decimal(r["fixed_stake"]) if r.get("fixed_stake") is not None else None,
                decimal(r.get("current_stake", "0")),
                events,
            )
        )
    constraints = AllocationConstraints(
        data["bankroll"],
        data["planning_coin_quantum"],
        mechanics["cash_retained"],
        data.get("full_deployment", False),
        data.get("commitments", {}),
        data.get("opportunity_scope", "ALL_CONFIGURED_QUESTIONS"),
    )
    qs = _ordered_valid(qs, constraints)
    if data.get("configured_question_ids") is not None:
        configured = data["configured_question_ids"]
        missing = data.get("missing_questions", [])
        if (
            len(set(configured)) != len(configured)
            or set(configured) != {x.question_id for x in qs} | set(missing)
            or set(missing) & {x.question_id for x in qs}
        ):
            raise ValueError("Configured question/status vector mismatch")
        if missing and constraints.opportunity_scope == "ALL_CONFIGURED_QUESTIONS":
            raise ValueError(
                "Missing laws require an explicit restricted opportunity scope"
            )
    p = data.get("policy", {})
    if set(p) - {
        "policy_id",
        "lambda",
        "kappa",
        "alpha",
        "tau",
        "knot_spacing",
        "utility_gap",
        "time_limit",
        "max_calls",
        "dependence_mode",
    }:
        raise ValueError("Unknown shadow policy fields")
    policy = SoftPolicy(
        **{
            ("lambda_" if k == "lambda" else k): v
            for k, v in p.items()
            if k != "dependence_mode"
        }
    )
    return qs, constraints, policy


def compile_shadow_input(data):
    """Public, side-effect-free typed compiler for the schema2 proposal port."""
    return _parse_shadow(data)


def propose_shadow_allocation(data):
    """Version 3 fixed-answer P0 proposal; no live policy or numerical-record writes.

    Schema2 mechanics adds cash_retained(bool); full_deployment is independent.
    Policy accepts lambda/kappa/alpha/tau with the P0 defaults and a named
    dependence_mode. Every question has exclusive probabilities and gross/profit
    displayed_payouts; a void event requires its own payout. Missing laws require
    a named restricted opportunity scope and remain listed in missing_questions.
    """
    import time

    started = time.monotonic()
    total_limit = data.get("compute_budget_seconds", 1800)
    if (
        isinstance(total_limit, bool)
        or not isfinite(float(total_limit))
        or float(total_limit) <= 0
    ):
        raise ValueError("Finite positive allocation request compute budget required")
    deadline = started + float(total_limit)
    q, constraints, policy = _parse_shadow(data)
    mode = data.get("policy", {}).get("dependence_mode", "independence_assumption")
    sampled = data.get("sampled_joint_recipe")
    if mode == "physical_copula":
        if sampled is None:
            raise ValueError("Physical copula mode requires its admitted frozen recipe")
        from .forecasting.joint import sampled_physical_joint, validate_sampled_recipe

        validate_sampled_recipe(sampled, q)
        for raw, marginal in zip(
            sorted(data["questions"], key=lambda r: r["question_id"]),
            sampled["marginals"],
        ):
            if (
                raw.get("law_hash") != marginal["law_package_hash"]
                or raw.get("answer_ref") != marginal["analysis_hash"]
            ):
                raise ValueError("Sampled joint input law/answer vector drift")
        joint = sampled_physical_joint(sampled, q, deadline=deadline)
    else:
        if sampled is not None:
            raise ValueError(
                "Sampled recipe cannot silently change the named dependence mode"
            )
        joint = joint_scenarios(q, mode, explicit_states=data.get("joint_states"))
    central_budget = _SolveBudget(policy, deadline=deadline)
    selected = solve_soft(q, constraints, joint, policy, budget=central_budget)
    mean = selected["maximum_mean"]
    base = shadow_metrics(
        q, constraints, joint, mean["stakes"], policy, mean["expected_net"]
    )
    stress = joint_scenarios(q, "comonotonic_stress")
    conditional_ids = [
        r["question_id"]
        for r in data["questions"]
        if r.get("probability_denominator") == "GIVEN_VALID_RESOLUTION"
    ]
    out = {
        "schema_version": 2,
        "status": "CONDITIONAL_ON_RESTRICTED_OPPORTUNITIES"
        if data.get("missing_questions")
        else (
            "CONDITIONAL_PROPOSAL"
            if data["mechanics"]["status"] == "conditional" or conditional_ids
            else "PROPOSAL_ONLY"
        ),
        "policy_adoption": "PROVISIONAL_SHADOW_NOT_LIVE",
        "policy_id": policy.policy_id,
        "objective": "m-lambda*CVaR(max(tau-R,0))-kappa*(m_max-m)^2",
        "policy": {
            "lambda": policy.lambda_,
            "kappa": policy.kappa,
            "alpha": policy.alpha,
            "tau": policy.tau,
        },
        "stakes": selected["stakes"],
        "selected": selected,
        "maximum_expected_profit_stakes": mean["stakes"],
        "maximum_expected_net": mean["expected_net"],
        "pure_mean_metrics": base,
        "selected_expected_net": selected["metrics"]["expected_net"],
        "expected_coins_sacrificed": mean["expected_net"]
        - selected["metrics"]["expected_net"],
        "shortfall_cvar_coins_reduced": base["shortfall_cvar_coins"]
        - selected["metrics"]["shortfall_cvar_coins"],
        "common_rank_payoff_stress": shadow_metrics(
            q, constraints, stress, selected["stakes"], policy, mean["expected_net"]
        ),
        "dependence_mode": mode,
        "common_rank_interpretation": "PAYOFF_TIER_STRESS_NOT_FITTED_PHYSICAL_DEPENDENCE",
        "bankroll": constraints.bankroll,
        "unspent": selected["metrics"]["unspent"],
        "cash_retained": constraints.cash_retained,
        "full_deployment": constraints.full_deployment,
        "planning_coin_quantum": constraints.quantum,
        "planning_grid_is_competition_rule": False,
        "opportunity_scope": constraints.opportunity_scope,
        "missing_questions": data.get("missing_questions", []),
        "expectation_condition": {
            "kind": "GIVEN_VALID_RESOLUTION_FOR_DECLARED_SUBSET"
            if conditional_ids
            else "UNCONDITIONAL",
            "question_ids": conditional_ids,
        },
        "fixed_answers": True,
        "official_records_changed": False,
        "entry_status": "PROPOSED_NOT_ENTERED",
        "predictive_calibration_claimed": False,
    }
    alternatives = []
    for alt in data.get("alternatives", []):
        variant = dict(data)
        variant["questions"] = alt["questions"]
        variant.pop("alternatives", None)
        aq, ac, _ = _parse_shadow(variant)
        if ac != constraints:
            raise ValueError("Alternative feasible-set drift")
        alternatives.append(
            {
                **{k: alt[k] for k in ("scenario_id", "scope", "evidence_basis")},
                "opportunities": aq,
            }
        )
    # Mandatory cheap alternatives precede optional frontier/risk exploration.
    out["model_alternatives"] = alternative_diagnostics(
        q, constraints, selected["stakes"], alternatives, deadline=deadline
    )
    if sampled is not None:
        from .forecasting.joint import validate_selected_physical_portfolio

        precision = validate_selected_physical_portfolio(
            sampled, q, constraints, selected["stakes"], policy, deadline=deadline
        )
        out["sampled_joint_diagnostics"] = joint[2]
        out["independent_numerical_validation"] = precision
        out["population_optimum_claimed"] = False
        out["selected"]["solver"]["certificate_scope"] = (
            "SAMPLED_CVAR_TABLE_WITH_CANONICAL_MARGINAL_MEANS"
        )
        if precision["status"] != "VERIFIED_NUMERICAL":
            out["selected"]["status"] = "NUMERICAL_PRECISION_UNRESOLVED"
            out["status"] = "NUMERICAL_PRECISION_UNRESOLVED"
    out["frontier"] = (
        shadow_frontier(
            q, constraints, joint, policy, selected=selected, budget=central_budget
        )
        if data.get("include_frontier", True)
        else {"status": "NOT_RUN_BOUNDED_WORKLOAD"}
    )
    out["sensitivity"] = (
        policy_sensitivities(q, constraints, joint, policy, deadline=deadline)
        if data.get("include_sensitivities", True)
        else {"status": "NOT_RUN_BOUNDED_WORKLOAD"}
    )
    out["compute_budget"] = {
        "max_seconds": float(total_limit),
        "elapsed_seconds": time.monotonic() - started,
        "scope": "WHOLE_ALLOCATION_REQUEST_INCLUDING_ALTERNATIVES_AND_SENSITIVITIES",
        "enforcement": "COOPERATIVE_ADMISSION_AND_SOLVER_TIMEOUT_REQUIRES_OUTER_PROCESS_HARD_LIMIT",
    }
    return out
