import json
import sys
from pathlib import Path
import pytest
from conftest import fixture_commit, git_test
from marketmind_orchestrator.model_implementation.schemas import (
    JobStatus as J,
    FailureCode as F,
    PublicationPolicy as P,
    ValidationCommand,
    ImplementationValidationPlan,
)
from marketmind_orchestrator.agents.outputs import (
    HandoffReadiness,
    OfficialForecastWriteMode,
)
from marketmind_orchestrator.model_implementation.errors import (
    ImplementationError,
    JobConflictError,
)
from marketmind_orchestrator.model_implementation.jobs import ImplementationJobStore
from marketmind_orchestrator.workflow.states import (
    QuestionWorkflowState as Q,
    ApprovalType,
    ApprovalStatus,
)


def successful_fake(rig, factory):
    return factory(
        writes={
            rig[
                "path"
            ]: "# CPI\n\n## Update history\nInitial view.\nApproved implementation evidence.\n"
        }
    )


def no_implementation_approval(rig):
    approvals = rig["wf"].get_approvals(1)
    assert not any(a.approval_type == ApprovalType.IMPLEMENTATION for a in approvals)
    assert any(
        a.approval_type == ApprovalType.RESEARCH and a.status == ApprovalStatus.ACTIVE
        for a in approvals
    )


def test_success_apply_only_and_isolation(implementation_rig, fake_codex):
    rig = implementation_rig
    result = rig["executor"](successful_fake(rig, fake_codex)).execute(rig["request"])
    assert result.failure_code is None, result.failure_message
    assert (
        result.status == J.APPLIED
        and result.finished
        and result.applied
        and result.requires_human_review
    )
    assert result.commit_sha is None and not result.pushed
    assert result.actual_changed_paths == (rig["path"],)
    assert (
        result.implementation_version
        == rig["repo"].artifact_manifest((rig["path"],)).token
    )
    assert rig["wf"].get_question(1, "Q01").state == Q.AWAITING_IMPLEMENTATION_REVIEW
    no_implementation_approval(rig)
    assert not Path(result.codex_report.notes_for_reviewer[0]).exists()
    directory = Path(result.runtime_artifact_directory)
    for filename in (
        "request.json",
        "prompt.txt",
        "codex_events.jsonl",
        "codex_result.json",
        "validation.json",
        "change_summary.json",
        "result.json",
    ):
        assert (directory / filename).is_file()
        assert (directory / filename).stat().st_mode & 0o777 == 0o600
    assert directory.stat().st_mode & 0o777 == 0o700
    events = (directory / "codex_events.jsonl").read_text()
    assert (
        "new.noncritical.event" in events
        and "HIDDEN" not in events
        and "PRIVATE_REASONING" not in events
    )
    assert result.prompt_hash.startswith("sha256:")
    assert rig["repo"].snapshot().head_sha == rig["request"].expected_forecasting_head


@pytest.mark.parametrize(
    "kind",
    [
        "missing-cli",
        "dirty",
        "wrong-branch",
        "stale-head",
        "bad-path",
        "auth",
        "stale-action",
        "bad-validation-cwd",
    ],
)
def test_preflight_does_not_start_workflow(implementation_rig, fake_codex, kind):
    rig = implementation_rig
    request = rig["request"]
    executable = fake_codex(mode="auth-fail" if kind == "auth" else "success")
    if kind == "missing-cli":
        executable = rig["tmp"] / "unavailable"
    if kind == "dirty":
        (rig["repo"].root / "README.md").write_text("user edit")
    if kind == "wrong-branch":
        git_test(rig["repo"].root, "checkout", "-b", "other")
    if kind == "stale-head":
        (rig["repo"].root / "README.md").write_text("new committed work")
        fixture_commit(rig["repo"].root)
    if kind == "bad-path":
        request = request.model_copy(
            update={
                "repository_authorization": request.repository_authorization.model_copy(
                    update={"allowed_paths": ("../escape",)}
                )
            }
        )
    if kind == "stale-action":
        rig["wf"].invalidate_research(1, "Q01", "new evidence", event_id="reopen")
    if kind == "bad-validation-cwd":
        request = request.model_copy(
            update={
                "validation_plan": ImplementationValidationPlan(
                    commands=(
                        ValidationCommand(
                            argv=(sys.executable, "-c", "pass"),
                            relative_cwd="../outside",
                        ),
                    )
                )
            }
        )
    before = rig["wf"].get_question(1, "Q01")
    result = rig["executor"](executable).execute(request)
    assert result.failure_code is not None and not result.applied
    assert rig["wf"].get_question(1, "Q01") == before
    assert result.execution_workflow_revision is None


