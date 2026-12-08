"""Executor-neutral implementation envelopes; no workflow or repository side effects."""

import hashlib
from datetime import datetime
from enum import StrEnum
from pydantic import Field, model_validator
from marketmind_orchestrator.agents.outputs import (
    ImplementationHandoffOutput,
    HandoffReadiness,
    OfficialForecastWriteMode,
)
from marketmind_orchestrator.orchestrator.actions import OrchestrationAction, ActionKind
from marketmind_orchestrator.forecast_repository.schemas import (
    Record,
    RepositoryWriteAuthorization,
    ArtifactManifest,
)


class PublicationPolicy(StrEnum):
    APPLY_ONLY = "APPLY_ONLY"
    APPLY_AND_COMMIT = "APPLY_AND_COMMIT"
    APPLY_COMMIT_AND_PUSH = "APPLY_COMMIT_AND_PUSH"


class JobStatus(StrEnum):
    CREATED = "CREATED"
    PREFLIGHT = "PREFLIGHT"
    RUNNING = "RUNNING"
    CODEX_SUCCEEDED = "CODEX_SUCCEEDED"
    CODEX_FAILED = "CODEX_FAILED"
    SCOPE_REJECTED = "SCOPE_REJECTED"
    VALIDATION_FAILED = "VALIDATION_FAILED"
    STALE_REJECTED = "STALE_REJECTED"
    READY_TO_APPLY = "READY_TO_APPLY"
    APPLIED = "APPLIED"
    COMMITTED = "COMMITTED"
    PUSHED = "PUSHED"
    NO_CHANGES_NEEDED = "NO_CHANGES_NEEDED"
    INTERRUPTED = "INTERRUPTED"
    PUBLICATION_FAILED = "PUBLICATION_FAILED"
    INTERVENTION_REQUIRED = "INTERVENTION_REQUIRED"


class FailureCode(StrEnum):
    PREFLIGHT_FAILED = "PREFLIGHT_FAILED"
    CODEX_NOT_AVAILABLE = "CODEX_NOT_AVAILABLE"
    CODEX_AUTH_FAILED = "CODEX_AUTH_FAILED"
    CODEX_TIMEOUT = "CODEX_TIMEOUT"
    CODEX_EXIT_FAILURE = "CODEX_EXIT_FAILURE"
    MALFORMED_CODEX_RESULT = "MALFORMED_CODEX_RESULT"
    OUT_OF_SCOPE_CHANGE = "OUT_OF_SCOPE_CHANGE"
    VALIDATION_FAILED = "VALIDATION_FAILED"
    WORKFLOW_STALE = "WORKFLOW_STALE"
    REPOSITORY_STALE = "REPOSITORY_STALE"
    ARTIFACT_STALE = "ARTIFACT_STALE"
    APPLY_FAILED = "APPLY_FAILED"
    ROLLBACK_FAILED = "ROLLBACK_FAILED"
    COMMIT_FAILED = "COMMIT_FAILED"
    PUSH_FAILED = "PUSH_FAILED"
    INTERRUPTED = "INTERRUPTED"


class ValidationCommand(Record):
    argv: tuple[str, ...] = Field(min_length=1)
    relative_cwd: str = "."
    timeout_seconds: float = Field(default=120, gt=0, le=3600)
    required: bool = True

    @model_validator(mode="after")
    def sane_argv(self):
        if any(not arg or "\0" in arg for arg in self.argv):
            raise ValueError("Validation requires nonempty literal argv")
        return self


class ImplementationValidationPlan(Record):
    commands: tuple[ValidationCommand, ...] = Field(min_length=1)
    required_artifact_paths: tuple[str, ...] = ()
    # Only explicit trusted envelope policy may accept a validated no-op.
    allow_no_changes: bool = False
    allow_binary_artifacts: bool = False


