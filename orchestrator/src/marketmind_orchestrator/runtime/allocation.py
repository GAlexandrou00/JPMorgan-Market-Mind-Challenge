"""Immutable allocation proposal review and manual submission-sheet export."""

from decimal import Decimal
from marketmind_orchestrator.workflow.states import RoundWorkflowState as R
from marketmind_orchestrator.agents.outputs import AllocationOutput, AllocationReadiness


def proposal(app, number):
    token = app.store.get(f"allocation:{number}")
    return (
        dict(version=token, snapshot=app.store.load_snapshot(token)) if token else None
    )


def validate_final(app, number, output):
    if output.readiness != AllocationReadiness.FINAL_ALLOCATION_READY:
        raise ValueError("A final allocation is required")
    if any(m.status != "VERIFIED" for m in output.mechanics):
        raise ValueError(
            "Unresolved allocation mechanics require a provisional proposal"
        )
    if any(
        p.forecast_review_required for p in output.recommended_allocation or []
    ) or any(
        d.forecast_review_required
        or d.readiness not in {"READY", "READY_WITH_MATERIAL_UNCERTAINTY"}
        for d in output.question_dossiers
    ):
        raise ValueError("Required forecast review blocks final allocation")
    required = set(app.workflow.get_round(number).required_question_ids)
    proposals = output.recommended_allocation or []
    if (
        len(proposals) != len(required)
        or {p.question_id for p in proposals} != required
    ):
        raise ValueError(
            "Final allocation must contain exactly the configured questions"
        )
    config = app.repository.read_document("config/competition.yaml").data
    budget = config["rounds"].get("starting_coins_per_round")
    staking = config.get("staking", {})
    if budget is not None and sum(p.proposed_stake for p in proposals) > budget:
        raise ValueError("Allocation exceeds configured round coins")
    for proposal in proposals:
        minimum, maximum = (
            staking.get("min_stake_per_trade"),
            staking.get("max_stake_per_trade"),
        )
        if (minimum is not None and proposal.proposed_stake < minimum) or (
            maximum is not None and proposal.proposed_stake > maximum
        ):
            raise ValueError("Stake violates configured competition limits")
        increment = staking.get("stake_increment")
        if increment is not None and (
            Decimal(str(increment)) <= 0
            or proposal.proposed_stake % Decimal(str(increment)) != 0
        ):
            raise ValueError("Stake violates configured competition increment")


def approve(app, number, *, token, revision, event_id):
    current = proposal(app, number)
    round_ = app.workflow.get_round(number)
    if (
        not current
        or current["version"] != token
        or round_.allocation_version != token
        or round_.revision != revision
    ):
        raise ValueError("Allocation approval preview is stale")
    from marketmind_orchestrator.monitoring.compatibility import (
        require_benign_monitoring,
    )

    require_benign_monitoring(
        app, number, expected_head=current["snapshot"]["repository_head"]
    )
    validate_final(
        app, number, AllocationOutput.model_validate(current["snapshot"]["output"])
    )
    app.workflow.approve_allocation(
        number, token, event_id=event_id, expected_revision=revision
    )


async def revise(app, number, *, revision, reason, event_id):
    round_ = app.workflow.get_round(number)
    if round_.revision != revision:
        raise ValueError("Allocation revision request is stale")
    if round_.state in {
        R.ALLOCATION_APPROVED,
        R.AWAITING_ALLOCATION_APPROVAL,
        R.ALLOCATION_IN_PROGRESS,
    }:
        app.workflow.invalidate_allocation(
            number, reason, event_id=event_id, expected_revision=revision
        )
    elif round_.state != R.ALLOCATION_READY:
        raise ValueError("Questions must all be ready for allocation")
    # A completed non-final run leaves the round in progress; invalidation above
    # creates a new Core action without mutating the old immutable proposal.
    await app.dispatch(number)


def submission_sheet(app, number):
    round_ = app.workflow.get_round(number)
    current = proposal(app, number)
    if (
        round_.state != R.ALLOCATION_APPROVED
        or not current
        or round_.allocation_version != current["version"]
    ):
        raise ValueError("A current human-approved allocation is required")
    snapshot = current["snapshot"]
    from marketmind_orchestrator.monitoring.compatibility import (
        require_benign_monitoring,
    )

    require_benign_monitoring(app, number, expected_head=snapshot["repository_head"])
    output = AllocationOutput.model_validate(snapshot["output"])
    recommendations = output.recommended_allocation or []
    if {r.question_id for r in recommendations} != set(round_.required_question_ids):
        raise ValueError("Proposal does not contain every required question")
    rows = []
    for item in recommendations:
        context = app.repository.get_question_context(number, item.question_id)
        forecast = context.forecast.data or {}
        if not forecast.get("forecast"):
            raise ValueError(
                f"{item.question_id} has no participant-approved durable answer. Add it through the authorized forecasting workflow before final allocation."
            )
        rows.append(
            dict(
                question_id=item.question_id,
                answer=forecast["forecast"],
                stake=item.proposed_stake,
                confidence=forecast.get("confidence"),
            )
        )
    return dict(
        title="Final approved round submission sheet",
        round_number=number,
        version=current["version"],
        rows=rows,
        total_coins=sum(row["stake"] for row in rows),
        warnings=output.required_actions,
        submission="Enter this sheet into MarketMind manually. No submission has been performed.",
    )