@pytest.mark.parametrize(
    "mode,code",
    [
        ("fail", F.CODEX_EXIT_FAILURE),
        ("malformed", F.MALFORMED_CODEX_RESULT),
        ("timeout", F.CODEX_TIMEOUT),
    ],
)
def test_codex_failure_preserves_research_and_retries(
    implementation_rig, fake_codex, mode, code
):
    rig = implementation_rig
    before = (rig["repo"].root / rig["path"]).read_bytes()
    fake = fake_codex(
        writes={rig["path"]: "changed only in sandbox"},
        mode=mode,
        timeout=5 if mode == "timeout" else 0,
    )
    result = rig["executor"](fake, timeout=0.3 if mode == "timeout" else 5).execute(
        rig["request"]
    )
    assert result.failure_code == code, result.failure_message
    assert (
        not result.applied and (rig["repo"].root / rig["path"]).read_bytes() == before
    )
    assert rig["wf"].get_question(1, "Q01").state == Q.READY_FOR_IMPLEMENTATION
    no_implementation_approval(rig)


@pytest.mark.parametrize(
    "mode",
    [
        "out-of-scope",
        "ignored",
        "metadata",
        "branch",
        "mode",
        "symlink",
        "delete",
        "create",
        "binary",
        "secret",
    ],
)
def test_entire_unsafe_changeset_is_rejected(implementation_rig, fake_codex, mode):
    rig = implementation_rig
    writes = {rig["path"]: "approved edit\n"}
    fake_mode = mode if mode in ("metadata", "branch", "mode", "symlink") else "success"
    if mode == "out-of-scope":
        writes["data/round_01/research/q02_gdp.qmd"] = "unauthorized"
    if mode == "ignored":
        writes["__pycache__/hidden.pyc"] = "unauthorized ignored file"
    if mode == "delete":
        writes[rig["path"]] = None
    if mode == "create":
        writes["new.txt"] = "new"
    if mode == "binary":
        writes[rig["path"]] = "binary\0payload"
    if mode == "secret":
        writes[rig["path"]] = "-----BEGIN PRIVATE KEY-----\nDO_NOT_PERSIST"
    before = (rig["repo"].root / rig["path"]).read_bytes()
    result = rig["executor"](fake_codex(writes=writes, mode=fake_mode)).execute(
        rig["request"]
    )
    assert result.failure_code is not None and not result.applied
    assert (rig["repo"].root / rig["path"]).read_bytes() == before and rig[
        "repo"
    ].snapshot().is_clean
    assert rig["wf"].get_question(1, "Q01").state == Q.READY_FOR_IMPLEMENTATION
    if mode == "secret":
        assert "DO_NOT_PERSIST" not in result.model_dump_json()


@pytest.mark.parametrize("required", [True, False])
def test_required_and_optional_validation(implementation_rig, fake_codex, required):
    rig = implementation_rig
    command = ValidationCommand(
        argv=(sys.executable, "-c", "import sys; sys.exit(4)"), required=required
    )
    request = rig["request"].model_copy(
        update={"validation_plan": ImplementationValidationPlan(commands=(command,))}
    )
    result = rig["executor"](successful_fake(rig, fake_codex)).execute(request)
    assert (
        len(result.validation_summary) == 1 and not result.validation_summary[0].passed
    )
    if required:
        assert (
            result.status == J.VALIDATION_FAILED
            and not result.applied
            and rig["repo"].snapshot().is_clean
        )
        no_implementation_approval(rig)
    else:
        assert result.applied and result.requires_human_review