class ScopedImplementationRequest(Record):
    action: OrchestrationAction
    expected_forecasting_head: str
    research_version: str
    handoff: ImplementationHandoffOutput
    handoff_reference: str = Field(min_length=1)
    specification_version: str
    repository_authorization: RepositoryWriteAuthorization
    implementation_manifest_paths: tuple[str, ...] = Field(min_length=1)
    validation_plan: ImplementationValidationPlan
    publication_policy: PublicationPolicy = PublicationPolicy.APPLY_ONLY
    commit_message: str | None = None

    @model_validator(mode="after")
    def coherent_request(self):
        if (
            self.action.action_kind != ActionKind.RUN_IMPLEMENTATION
            or self.action.question_id is None
        ):
            raise ValueError("A current RUN_IMPLEMENTATION action is required")
        if self.handoff.readiness != HandoffReadiness.READY:
            raise ValueError("Handoff must be READY")
        if (
            self.handoff.official_write_mode
            != OfficialForecastWriteMode.NO_OFFICIAL_FORECAST_WRITE
        ):
            raise ValueError("Official numerical writes are outside Phase 7")
        if (self.handoff.round_number, self.handoff.question_id) != (
            self.action.round_number,
            self.action.question_id,
        ):
            raise ValueError("Handoff target differs from action")
        if self.handoff.forecasting_repo_head not in (
            None,
            self.expected_forecasting_head,
        ):
            raise ValueError("Handoff repository HEAD differs")
        if (
            self.repository_authorization.expected_head
            != self.expected_forecasting_head
        ):
            raise ValueError("Authorization HEAD differs from execution baseline")
        if self.research_version != self.action.research_version:
            raise ValueError("Research version differs from action")
        digest = (
            "sha256:"
            + hashlib.sha256(self.handoff.implementation_spec.encode()).hexdigest()
        )
        if self.specification_version != digest:
            raise ValueError(
                "Specification version must hash the exact handoff specification"
            )
        if self.publication_policy != PublicationPolicy.APPLY_ONLY:
            if (
                not self.repository_authorization.allow_commit
                or not self.commit_message
                or not self.commit_message.strip()
            ):
                raise ValueError("Commit policy requires permission and message")
        if (
            self.publication_policy == PublicationPolicy.APPLY_COMMIT_AND_PUSH
            and not self.repository_authorization.allow_push
        ):
            raise ValueError("Push policy requires separate push permission")
        return self


class CodexImplementationReport(Record):
    # All schema fields are required for the CLI structured-output contract.
    summary: str
    claimed_files_changed: tuple[str, ...]
    claimed_validations_run: tuple[str, ...]
    unresolved_issues: tuple[str, ...]
    limitations: tuple[str, ...]
    notes_for_reviewer: tuple[str, ...]


class ValidationResult(Record):
    command: ValidationCommand
    exit_code: int | None
    duration_seconds: float
    passed: bool
    timed_out: bool
    stdout_artifact: str
    stderr_artifact: str
    failed_tests: dict[str, str] = Field(default_factory=dict)
    collected_tests: tuple[str, ...] = ()
    preexisting_failure: bool = False


class JobTransition(Record):
    status: JobStatus
    at: datetime


class ImplementationJobResult(Record):
    job_id: str
    action_id: str
    round_number: int
    question_id: str
    starting_workflow_revision: int
    starting_repository_head: str
    research_version: str
    specification_version: str
    authorization_id: str
    status: JobStatus = JobStatus.CREATED
    finished: bool = False
    created_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None
    execution_workflow_revision: int | None = None
    codex_version: str | None = None
    configured_model: str | None = None
    prompt_hash: str | None = None
    exit_code: int | None = None
    codex_report: CodexImplementationReport | None = None
    repair_attempts: int = 0
    actual_changed_paths: tuple[str, ...] = ()
    validation_summary: tuple[ValidationResult, ...] = ()
    implementation_manifest: ArtifactManifest | None = None
    implementation_version: str | None = None
    applied: bool = False
    commit_sha: str | None = None
    pushed: bool = False
    resulting_repository_head: str | None = None
    failure_code: FailureCode | None = None
    failure_message: str | None = None
    requires_human_review: bool = False
    runtime_artifact_directory: str
    retained_workspace: str | None = None
    history: tuple[JobTransition, ...] = ()
