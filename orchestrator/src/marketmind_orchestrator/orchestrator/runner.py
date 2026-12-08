"""Deterministic coordinator, not an SDK Runner or external execution runtime."""

from dataclasses import replace
from pydantic import BaseModel, ValidationError
from marketmind_orchestrator.agents.outputs import (
    RoundTriageOutput,
    ImplementationHandoffOutput,
    AllocationOutput,
    HandoffReadiness,
    AllocationReadiness,
    QuestionAllocationReadiness,
)
from marketmind_orchestrator.workflow import WorkflowService
from marketmind_orchestrator.workflow.schemas import WorkflowSnapshot
from .actions import (
    ActionKind as K,
    OrchestrationAction,
    OrchestrationPlan,
    AgentExecutionRequest,
    ImplementationExecutionRequest,
    QuestionVersionReference,
    WriteAuthorizationCeiling,
    ImplementationResult,
    ImplementationResultStatus,
)
from .errors import ResultContractError, StaleActionError, AuthorizationCeilingError
from .planner import derive_plan, make_action

_AGENT_WAIT_KINDS = frozenset(
    {K.WAIT_FOR_TRIAGE_RESULT, K.WAIT_FOR_HANDOFF_RESULT, K.WAIT_FOR_ALLOCATION_RESULT}
)