@pytest.mark.parametrize("allowed", [True, False])
def test_no_op_requires_trusted_policy(implementation_rig, fake_codex, allowed):
    rig = implementation_rig
    request = rig["request"].model_copy(
        update={
            "validation_plan": rig["request"].validation_plan.model_copy(
                update={"allow_no_changes": allowed}
            )
        }
    )
    result = rig["executor"](fake_codex()).execute(request)
    assert result.status == (J.NO_CHANGES_NEEDED if allowed else J.VALIDATION_FAILED)
    assert (
        not result.applied
        and result.commit_sha is None
        and rig["repo"].snapshot().is_clean
    )
    if allowed:
        assert (
            rig["wf"].get_question(1, "Q01").state == Q.AWAITING_IMPLEMENTATION_REVIEW
        )


@pytest.mark.parametrize("race", ["workflow", "head", "cas"])
def test_stale_results_never_overwrite_newer_work(
    implementation_rig, fake_codex, race, monkeypatch
):
    rig = implementation_rig
    executor = rig["executor"](successful_fake(rig, fake_codex))
    original = executor.cli.execute

    def finish(*args, **kwargs):
        result = original(*args, **kwargs)
        if race == "workflow":
            rig["wf"].invalidate_research(
                1, "Q01", "new evidence", event_id="new-research"
            )
        if race == "head":
            (rig["repo"].root / "README.md").write_text(
                "newer unrelated committed work"
            )
            fixture_commit(rig["repo"].root)
        if race == "cas":
            (rig["repo"].root / rig["path"]).write_text("newer external research")
        return result

    monkeypatch.setattr(executor.cli, "execute", finish)
    result = executor.execute(rig["request"])
    assert result.status == J.STALE_REJECTED and not result.applied
    if race == "workflow":
        assert rig["wf"].get_question(1, "Q01").state == Q.RESEARCHING
    if race == "cas":
        assert (rig["repo"].root / rig["path"]).read_text() == "newer external research"
    if race == "head":
        assert (
            rig["repo"].root / "README.md"
        ).read_text() == "newer unrelated committed work"


@pytest.mark.parametrize("operation", ["create", "delete"])
def test_authorized_creation_deletion(implementation_rig, fake_codex, operation):
    rig = implementation_rig
    extra = "src/experiment.txt"
    if operation == "delete":
        (rig["repo"].root / extra).parent.mkdir(exist_ok=True)
        (rig["repo"].root / extra).write_text("old experiment")
        fixture_commit(rig["repo"].root)
    request = rig["request"]
    auth = request.repository_authorization.model_copy(
        update={
            "expected_head": rig["repo"].snapshot().head_sha,
            "allowed_paths": (rig["path"], extra),
            "allow_create": operation == "create",
            "allow_delete": operation == "delete",
        }
    )
    request = request.model_copy(
        update={
            "repository_authorization": auth,
            "expected_forecasting_head": auth.expected_head,
        }
    )
    writes = {
        rig["path"]: "# CPI\nApproved implementation.\n",
        extra: "real synthetic experiment" if operation == "create" else None,
    }
    result = rig["executor"](fake_codex(writes=writes)).execute(request)
    assert result.failure_code is None, result.failure_message
    assert (rig["repo"].root / extra).exists() == (operation == "create")
    assert result.applied


@pytest.mark.parametrize("policy", [P.APPLY_AND_COMMIT, P.APPLY_COMMIT_AND_PUSH])
def test_authorized_publication_and_human_gate(
    implementation_rig, fake_codex, remote_tree, policy
):
    rig = implementation_rig
    bare, _ = remote_tree
    request = rig["request"].model_copy(
        update={
            "publication_policy": policy,
            "commit_message": "r1 q01: approved implementation",
            "repository_authorization": rig[
                "request"
            ].repository_authorization.model_copy(
                update={
                    "allow_commit": True,
                    "allow_push": policy == P.APPLY_COMMIT_AND_PUSH,
                }
            ),
        }
    )
    result = rig["executor"](successful_fake(rig, fake_codex)).execute(request)
    assert result.failure_code is None, result.failure_message
    assert result.commit_sha and rig["repo"].snapshot().is_clean
    assert (
        git_test(rig["repo"].root, "show", "--format=", "--name-only", "HEAD")
        == rig["path"]
    )
    assert result.pushed == (policy == P.APPLY_COMMIT_AND_PUSH)
    assert git_test(bare, "rev-parse", "refs/heads/main") == (
        result.commit_sha if result.pushed else request.expected_forecasting_head
    )
    assert rig["wf"].get_question(1, "Q01").state == Q.AWAITING_IMPLEMENTATION_REVIEW
    no_implementation_approval(rig)


