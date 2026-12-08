"""Trusted Handoff inputs; analytical output never supplies approval authority."""

from dataclasses import asdict
from .snapshots import resolve_research
from marketmind_orchestrator.model_implementation.validation import marketmind_validation_plan
from marketmind_orchestrator.workflow.states import ApprovalType, ApprovalStatus


def handoff_context(app, request):
    action = request.action
    version = action.research_version
    resolve_research(app, version, action.round_number, action.question_id)
    research = app.store.load_snapshot(version)
    approvals = [
        record
        for record in app.workflow.get_approvals(action.round_number)
        if record.question_id == action.question_id
        and record.approval_type == ApprovalType.RESEARCH
        and record.status == ApprovalStatus.ACTIVE
        and record.subject_version == version
    ]
    if len(approvals) != 1:
        raise ValueError("Handoff requires exact active human research approval")
    context = app.context(action.round_number, action.question_id)
    context.update(
        execution_request=asdict(request),
        approved_research=research,
        approved_research_version=version,
        research_approval=approvals[0].model_dump(mode="json"),
        authority=app.repository.get_authority_bundle().model_dump(mode="json"),
        implementation_contract=dict(
            intent_source="Exact approved_research.items; preserve participant workflow-test intent and limitations when present",
            write_authority="Proposed paths are advisory; Phase 7 independently enforces exact scope. Research approval does not approve implementation.",
            validation_plan=marketmind_validation_plan(
                app.settings.forecast_python
                or app.settings.app_root / ".venv/bin/python",
                action.round_number,
            ).model_dump(mode="json"),
        ),
    )
    from .cycle import get

    cycle = get(app, action.round_number)
    if cycle and cycle.get("implementation_authorization"):
        context["previous_handoff_deficiencies"] = app.store.get(
            f"cycle-handoff-feedback:{action.round_number}:{action.question_id}"
        )
        context["phase_delegation"] = dict(
            authorization=cycle["implementation_authorization"],
            instruction="The participant accepted this exact research package. Resolve routine implementation choices yourself using that approved evidence. Use only this question QMD and its model_outputs directory; adapt shared-code needs into question-owned files. Do not request routine human input, expand scope, change research decisions or bypass validation. If a core approved fact is insufficient, report it honestly instead of inventing it.",
        )
    return context
