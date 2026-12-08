"""Classifies exact tolerance events and calculates supported payout expectations."""

from dataclasses import dataclass
from decimal import Decimal, localcontext

from .models import Forecast, PayoutDefinition, BandDefinition, decimal
from .validation import payout_errors, probability_errors, require_valid

EVENTS = ("bullseye", "partial_only", "miss")


def bands_for_payout(payout):
    return payout.band_definitions or (
        BandDefinition("ABSOLUTE", payout.bullseye_tolerance),
        BandDefinition("ABSOLUTE", payout.partial_tolerance),
    )


def band_intervals(answer, band):
    """Solve the exact linear inequalities on each sign of the actual value.

    None endpoints denote infinity. Division is high-precision representation of
    rational breakpoints; finite atoms are always classified by the exact predicate.
    """
    a = decimal(answer)
    r = band.coefficient
    if band.kind == "ABSOLUTE" or band.reference == "ANSWER":
        width = r if band.kind == "ABSOLUTE" else r * abs(a)
        if width == 0 and not (band.lower_inclusive and band.upper_inclusive):
            return []
        return [(a - width, a + width, band.lower_inclusive, band.upper_inclusive)]
    result = []
    with localcontext() as ctx:
        ctx.prec = 80
        for positive in (False, True):
            lo, hi = (Decimal(0), None) if positive else (None, Decimal(0))
            li = ui = True
            valid = True
            constraints = (
                ((-1 - r, -a, band.lower_inclusive), (1 - r, a, band.upper_inclusive))
                if positive
                else (
                    (r - 1, -a, band.lower_inclusive),
                    (1 + r, a, band.upper_inclusive),
                )
            )
            for coefficient, bound, inclusive in constraints:
                if coefficient == 0:
                    if bound < 0 or bound == 0 and not inclusive:
                        valid = False
                    continue
                point = bound / coefficient
                if coefficient > 0:
                    if hi is None or point < hi:
                        hi, ui = point, inclusive
                    elif point == hi:
                        ui = ui and inclusive
                else:
                    if lo is None or point > lo:
                        lo, li = point, inclusive
                    elif point == lo:
                        li = li and inclusive
            if valid and (
                lo is None or hi is None or lo < hi or lo == hi and li and ui
            ):
                result.append((lo, hi, li, ui))
    if len(result) == 2:
        left, right = result
        if (
            left[1] is None
            or right[0] is None
            or left[1] > right[0]
            or left[1] == right[0]
            and (left[3] or right[2])
        ):
            return [(left[0], right[1], left[2], right[3])]
    return result


def _atom(law, value):
    if hasattr(law, "decimal_atom_mass"):
        return law.decimal_atom_mass(value)
    if hasattr(law, "atom_mass"):
        return decimal(str(law.atom_mass(value)))
    if hasattr(law, "pmf"):
        return decimal(str(law.pmf(value)))
    return Decimal(0)


def _analytic_band_mass(law, answer, band):
    total = Decimal(0)
    for lo, hi, li, ui in band_intervals(answer, band):
        if lo is None and hi is None:
            mass = Decimal(1)
        elif lo is None:
            mass = (
                law.decimal_cdf(hi)
                if hasattr(law, "decimal_cdf")
                else decimal(str(law.cdf(hi)))
            )
            if not ui:
                mass -= _atom(law, hi)
        elif hi is None:
            mass = (
                law.decimal_sf(lo)
                if hasattr(law, "decimal_sf")
                else decimal(str(law.sf(lo)))
            )
            if li:
                mass += _atom(law, lo)
        else:
            if hasattr(law, "decimal_probability_between"):
                mass = law.decimal_probability_between(
                    lo, hi, lower_inclusive=li, upper_inclusive=ui
                )
            else:
                mass = decimal(str(law.probability_between(lo, hi)))
                if not li:
                    mass -= _atom(law, lo)
                if not ui:
                    mass -= _atom(law, hi)
        total += mass
    # Only a floating integration residual is repaired; no tail is threshold-pruned.
    if -Decimal("1e-12") <= total < 0:
        return Decimal(0)
    if 1 < total <= 1 + Decimal("1e-12"):
        return Decimal(1)
    return total