def test_job_idempotency_and_conflict(implementation_rig, fake_codex):
    rig = implementation_rig
    executor = rig["executor"](successful_fake(rig, fake_codex))
    first = executor.execute(rig["request"])
    assert first.failure_code is None
    assert executor.execute(rig["request"]) == first
    changed = rig["request"].model_copy(
        update={"handoff_reference": "different-spec-reference"}
    )
    with pytest.raises(JobConflictError):
        executor.execute(changed)
    assert ImplementationJobStore(rig["jobs"].root).get(first.action_id) == first


def test_reported_analytical_obstacle_does_not_invalidate_research(
    implementation_rig, fake_codex
):
    rig = implementation_rig
    result = rig["executor"](fake_codex(unresolved=True)).execute(rig["request"])
    assert result.status == J.VALIDATION_FAILED and not result.applied
    assert rig["wf"].get_question(1, "Q01").state == Q.READY_FOR_IMPLEMENTATION
    no_implementation_approval(rig)


def test_validation_uses_isolated_source(implementation_rig, fake_codex):
    rig = implementation_rig
    package = rig["repo"].root / "src/synthetic_package"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text('VALUE="ORIGINAL"\n')
    fixture_commit(rig["repo"].root)
    path = "src/synthetic_package/__init__.py"
    auth = rig["request"].repository_authorization.model_copy(
        update={
            "expected_head": rig["repo"].snapshot().head_sha,
            "allowed_paths": (rig["path"], path),
        }
    )
    command = ValidationCommand(
        argv=(
            sys.executable,
            "-c",
            'import synthetic_package; assert synthetic_package.VALUE=="SANDBOX"; print(synthetic_package.__file__)',
        )
    )
    request = rig["request"].model_copy(
        update={
            "expected_forecasting_head": auth.expected_head,
            "repository_authorization": auth,
            "implementation_manifest_paths": (rig["path"], path),
            "validation_plan": ImplementationValidationPlan(commands=(command,)),
        }
    )
    result = rig["executor"](fake_codex(writes={path: 'VALUE="SANDBOX"\n'})).execute(
        request
    )
    assert result.failure_code is None, result.failure_message
    output = (
        Path(result.runtime_artifact_directory) / "validation_0_stdout.txt"
    ).read_text()
    assert (
        "marketmind-implementation-" in output and str(rig["repo"].root) not in output
    )


def test_publication_race_retains_local_commit(
    implementation_rig, fake_codex, remote_tree, monkeypatch
):
    rig = implementation_rig
    bare, other = remote_tree
    request = rig["request"].model_copy(
        update={
            "publication_policy": P.APPLY_COMMIT_AND_PUSH,
            "commit_message": "approved implementation",
            "repository_authorization": rig[
                "request"
            ].repository_authorization.model_copy(
                update={"allow_commit": True, "allow_push": True}
            ),
        }
    )
    original = rig["repo"].git.run

    def race(args, **kwargs):
        if args[0] == "push":
            (other / "README.md").write_text("new remote state")
            fixture_commit(other)
            git_test(other, "push")
        return original(args, **kwargs)

    monkeypatch.setattr(rig["repo"].git, "run", race)
    result = rig["executor"](successful_fake(rig, fake_codex)).execute(request)
    assert (
        result.failure_code == F.PUSH_FAILED and result.status == J.PUBLICATION_FAILED
    )
    assert (
        result.commit_sha
        and result.applied
        and not result.pushed
        and result.requires_human_review
    )
    assert git_test(bare, "rev-parse", "refs/heads/main") != result.commit_sha
    assert rig["wf"].get_question(1, "Q01").state == Q.IMPLEMENTATION_IN_PROGRESS
    no_implementation_approval(rig)


