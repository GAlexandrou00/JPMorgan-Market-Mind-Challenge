"""Faithful human-readable export; cells are copied from one accepted packet."""

from decimal import Decimal, ROUND_HALF_UP
from .contracts import digest


def _text(value):
    return "—" if value is None else str(value).replace("|", "\\|").replace("\n", " ")


def _percent(value):
    if value is None:
        return "—"
    number = Decimal(str(value))
    if not number.is_finite() or not 0 <= number <= 1:
        raise ValueError("Invalid rendered probability")
    return str((100 * number).quantize(Decimal(".01"), rounding=ROUND_HALF_UP)) + "%"


def render_proposal_markdown(envelope):
    packet = envelope["packet"]
    rows = packet.get("questions", packet.get("rows", []))
    portfolio = packet.get("portfolio")
    if not rows or len({r["question_id"] for r in rows}) != len(rows):
        raise ValueError("Missing/duplicate rendered question rows")
    lines = [
        f"Proposal status: {_text(envelope.get('status', packet.get('readiness')))} · {envelope.get('adapter', 'UNKNOWN')} · PROPOSED_NOT_ENTERED",
        "",
        "| Question | Answer | Unit | Bullseye | Partial only | Miss | Void | Proposed confidence | Proposed coins | Status |",
        "|---|---:|---|---:|---:|---:|---:|---:|---:|---|",
    ]
    for row in rows:
        probabilities = row.get("probabilities") or {}
        confidence = row.get("confidence")
        slider = confidence.get("value") if isinstance(confidence, dict) else None
        stake = row.get("stake")
        if portfolio:
            expected = portfolio.get("stakes", {}).get(row["question_id"])
            if stake != expected and not (stake is None and expected is None):
                raise ValueError("Rendered stake differs from bound portfolio")
        if row.get("answer") is not None and not row.get("calculation_hash"):
            raise ValueError("Numerical row lacks calculation provenance")
        lines.append(
            "| "
            + " | ".join(
                [
                    _text(row["question_id"]),
                    _text(row.get("answer")),
                    _text(row.get("unit")),
                    *[
                        _percent(probabilities.get(k))
                        for k in ("bullseye", "partial_only", "miss", "void")
                    ],
                    _text(slider),
                    _text(stake),
                    _text(row.get("status", row.get("reason", "INCOMPLETE"))),
                ]
            )
            + " |"
        )
    lines += [
        "",
        "Confidence follows the captured elicited event; it is separate from calibration and unknown site scoring effects.",
    ]
    if portfolio:
        allocation = portfolio.get("allocation", {})
        selected = allocation.get("selected", {})
        metrics = selected.get("metrics", {})
        lines += [
            "",
            f"Policy: {_text(allocation.get('policy_id'))} ({_text(allocation.get('policy_adoption'))}).",
            f"Opportunity set: {_text(portfolio.get('opportunity_scope'))}; missing: {_text(', '.join(packet.get('missing_opportunities', [])) or 'none')}.",
            f"Proposed stake total: {_text(sum((Decimal(str(v)) for v in portfolio['stakes'].values()), Decimal(0)))}; unspent: {_text(allocation.get('unspent'))}.",
            f"Calculated expected net: {_text(allocation.get('selected_expected_net'))}; pure-mean maximum: {_text(allocation.get('maximum_expected_net'))}.",
            f"Downside CVaR in coins: {_text(metrics.get('shortfall_cvar_coins'))}; solver: {_text(selected.get('status'))}.",
        ]
    else:
        lines += [
            "",
            "No current verified portfolio; unavailable numerical cells remain null.",
        ]
    lines += [
        "",
        f"Accepted package: {_text(envelope.get('accepted_package_ref'))}.",
        "This export records a proposal. Approval and actual competition entry require separate authentic evidence.",
        "",
    ]
    return "\n".join(lines)