class CoreOrchestrator:
    """Workflow is authoritative; the coordinator holds no execution/session state.

    Use WorkflowService directly for participant research/review/approval commands,
    then get_plan. Structured callbacks never create approvals. Request references
    can be rebuilt after restart; they do not prove a job was actually launched.
    """

    def __init__(self, workflow: WorkflowService):
        self.workflow = workflow

    @staticmethod
    def proposal_coordinator(*, workspace, state_root, manifest=None):
        """Proposal-only steps share this routing authority, never WorkflowService approvals."""
        from marketmind_orchestrator.proposal_pipeline.factory import create_coordinator

        return create_coordinator(workspace, state_root, manifest=manifest)

    def get_plan(self, round_number: int) -> OrchestrationPlan:
        """Read-only planning; no reconciliation or other hidden mutation."""
        return derive_plan(self.workflow.get_snapshot(round_number))

    @staticmethod
    def _validate_action(
        snapshot: WorkflowSnapshot, action: OrchestrationAction, kind: K
    ) -> None:
        if type(action) is not OrchestrationAction or action.action_kind != kind:
            raise ResultContractError(f"Expected {kind} action")
        current = next(
            (
                a
                for a in derive_plan(snapshot).actions
                if a.action_id == action.action_id
            ),
            None,
        )
        if current is None:
            raise StaleActionError(
                "Action state/revision/target no longer matches authoritative workflow"
            )
        if current != action:
            raise ResultContractError(
                "Action metadata differs from canonical planner metadata"
            )

    @staticmethod
    def _request(snapshot: WorkflowSnapshot, action: OrchestrationAction):
        round_ = snapshot.round_workflow
        if action.action_kind in _AGENT_WAIT_KINDS:
            if action.question_id is not None:
                scope = {action.question_id}
            elif action.action_kind == K.WAIT_FOR_ALLOCATION_RESULT:
                scope = set(round_.required_question_ids)
            else:
                scope = set()
            references = tuple(
                QuestionVersionReference(
                    q.question_id,
                    q.current_research_version,
                    q.current_implementation_version,
                )
                for q in snapshot.questions
                if q.question_id in scope
            )
            return AgentExecutionRequest(
                action=action,
                required_question_ids=round_.required_question_ids,
                question_versions=references,
            )
        if action.action_kind == K.WAIT_FOR_IMPLEMENTATION_RESULT:
            if action.research_version is None:
                raise ResultContractError(
                    "Implementation requires an approved research reference"
                )
            return ImplementationExecutionRequest(action, action.research_version)
        raise ResultContractError(
            "Execution requests require an explicitly started one-shot/external stage"
        )

    def build_execution_request(
        self, action: OrchestrationAction
    ) -> AgentExecutionRequest | ImplementationExecutionRequest:
        """Reconstruct a current started-stage reference; never execute or load skills."""
        if type(action) is not OrchestrationAction:
            raise ResultContractError("Expected an orchestration action")
        snapshot = self.workflow.get_snapshot(action.round_number)
        self._validate_action(snapshot, action, action.action_kind)
        return self._request(snapshot, action)

    def _start(self, action, event_id, source_kind, wait_kind, operation):
        if type(action) is not OrchestrationAction:
            raise ResultContractError("Expected an orchestration action")
        snapshot = self.workflow.get_snapshot(action.round_number)
        self._validate_action(snapshot, action, source_kind)
        args = (
            (action.round_number,)
            if action.question_id is None
            else (action.round_number, action.question_id)
        )
        changed = operation(
            *args, event_id=event_id, expected_revision=action.workflow_revision
        )
        snapshot = self.workflow.get_snapshot(action.round_number)
        record = (
            snapshot.round_workflow
            if action.question_id is None
            else next(
                q for q in snapshot.questions if q.question_id == action.question_id
            )
        )
        if record.revision != changed.revision:
            raise StaleActionError(
                "Workflow advanced after stage start; replan before dispatch"
            )
        started = next(
            (
                a
                for a in derive_plan(snapshot).actions
                if a.action_kind == wait_kind and a.question_id == action.question_id
            ),
            None,
        )
        if started is None:
            raise StaleActionError(
                "Started stage is no longer eligible; replan before dispatch"
            )
        return self._request(snapshot, started)

    def start_round_triage(
        self, action: OrchestrationAction, *, event_id: str
    ) -> AgentExecutionRequest:
        return self._start(
            action,
            event_id,
            K.RUN_ROUND_TRIAGE,
            K.WAIT_FOR_TRIAGE_RESULT,
            self.workflow.start_triage,
        )

    def start_handoff(
        self, action: OrchestrationAction, *, event_id: str
    ) -> AgentExecutionRequest:
        return self._start(
            action,
            event_id,
            K.RUN_IMPLEMENTATION_HANDOFF,
            K.WAIT_FOR_HANDOFF_RESULT,
            self.workflow.start_handoff,
        )

    def start_implementation(
        self, action: OrchestrationAction, *, event_id: str
    ) -> ImplementationExecutionRequest:
        return self._start(
            action,
            event_id,
            K.RUN_IMPLEMENTATION,
            K.WAIT_FOR_IMPLEMENTATION_RESULT,
            self.workflow.start_implementation,
        )

    def start_allocation(
        self, action: OrchestrationAction, *, event_id: str
    ) -> AgentExecutionRequest:
        return self._start(
            action,
            event_id,
            K.RUN_ALLOCATION_ANALYSIS,
            K.WAIT_FOR_ALLOCATION_RESULT,
            self.workflow.start_allocation,
        )

    def _validate_request(self, request, kind, request_type):
        if type(request) is not request_type:
            raise ResultContractError(f"Expected {request_type.__name__}")
        if type(request.action) is not OrchestrationAction:
            raise ResultContractError("Expected an orchestration action in the request")
        if (
            request_type is AgentExecutionRequest
            and request.authorization != WriteAuthorizationCeiling()
        ):
            raise AuthorizationCeilingError(
                "Phase 5 request cannot broaden write authorization"
            )
        snapshot = self.workflow.get_snapshot(request.action.round_number)
        self._validate_action(snapshot, request.action, kind)
        if request != self._request(snapshot, request.action):
            raise ResultContractError(
                "Execution request references/metadata do not match current workflow"
            )
        return snapshot

    @staticmethod
    def _validate_output(
        output, expected_type: type[BaseModel], action: OrchestrationAction
    ):
        if type(output) is not expected_type:
            raise ResultContractError(f"Expected {expected_type.__name__}")
        try:
            # Revalidate even typed instances: frozen top-level models contain mutable
            # lists, and model_copy/model_construct can bypass validation.
            validated = expected_type.model_validate(output.model_dump(mode="python"))
        except ValidationError as exc:
            raise ResultContractError(
                f"Invalid {expected_type.__name__} structure"
            ) from exc
        if validated.round_number != action.round_number:
            raise ResultContractError("Result round does not match dispatch target")
        if (
            action.question_id is not None
            and validated.question_id != action.question_id
        ):
            raise ResultContractError("Result question does not match dispatch target")
        return validated

    @staticmethod
    def _question_set(ids, required, label, *, complete=False):
        ids = tuple(ids)
        if len(ids) != len(set(ids)) or not set(ids) <= set(required):
            raise ResultContractError(
                f"{label} contains duplicate or unexpected question IDs"
            )
        if complete and set(ids) != set(required):
            raise ResultContractError(
                f"{label} must match the configured required question set"
            )

    def apply_round_triage_result(
        self,
        request: AgentExecutionRequest,
        output: RoundTriageOutput,
        *,
        triage_version: str,
        event_id: str,
    ) -> OrchestrationPlan:
        self._validate_request(request, K.WAIT_FOR_TRIAGE_RESULT, AgentExecutionRequest)
        action = request.action
        output = self._validate_output(output, RoundTriageOutput, action)
        required = request.required_question_ids
        self._question_set(
            (b.question_id for b in output.question_briefs),
            required,
            "Triage briefs",
            complete=True,
        )
        self._question_set(output.research_order, required, "Research order")
        for brief in output.question_briefs:
            self._question_set(brief.dependencies, required, "Brief dependencies")
        for dependency in output.cross_question_dependencies:
            self._question_set(
                dependency.question_ids, required, "Cross-question dependencies"
            )
        self.workflow.complete_triage(
            action.round_number,
            triage_version,
            event_id=event_id,
            expected_revision=action.workflow_revision,
        )
        return self.get_plan(action.round_number)

    def apply_handoff_result(
        self,
        request: AgentExecutionRequest,
        output: ImplementationHandoffOutput,
        *,
        event_id: str,
    ) -> OrchestrationPlan:
        self._validate_request(
            request, K.WAIT_FOR_HANDOFF_RESULT, AgentExecutionRequest
        )
        action = request.action
        output = self._validate_output(output, ImplementationHandoffOutput, action)
        if output.official_write_mode != request.authorization.handoff:
            raise AuthorizationCeilingError(
                "Handoff output exceeds NO_OFFICIAL_FORECAST_WRITE"
            )
        if output.readiness == HandoffReadiness.READY:
            self.workflow.mark_handoff_ready(
                action.round_number,
                action.question_id,
                event_id=event_id,
                expected_revision=action.workflow_revision,
            )
        else:
            self.workflow.mark_handoff_not_ready(
                action.round_number,
                action.question_id,
                "Handoff reported critical analytical gaps; research review required",
                event_id=event_id,
                expected_revision=action.workflow_revision,
            )
        return self.get_plan(action.round_number)

    def apply_implementation_result(
        self,
        request: ImplementationExecutionRequest,
        output: ImplementationResult,
        *,
        event_id: str,
    ) -> OrchestrationPlan:
        self._validate_request(
            request, K.WAIT_FOR_IMPLEMENTATION_RESULT, ImplementationExecutionRequest
        )
        action = request.action
        output = self._validate_output(output, ImplementationResult, action)
        if output.status == ImplementationResultStatus.COMPLETED:
            self.workflow.complete_implementation(
                action.round_number,
                action.question_id,
                output.implementation_version,
                event_id=event_id,
                expected_revision=action.workflow_revision,
            )
        else:
            self.workflow.record_implementation_failure(
                action.round_number,
                action.question_id,
                output.failure_reason,
                event_id=event_id,
                expected_revision=action.workflow_revision,
            )
        return self.get_plan(action.round_number)

    def _allocation_review_questions(self, output, required):
        self._question_set(
            (d.question_id for d in output.question_dossiers),
            required,
            "Allocation dossiers",
        )
        groups = [output.recommended_allocation or []] + [
            p.allocations for p in output.candidate_portfolios
        ]
        affected = {
            d.question_id
            for d in output.question_dossiers
            if d.forecast_review_required
            or d.readiness
            in {
                QuestionAllocationReadiness.STALE_REVIEW_REQUIRED,
                QuestionAllocationReadiness.NOT_READY,
            }
        }
        for group in groups:
            self._question_set(
                (s.question_id for s in group), required, "Allocation proposal"
            )
            affected.update(s.question_id for s in group if s.forecast_review_required)
        return tuple(sorted(affected))

    def apply_allocation_result(
        self,
        request: AgentExecutionRequest,
        output: AllocationOutput,
        *,
        allocation_version: str | None = None,
        event_id: str | None = None,
    ) -> OrchestrationPlan:
        snapshot = self._validate_request(
            request, K.WAIT_FOR_ALLOCATION_RESULT, AgentExecutionRequest
        )
        action = request.action
        output = self._validate_output(output, AllocationOutput, action)
        if output.write_mode != request.authorization.allocation:
            raise AuthorizationCeilingError("Allocation output exceeds PROPOSAL_ONLY")
        affected = self._allocation_review_questions(
            output, request.required_question_ids
        )
        if output.readiness == AllocationReadiness.FINAL_ALLOCATION_READY:
            if affected:
                raise ResultContractError(
                    "Final allocation readiness conflicts with explicit question review flags"
                )
            if allocation_version is None or event_id is None:
                raise ResultContractError(
                    "Final allocation requires an external proposal version and event ID"
                )
            self.workflow.mark_allocation_ready(
                action.round_number,
                allocation_version,
                event_id=event_id,
                expected_revision=action.workflow_revision,
            )
            return self.get_plan(action.round_number)
        if allocation_version is not None:
            raise ResultContractError(
                "Non-final allocation cannot become a version awaiting final approval"
            )
        if output.readiness == AllocationReadiness.PROVISIONAL_WAITING_FOR_CATALYST:
            advisories = (
                make_action(
                    K.WAIT_FOR_CATALYST,
                    snapshot,
                    reason="Participant must review catalysts in the external allocation analysis",
                ),
            )
        elif (
            output.readiness
            == AllocationReadiness.NOT_READY_COMPETITION_MECHANIC_UNRESOLVED
        ):
            advisories = (
                make_action(
                    K.RESOLVE_COMPETITION_MECHANIC,
                    snapshot,
                    reason="Participant must resolve mechanics identified in external allocation analysis",
                ),
            )
        else:
            advisories = tuple(
                make_action(
                    K.RESOLVE_QUESTION_REVIEW_REQUIRED,
                    snapshot,
                    qid,
                    reason="Allocation analysis requests explicit participant question review",
                )
                for qid in affected
            ) or (
                make_action(
                    K.RESOLVE_QUESTION_REVIEW_REQUIRED,
                    snapshot,
                    reason="Allocation requests question review; affected IDs require clarification",
                ),
            )
        # No approval invalidation, audit mutation or cached analytical state here.
        # Persisted recovery remains waiting for external allocation resolution.
        return replace(derive_plan(snapshot), advisory_actions=advisories)

    def report_agent_failure(
        self, request: AgentExecutionRequest, *, reason: str
    ) -> OrchestrationPlan:
        """Technical failure leaves the started analytical stage unchanged.

        External job/retry/audit infrastructure is deferred. This transient notice
        does not turn executor failure into analytical rejection or completion.
        """
        if (
            type(request) is not AgentExecutionRequest
            or request.action.action_kind not in _AGENT_WAIT_KINDS
        ):
            raise ResultContractError("Expected a started one-shot agent request")
        snapshot = self._validate_request(
            request, request.action.action_kind, AgentExecutionRequest
        )
        if not isinstance(reason, str) or not reason.strip() or len(reason) > 2048:
            raise ResultContractError(
                "Failure reason must be nonempty and at most 2048 characters"
            )
        notice = replace(
            request.action, reason=f"External analytical executor failed: {reason}"
        )
        return replace(derive_plan(snapshot), advisory_actions=(notice,))