@pytest.mark.parametrize("publication_window", [False, True])
def test_dead_owner_restart_recovery(
    implementation_rig, fake_codex, publication_window
):
    import subprocess

    rig = implementation_rig
    record = rig["jobs"].reserve(rig["request"])
    script = """import sys
from pathlib import Path
from marketmind_orchestrator.config import Settings
from marketmind_orchestrator.workflow import WorkflowService
from marketmind_orchestrator.orchestrator.runner import CoreOrchestrator
from marketmind_orchestrator.model_implementation.jobs import ImplementationJobStore
from marketmind_orchestrator.model_implementation.schemas import ScopedImplementationRequest, JobStatus
jobs=ImplementationJobStore(Path(sys.argv[1]))
request=ScopedImplementationRequest.model_validate_json(Path(sys.argv[2]).read_text())
record=jobs.claim(request.action.action_id)
core=CoreOrchestrator(WorkflowService(Settings(state_db=Path(sys.argv[3]))))
started=core.start_implementation(request.action,event_id=f'implementation:{record.job_id}:start')
status=JobStatus.APPLIED if sys.argv[4]=='True' else JobStatus.RUNNING
record=jobs.changed(record,status,execution_workflow_revision=started.action.workflow_revision)
jobs.save(record)
"""
    subprocess.run(
        [
            sys.executable,
            "-c",
            script,
            str(rig["jobs"].root),
            str(Path(record.runtime_artifact_directory) / "request.json"),
            str(rig["tmp"] / "workflow.sqlite3"),
            str(publication_window),
        ],
        check=True,
        capture_output=True,
    )
    executor = rig["executor"](fake_codex())
    results = executor.recover_interrupted()
    assert len(results) == 1
    result = results[0]
    assert result.status == (
        J.INTERVENTION_REQUIRED if publication_window else J.INTERRUPTED
    )
    assert rig["wf"].get_question(1, "Q01").state == (
        Q.IMPLEMENTATION_IN_PROGRESS
        if publication_window
        else Q.READY_FOR_IMPLEMENTATION
    )
    assert executor.recover_interrupted() == ()
    no_implementation_approval(rig)


def test_live_owner_recovery_is_refused(implementation_rig, fake_codex):
    rig = implementation_rig
    record = rig["jobs"].reserve(rig["request"])
    assert rig["jobs"].claim(record.action_id) is not None
    with pytest.raises(JobConflictError):
        rig["executor"](fake_codex()).recover_interrupted()


def test_validation_timeout(implementation_rig, fake_codex):
    rig = implementation_rig
    command = ValidationCommand(
        argv=(sys.executable, "-c", "import time; time.sleep(5)"), timeout_seconds=0.1
    )
    request = rig["request"].model_copy(
        update={"validation_plan": ImplementationValidationPlan(commands=(command,))}
    )
    result = rig["executor"](successful_fake(rig, fake_codex)).execute(request)
    assert (
        result.status == J.VALIDATION_FAILED and result.validation_summary[0].timed_out
    )
    assert rig["repo"].snapshot().is_clean


def test_required_output_missing(implementation_rig, fake_codex):
    rig = implementation_rig
    extra = "data/round_01/model_outputs/Q01/required.json"
    auth = rig["request"].repository_authorization.model_copy(
        update={"allowed_paths": (rig["path"], extra), "allow_create": True}
    )
    plan = rig["request"].validation_plan.model_copy(
        update={"required_artifact_paths": (extra,)}
    )
    request = rig["request"].model_copy(
        update={"repository_authorization": auth, "validation_plan": plan}
    )
    result = rig["executor"](successful_fake(rig, fake_codex)).execute(request)
    assert result.status == J.VALIDATION_FAILED and not result.applied