def distribution_band_probabilities(distribution, forecast, payout):
    """Transform a researched discrete p(Y) using the existing exact boundaries.

    Returns bullseye, partial-only, miss in EVENTS order; does not write a decision.
    """
    from .forecasting.distributions import DiscreteDistribution

    if not isinstance(distribution, DiscreteDistribution):
        # Only code-registered complete scientific laws may cross this boundary.
        from .forecasting.model_families import REGISTERED_LAW_TYPES

        if not isinstance(distribution, REGISTERED_LAW_TYPES):
            raise ValueError("Expected a registered complete predictive law")
        a = decimal(forecast)
        require_valid(payout_errors(payout))
        bull_band, partial_band = bands_for_payout(payout)
        bull = _analytic_band_mass(distribution, a, bull_band)
        hit = _analytic_band_mass(distribution, a, partial_band)
        if not 0 <= bull <= hit <= 1:
            raise ValueError("Invalid analytic band probabilities")
        return bull, hit - bull, 1 - hit
    totals = dict.fromkeys(EVENTS, Decimal(0))
    with localcontext() as ctx:
        ctx.prec = max(
            40,
            max(max(0, -w.as_tuple().exponent) for w in distribution.weights)
            + len(str(len(distribution.weights)))
            + 10,
        )
        if ctx.prec > 10000:
            raise ValueError("Excessive probability serialization precision")
        for actual, weight in zip(distribution.values, distribution.weights):
            totals[classify_outcome(forecast, actual, payout)] += weight
    return tuple(totals[event] for event in EVENTS)


class UnsupportedMechanic(ValueError):
    pass


@dataclass(frozen=True)
class ExpectedValue:
    expected_displayed_payout: Decimal
    expected_gross_payout: Decimal | None
    expected_profit: Decimal | None
    unavailable_reason: str | None = None


def classify_outcome(
    forecast: Decimal, actual: Decimal, payout: PayoutDefinition
) -> str:
    require_valid(payout_errors(payout))
    bull, partial = bands_for_payout(payout)
    if bull.contains(forecast, actual):
        return "bullseye"
    if partial.contains(forecast, actual):
        return "partial_only"
    return "miss"


def displayed_payouts(
    payout: PayoutDefinition, stake: Decimal
) -> tuple[Decimal, Decimal, Decimal]:
    require_valid(payout_errors(payout))
    stake = decimal(stake)
    if stake < 0:
        raise ValueError("Stake cannot be negative")
    if stake == 0:
        return Decimal(0), Decimal(0), Decimal(0)
    amounts = (
        payout.bullseye_payout_at_reference_stake,
        payout.partial_payout_at_reference_stake,
        payout.miss_payout_at_reference_stake,
    )
    if stake == payout.reference_stake:
        return amounts
    if not payout.scaling_confirmed:
        raise UnsupportedMechanic("Payout scaling is unconfirmed at this stake")
    return tuple(amount * stake / payout.reference_stake for amount in amounts)


def payout_for_event(payout: PayoutDefinition, stake: Decimal, event: str) -> Decimal:
    if event not in EVENTS:
        raise ValueError("Unknown tolerance event")
    # A zero-return miss does not require an inference about proportional scaling.
    if event == "miss" and payout.miss_payout_at_reference_stake == 0:
        require_valid(payout_errors(payout))
        if decimal(stake) < 0:
            raise ValueError("Stake cannot be negative")
        return Decimal(0)
    return displayed_payouts(payout, stake)[EVENTS.index(event)]


def gross_and_profit(
    displayed: Decimal, stake: Decimal, event: str, payout: PayoutDefinition
) -> tuple[Decimal | None, Decimal | None]:
    require_valid(payout_errors(payout))
    displayed, stake = decimal(displayed), decimal(stake)
    if event not in EVENTS or displayed < 0 or stake < 0:
        raise ValueError("Invalid event, payout or stake")
    if stake == 0:
        return Decimal(0), Decimal(0)
    if event == "miss" and displayed == 0:
        return Decimal(0), -stake
    if payout.payout_semantics == "unknown":
        return None, None
    if payout.payout_semantics == "gross":
        return displayed, displayed - stake
    # Profit-style display for a successful trade; a miss is still a stake loss.
    return displayed + stake, displayed


def expected_value(forecast: Forecast, payout: PayoutDefinition) -> ExpectedValue:
    require_valid(probability_errors(forecast.probabilities))
    if any(p is None for p in forecast.probabilities):
        raise UnsupportedMechanic("Outcome probabilities have not been supplied")
    stake = decimal(forecast.stake)
    amounts = displayed_payouts(payout, stake)
    probabilities = tuple(decimal(p) for p in forecast.probabilities)
    displayed = sum(
        (p * amount for p, amount in zip(probabilities, amounts)), Decimal(0)
    )
    conversions = [
        gross_and_profit(amount, stake, event, payout)
        for event, amount in zip(EVENTS, amounts)
    ]
    if any(gross is None for gross, _ in conversions):
        return ExpectedValue(
            displayed,
            None,
            None,
            "Gross/profit meaning of displayed payout is unconfirmed",
        )
    gross = sum(
        (p * value[0] for p, value in zip(probabilities, conversions)), Decimal(0)
    )
    profit = sum(
        (p * value[1] for p, value in zip(probabilities, conversions)), Decimal(0)
    )
    return ExpectedValue(displayed, gross, profit)