@pytest.mark.parametrize(
    "change",
    [
        "handoff-not-ready",
        "official-write",
        "spec-hash",
        "policy-permission",
        "manifest-scope",
    ],
)
def test_execution_envelope_cannot_bypass_authority(
    implementation_rig, fake_codex, change
):
    rig = implementation_rig
    request = rig["request"]
    if change == "handoff-not-ready":
        request = request.model_copy(
            update={
                "handoff": request.handoff.model_copy(
                    update={
                        "readiness": HandoffReadiness.NOT_READY,
                        "implementation_spec": None,
                        "blockers": ["critical gap"],
                    }
                )
            }
        )
    if change == "official-write":
        request = request.model_copy(
            update={
                "handoff": request.handoff.model_copy(
                    update={
                        "official_write_mode": OfficialForecastWriteMode.DRAFT_FORECAST_WRITE_AUTHORIZED
                    }
                )
            }
        )
    if change == "spec-hash":
        request = request.model_copy(update={"specification_version": "sha256:wrong"})
    if change == "policy-permission":
        request = request.model_copy(
            update={
                "publication_policy": P.APPLY_AND_COMMIT,
                "commit_message": "unauthorized",
            }
        )
    if change == "manifest-scope":
        request = request.model_copy(
            update={"implementation_manifest_paths": ("README.md",)}
        )
    before = rig["wf"].get_question(1, "Q01")
    try:
        result = rig["executor"](fake_codex()).execute(request)
        assert result.failure_code is not None and not result.applied
    except ImplementationError as error:
        assert error.code == F.PREFLIGHT_FAILED
    assert rig["wf"].get_question(1, "Q01") == before


def test_cancelled_process_is_not_applied(implementation_rig, fake_codex):
    import threading

    rig = implementation_rig
    cancelled = threading.Event()
    cancelled.set()
    result = rig["executor"](fake_codex(timeout=10)).execute(
        rig["request"], cancellation=cancelled
    )
    assert (
        result.status == J.INTERRUPTED
        and not result.applied
        and rig["repo"].snapshot().is_clean
    )


def test_file_size_limit(implementation_rig, fake_codex):
    rig = implementation_rig
    result = rig["executor"](
        fake_codex(writes={rig["path"]: "x" * 5000}), max_file_bytes=1000
    ).execute(rig["request"])
    assert result.status == J.SCOPE_REJECTED and not result.applied


def test_failed_workspace_retention_is_opt_in(implementation_rig, fake_codex):
    import shutil

    rig = implementation_rig
    result = rig["executor"](
        fake_codex(mode="fail"), retain_failed_workspaces=True
    ).execute(rig["request"])
    assert result.retained_workspace and Path(result.retained_workspace).is_dir()
    shutil.rmtree(Path(result.retained_workspace).parent)


def test_post_transfer_failure_rolls_back_exact_bytes(
    implementation_rig, fake_codex, monkeypatch
):
    rig = implementation_rig
    before = (rig["repo"].root / rig["path"]).read_bytes()
    original = rig["repo"].artifact_manifest

    def fail(*args, **kwargs):
        raise ValueError("injected post-transfer verification failure")

    monkeypatch.setattr(rig["repo"], "artifact_manifest", fail)
    result = rig["executor"](successful_fake(rig, fake_codex)).execute(rig["request"])
    assert not result.applied and result.failure_code == F.APPLY_FAILED
    assert (rig["repo"].root / rig["path"]).read_bytes() == before and rig[
        "repo"
    ].snapshot().is_clean


def test_rollback_cas_protects_new_external_bytes(
    implementation_rig, fake_codex, monkeypatch
):
    rig = implementation_rig

    def changed(*args, **kwargs):
        (rig["repo"].root / rig["path"]).write_text("external change after transfer")
        raise ValueError("injected failure")

    monkeypatch.setattr(rig["repo"], "artifact_manifest", changed)
    result = rig["executor"](successful_fake(rig, fake_codex)).execute(rig["request"])
    assert (
        result.failure_code == F.ROLLBACK_FAILED
        and result.status == J.INTERVENTION_REQUIRED
    )
    assert result.requires_human_review
    assert (
        rig["repo"].root / rig["path"]
    ).read_text() == "external change after transfer"


def test_commit_failure_restores_files_and_scoped_index(
    implementation_rig, fake_codex, monkeypatch
):
    from marketmind_orchestrator.forecast_repository.errors import GitCommandError

    rig = implementation_rig
    request = rig["request"].model_copy(
        update={
            "publication_policy": P.APPLY_AND_COMMIT,
            "commit_message": "synthetic implementation",
            "repository_authorization": rig[
                "request"
            ].repository_authorization.model_copy(update={"allow_commit": True}),
        }
    )
    original = rig["repo"].git.run

    def fail_commit(args, **kwargs):
        if args[0] == "commit":
            raise GitCommandError("injected commit failure")
        return original(args, **kwargs)

    monkeypatch.setattr(rig["repo"].git, "run", fail_commit)
    result = rig["executor"](successful_fake(rig, fake_codex)).execute(request)
    assert result.failure_code == F.COMMIT_FAILED and not result.applied
    assert rig["repo"].snapshot().is_clean


def test_explicit_preflight_retry_reuses_job_without_duplicate_launch(
    implementation_rig, fake_codex
):
    rig = implementation_rig
    first = rig["executor"](rig["tmp"] / "missing-cli").execute(rig["request"])
    assert first.failure_code == F.CODEX_NOT_AVAILABLE
    rig["jobs"].retry_preflight(first.action_id)
    second = rig["executor"](successful_fake(rig, fake_codex)).execute(rig["request"])
    assert second.failure_code is None and second.job_id == first.job_id
    with pytest.raises(JobConflictError):
        rig["jobs"].retry_preflight(second.action_id)


def test_runtime_inside_tracked_source_is_refused_before_write(implementation_rig):
    rig = implementation_rig
    path = rig["repo"].root / "runtime_logs"
    with pytest.raises(ValueError):
        ImplementationJobStore(path)
    assert not path.exists()


def test_trusted_forecasting_validation_recipe():
    from marketmind_orchestrator.model_implementation.validation import (
        marketmind_validation_plan,
    )

    plan = marketmind_validation_plan(sys.executable, 1)
    assert plan.commands[0].argv == (sys.executable, "-m", "pytest")
    assert plan.commands[1].argv == (
        sys.executable,
        "-m",
        "marketmind",
        "validate",
        "--round",
        "1",
    )
    assert plan.commands[2].argv == (
        sys.executable,
        "-m",
        "marketmind",
        "summary",
        "--round",
        "1",
    )


def test_parallel_reservation_and_claim_has_one_owner(implementation_rig):
    from concurrent.futures import ThreadPoolExecutor

    rig = implementation_rig
    with ThreadPoolExecutor(max_workers=2) as pool:
        records = list(
            pool.map(lambda _: rig["jobs"].reserve(rig["request"]), range(2))
        )
    assert records[0].job_id == records[1].job_id
    with ThreadPoolExecutor(max_workers=2) as pool:
        claims = list(
            pool.map(lambda _: rig["jobs"].claim(records[0].action_id), range(2))
        )
    assert sum(c is not None for c in claims) == 1


def test_reported_limitations_reach_review_when_trusted_checks_pass(
    implementation_rig, fake_codex
):
    rig = implementation_rig
    result = rig["executor"](
        fake_codex(writes={rig["path"]: "# CPI\nApproved evidence.\n"}, unresolved=True)
    ).execute(rig["request"])
    assert result.requires_human_review and result.applied
    assert result.codex_report.unresolved_issues == ("missing approved data",)
    no_implementation_approval(rig)


def test_validation_repair_stays_in_one_job_and_reports_stages(
    implementation_rig, fake_codex
):
    rig = implementation_rig
    command = ValidationCommand(
        argv=(
            sys.executable,
            "-c",
            f'from pathlib import Path; assert "repaired" in Path({rig["path"]!r}).read_text()',
        )
    )
    request = rig["request"].model_copy(
        update={"validation_plan": ImplementationValidationPlan(commands=(command,))}
    )
    executor = rig["executor"](fake_codex(writes={rig["path"]: "first attempt"}))
    original = executor.cli.execute
    calls = []

    def execute(path, directory, prompt, **kwargs):
        calls.append(prompt)
        process, report = original(path, directory, prompt, **kwargs)
        if len(calls) == 2:
            (path / rig["path"]).write_text("repaired approved evidence")
        return process, report

    executor.cli.execute = execute
    stages = []
    result = executor.execute(
        request, on_progress=lambda stage, text: stages.append(stage)
    )
    assert result.requires_human_review and result.repair_attempts == 1
    assert len(calls) == 2 and "Repair the current work" in calls[1]
    assert stages == ["checking", "working", "repair-1", "verified"]
    assert len(rig["jobs"].records(1)) == 1
    no_implementation_approval(rig)


def test_new_failures_stop_after_bounded_repairs(implementation_rig, fake_codex):
    rig = implementation_rig
    command = ValidationCommand(argv=(sys.executable, "-c", "raise SystemExit(1)"))
    request = rig["request"].model_copy(
        update={"validation_plan": ImplementationValidationPlan(commands=(command,))}
    )
    before = rig["repo"].read_artifact(rig["path"]).content_version
    result = rig["executor"](successful_fake(rig, fake_codex)).execute(request)
    assert result.failure_code == F.VALIDATION_FAILED and result.repair_attempts == 2
    assert rig["repo"].read_artifact(rig["path"]).content_version == before
    no_implementation_approval(rig)


@pytest.mark.parametrize("change", ["valid", "bad", "skip"])
def test_existing_pytest_failure_is_warning_but_new_failure_is_blocker(
    implementation_rig, fake_codex, change
):
    rig = implementation_rig
    tests = rig["repo"].root / "tests"
    tests.mkdir(exist_ok=True)
    (tests / "test_baseline.py").write_text(
        'import pytest\nfrom pathlib import Path\ndef test_old_failure():\n    assert False, "existing project problem"\n'
        + f'def test_changed_work():\n    text = Path({rig["path"]!r}).read_text()\n    if text == "skip": pytest.skip("must not omit passing checks")\n    assert "bad" not in text\n'
    )
    fixture_commit(rig["repo"].root)
    head = rig["repo"].snapshot().head_sha
    request = rig["request"].model_copy(
        update={
            "expected_forecasting_head": head,
            "repository_authorization": rig[
                "request"
            ].repository_authorization.model_copy(update={"expected_head": head}),
            "validation_plan": ImplementationValidationPlan(
                commands=(
                    ValidationCommand(
                        argv=(
                            sys.executable,
                            "-m",
                            "pytest",
                            "-q",
                            "tests/test_baseline.py",
                        )
                    ),
                    ValidationCommand(
                        argv=(sys.executable, "-c", 'print("other checks")')
                    ),
                )
            ),
        }
    )
    result = rig["executor"](
        fake_codex(
            writes={rig["path"]: "approved evidence" if change == "valid" else change}
        )
    ).execute(request)
    if change != "valid":
        assert result.failure_code == F.VALIDATION_FAILED and not result.applied
    else:
        assert result.requires_human_review and result.applied, result.failure_message
        assert not result.validation_summary[0].passed
        assert result.validation_summary[0].preexisting_failure
        assert result.validation_summary[1].passed
    no_implementation_approval(rig)


def test_whitespace_check_failure_can_be_repaired(implementation_rig, fake_codex):
    rig = implementation_rig
    executor = rig["executor"](
        fake_codex(writes={rig["path"]: "approved evidence  \n"})
    )
    original = executor.cli.execute
    calls = []

    def execute(path, directory, prompt, **kwargs):
        calls.append(prompt)
        process, report = original(path, directory, prompt, **kwargs)
        if len(calls) == 2:
            (path / rig["path"]).write_text("approved evidence\n")
        return process, report

    executor.cli.execute = execute
    result = executor.execute(rig["request"])
    assert result.requires_human_review and result.repair_attempts == 1
    assert '"diff_check_failed": true' in calls[1]
    no_implementation_approval(rig)
