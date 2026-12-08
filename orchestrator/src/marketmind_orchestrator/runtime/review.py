"""Serialized publication and explicit human review, using Phase 6/7 only."""

import asyncio
import base64
import hashlib
from pathlib import Path
import threading
from uuid import uuid4
from marketmind_orchestrator.agents.outputs import ImplementationHandoffOutput
from marketmind_orchestrator.forecast_repository.schemas import (
    RepositoryWriteAuthorization,
    RepositoryUpdate,
    RepositoryArtifactRef,
)
from marketmind_orchestrator.forecast_repository.writes import protect
from marketmind_orchestrator.model_implementation.schemas import (
    ScopedImplementationRequest,
    ImplementationJobResult,
)
from marketmind_orchestrator.model_implementation.validation import marketmind_validation_plan
from marketmind_orchestrator.workflow.states import QuestionWorkflowState as Q
from .store import session_id
from .snapshots import resolve_research


def review_result(result):
    """Projection only: the immutable raw job record and artifact hashes remain."""
    from marketmind_orchestrator.model_implementation.artifacts import safe_test_identifier

    value = result.model_dump(mode="json")
    for row in value["validation_summary"]:
        row["collected_tests"] = [
            safe_test_identifier(v) for v in row["collected_tests"]
        ]
    return value


def scope_proposal(app, action):
    token = app.store.get(f"handoff:{action.round_number}:{action.question_id}")
    if not token:
        raise ValueError("No current READY handoff")
    snapshot = app.store.load_snapshot(token)
    if snapshot["request"]["action"]["research_version"] != action.research_version:
        raise ValueError("Handoff research version is stale")
    handoff = ImplementationHandoffOutput.model_validate(snapshot["output"])
    context = app.repository.get_question_context(
        action.round_number, action.question_id, allow_dirty=True
    )
    paths = handoff.proposed_paths or (context.research.ref.relative_path,)
    normalized = tuple(app.repository.resolve_path(p, write=True)[0] for p in paths)
    if (
        len(set(normalized)) != len(normalized)
        or context.research.ref.relative_path not in normalized
    ):
        raise ValueError("Scope must include the exact question QMD and unique paths")
    base = f"data/round_{action.round_number:02d}/model_outputs/{action.question_id}/"
    safe = True
    for path in normalized:
        protect(path, direct_write=True)
        safe &= path == context.research.ref.relative_path or path.startswith(base)
    return token, handoff, context, normalized, safe


def scope_status(app, action):
    """Expose whether extra permission is needed; normal question scope is automatic."""
    _, _, context, paths, safe = scope_proposal(app, action)
    permission = app.store.get("scope:" + action.action_id)
    authorized = safe or bool(
        permission
        and permission["head"] == context.snapshot.head_sha
        and tuple(permission["paths"]) == paths
    )
    base = f"data/round_{action.round_number:02d}/model_outputs/{action.question_id}/"
    extra = [
        path
        for path in paths
        if path != context.research.ref.relative_path and not path.startswith(base)
    ]
    return dict(requires_authorization=not authorized, additional_paths=extra)


def authorize_scope(app, action, paths, *, expected_head=None):
    token, handoff, context, proposed, safe = scope_proposal(app, action)
    if expected_head is not None and context.snapshot.head_sha != expected_head:
        raise ValueError("Scope preview repository HEAD is stale")
    if tuple(paths) != proposed:
        raise ValueError("Review the exact current proposed paths before authorizing")
    app.store.put(
        "scope:" + action.action_id,
        dict(paths=list(proposed), head=context.snapshot.head_sha, authorized=True),
    )


async def launch_implementation(app, action, *, explicit_retry=False):
    # Durable reservation spans Codex execution and human review. Other
    # questions remain at their true workflow state while waiting.
    def blocked(message):
        if explicit_retry:
            raise ValueError(message)

    if app.store.get("review_lock"):
        return blocked(
            "Resolve the current publication/review lock before retrying implementation"
        )
    if (
        app.store.get("implementation-attempt:" + action.action_id)
        and not explicit_retry
    ):
        return
    # Technical failure advances the workflow revision and therefore changes
    # the Core action ID. Consult durable job evidence too: replanning another
    # question must not silently turn that new ID into an automatic Codex retry.
    previous = [
        r
        for r in app.executor.jobs.records(action.round_number)
        if r.question_id == action.question_id
        and r.research_version == action.research_version
    ]
    if (
        previous
        and previous[-1].finished
        and previous[-1].failure_code
        and not explicit_retry
    ):
        return
    try:
        token, handoff, context, paths, safe = scope_proposal(app, action)
        head = app.repository.require_authoritative_state().head_sha
        permission = app.store.get("scope:" + action.action_id)
        if not safe and (
            not permission
            or permission["head"] != head
            or tuple(permission["paths"]) != paths
        ):
            return blocked(
                "Review and authorize the exact implementation scope before retrying"
            )
        resolve_research(
            app, action.research_version, action.round_number, action.question_id
        )
        handoff_origin = None
        if handoff.forecasting_repo_head not in (None, head):
            if not explicit_retry:
                return
            from marketmind_orchestrator.monitoring.compatibility import (
                require_benign_monitoring,
            )

            research = app.store.load_snapshot(action.research_version)
            try:
                require_benign_monitoring(
                    app,
                    action.round_number,
                    expected_head=handoff.forecasting_repo_head,
                    question_id=action.question_id,
                    refs=research["refs"],
                )
            except Exception as error:
                raise ValueError(
                    "A fresh handoff is required: repository changes could not be verified as monitoring-only"
                ) from error
            handoff_origin = dict(
                reference=token, repository_head=handoff.forecasting_repo_head
            )
            # Keep the original immutable handoff and approved specification.
            # Only execution provenance moves to the proven compatible HEAD.
            handoff = ImplementationHandoffOutput.model_validate(
                handoff.model_dump(mode="json") | {"forecasting_repo_head": head}
            )
        from .cycle import get as cycle_state, candidate_path

        cycle = cycle_state(app, action.round_number)
        if cycle and cycle.get("implementation_authorization"):
            if not safe:
                raise ValueError(
                    "Automatic implementation cannot expand question-owned scope"
                )
            permission = app.store.load_snapshot(cycle["implementation_authorization"])
            if (
                permission["research_versions"].get(action.question_id)
                != action.research_version
            ):
                raise ValueError("Research is outside the authorized exact package")
            candidate_file = candidate_path(action.round_number, action.question_id)
            paths = tuple(dict.fromkeys((*paths, candidate_file)))
            revision = app.store.get(
                f"cycle-revision:{action.round_number}:{action.question_id}"
            )
            instruction = (
                "\nCreate "
                + candidate_file
                + " as strict JSON with schema_version=1, question_id, "
                "research_version="
                + action.research_version
                + ", answer as a finite decimal string, unit exactly matching the question, "
                "confidence as a decimal string or null, p_bullseye/p_partial_only/p_miss summing to one, and evidence_notes. "
                "Derive it only from approved research and actual executed outputs. Never invent a value to finish; "
                "report missing evidence instead. Do not write forecasts.csv, stakes, histories, results or submissions."
            )
            if (
                revision
                and revision["delegation"] == cycle["implementation_authorization"]
            ):
                instruction += (
                    "\nExact supervisor code revision: " + revision["instruction"]
                )
            handoff = handoff.model_copy(
                update={
                    "implementation_spec": handoff.implementation_spec + instruction
                }
            )
            safe = True
        authorization = RepositoryWriteAuthorization(
            authorization_id="app:" + action.action_id,
            expected_head=head,
            allowed_paths=paths,
            expected_branch=app.settings.forecast_branch,
            reason="Approved research implementation within deterministic question scope"
            if safe
            else "Participant explicitly authorized exact implementation scope",
            allow_create=True,
            allow_modify=True,
        )
        request = ScopedImplementationRequest(
            action=action,
            expected_forecasting_head=head,
            research_version=action.research_version,
            handoff=handoff,
            handoff_reference=token,
            specification_version="sha256:"
            + hashlib.sha256(handoff.implementation_spec.encode()).hexdigest(),
            repository_authorization=authorization,
            implementation_manifest_paths=paths,
            validation_plan=marketmind_validation_plan(
                app.settings.forecast_python
                or app.settings.app_root / ".venv/bin/python",
                action.round_number,
                required_artifact_paths=paths,
            ),
        )
        baseline = {}
        for path in paths:
            ref = app.repository.read_artifact(path)
            _, target = app.repository.resolve_path(path)
            baseline[path] = dict(
                ref=ref.model_dump(mode="json"),
                bytes=base64.b64encode(target.read_bytes()).decode()
                if ref.exists
                else None,
            )
        app.repository.validate_artifact_versions(
            [RepositoryArtifactRef.model_validate(b["ref"]) for b in baseline.values()],
            expected_head=head,
        )
        if explicit_retry:
            from marketmind_orchestrator.model_implementation.errors import JobConflictError

            try:
                app.executor.jobs.get(action.action_id)
            except JobConflictError:
                pass
            else:
                app.executor.jobs.retry_preflight(action.action_id)
        if handoff_origin:
            reference = app.store.snapshot(
                "handoff-execution",
                action.round_number,
                action.question_id,
                dict(
                    original_handoff=handoff_origin,
                    repository_head=head,
                    research_version=action.research_version,
                    output=handoff.model_dump(mode="json"),
                    compatibility="Verified monitoring-only changes; approved analysis and specification unchanged",
                ),
            )
            request = request.model_copy(update={"handoff_reference": reference})
        key = app.store.snapshot(
            "baseline", action.round_number, action.question_id, baseline
        )
        lock = dict(
            round_number=action.round_number,
            question_id=action.question_id,
            action_id=action.action_id,
            phase="RUNNING",
            baseline=key,
            request=request.model_dump(mode="json"),
        )
        app.store.put("review_lock", lock)
        app.store.put("implementation-attempt:" + action.action_id, True)
    except (ValueError, OSError) as error:
        if explicit_retry:
            raise ValueError(f"Implementation retry blocked: {error}") from error
        return
    except Exception as error:
        if explicit_retry:
            from marketmind_orchestrator.errors import MarketMindError

            if isinstance(error, MarketMindError):
                raise ValueError(f"Implementation retry blocked: {error}") from error
            raise ValueError(
                "Implementation retry preflight failed. Inspect repository state and saved implementation evidence before retrying."
            ) from error
        # Repository preconditions are presented by dashboard; never launch
        # against dirty/stale state merely to produce a failure record.
        return

    async def job():
        cancellation = threading.Event()

        def progress(stage, text):
            app.store.append(
                session_id(action.round_number, action.question_id),
                "implementation-stage:" + action.action_id + ":" + stage,
                {
                    "role": "developer",
                    "actor": "CODEX_HANDOFF_AGENT",
                    "provenance": {"action_id": action.action_id},
                    "content": text,
                },
            )

        worker = asyncio.create_task(
            asyncio.to_thread(
                app.executor.execute,
                request,
                cancellation=cancellation,
                on_progress=progress,
            )
        )
        try:
            result = await asyncio.shield(worker)
        except asyncio.CancelledError:
            cancellation.set()
            # Keep the lease held until the scoped worker has actually stopped.
            result = await worker
        except Exception:
            app.store.put("review_lock", lock | {"phase": "INTERVENTION_REQUIRED"})
            return
        app.store.put("implementation:" + action.action_id, review_result(result))
        if result.requires_human_review:
            app.store.put(
                "review_lock",
                lock | {"phase": "AWAITING_REVIEW", "result": review_result(result)},
            )
            app.store.append(
                session_id(action.round_number, action.question_id),
                "implementation:" + result.job_id,
                {
                    "role": "developer",
                    "actor": "CODEX_HANDOFF_AGENT",
                    "provenance": {
                        "action_id": action.action_id,
                        "job_id": result.job_id,
                    },
                    "content": "Implementation finished. "
                    + (result.codex_report.summary if result.codex_report else "")
                    + f"\nChecks passed: {sum(v.passed for v in result.validation_summary)} of {len(result.validation_summary)}. "
                    f"Existing failed checks: {sum(v.preexisting_failure for v in result.validation_summary)}. "
                    f"Repair attempts: {result.repair_attempts}.\n"
                    + (
                        "\n".join(
                            "• " + issue
                            for issue in (
                                *result.codex_report.unresolved_issues,
                                *result.codex_report.limitations,
                            )
                        )
                        if result.codex_report
                        else ""
                    )
                    + "\nReview the result when ready. Research approval remains saved; implementation approval is still yours.",
                },
            )
        elif (
            not result.applied
            and result.finished
            and result.status not in {"INTERVENTION_REQUIRED", "PUBLICATION_FAILED"}
        ):
            app.store.put("review_lock", None)
            progress(
                "stopped",
                "Implementation stopped: "
                + (result.failure_message or str(result.status))
                + "\nYour approved research is saved. No implementation was applied.",
            )
        else:
            app.store.put(
                "review_lock",
                lock
                | {"phase": "INTERVENTION_REQUIRED", "result": review_result(result)},
            )

    task_id = "implementation:" + action.action_id
    app.tasks[task_id] = asyncio.create_task(job())


def checked_review(app, number, qid, revision, implementation_version):
    lock = app.store.get("review_lock")
    if not lock or (lock["round_number"], lock["question_id"], lock["phase"]) != (
        number,
        qid,
        "AWAITING_REVIEW",
    ):
        raise ValueError("This question does not own an implementation awaiting review")
    q = app.workflow.get_question(number, qid)
    result = ImplementationJobResult.model_validate(lock["result"])
    if (
        q.state != Q.AWAITING_IMPLEMENTATION_REVIEW
        or q.revision != revision
        or q.current_implementation_version != implementation_version
        or implementation_version != result.implementation_version
    ):
        raise ValueError("Implementation review is stale")
    request = ScopedImplementationRequest.model_validate(lock["request"])
    if app.repository.snapshot().head_sha != request.expected_forecasting_head:
        # A commit from a previous interrupted approval can be resumed only
        # when the recorded exact commit matches, not arbitrary external HEAD.
        commit = lock.get("approved_commit")
        if not commit or app.repository.snapshot().head_sha != commit:
            raise ValueError("Repository HEAD changed; intervention is required")
    manifest = app.repository.artifact_manifest(request.implementation_manifest_paths)
    if manifest.token != result.implementation_version:
        raise ValueError("Implementation artifacts changed; intervention is required")
    baseline = app.store.load_snapshot(lock["baseline"])
    changed = set(result.actual_changed_paths)
    for path in set(baseline) - changed:
        ref = app.repository.read_artifact(path)
        if (
            ref.content_sha256 != baseline[path]["ref"]["content_sha256"]
            or ref.exists != baseline[path]["ref"]["exists"]
        ):
            raise ValueError("Untouched authorized artifact changed")
    actual = set(app.repository.snapshot().changed_paths)
    if actual != (changed if not lock.get("approved_commit") else set()):
        raise ValueError("Repository contains unreviewed external changes")
    return lock, q, request, result


async def approve_implementation(
    app, number, qid, *, revision, token, event_id, push=False, delegated_review=None
):
    async with app.control_lock:
        lock, q, request, result = checked_review(app, number, qid, revision, token)
        if delegated_review is not None:
            from .cycle import check_delegated_review

            check_delegated_review(app, number, qid, token, delegated_review)
            if push:
                raise ValueError("Delegated implementation never authorizes push")
        commit = lock.get("approved_commit")
        if not commit and result.actual_changed_paths:
            authorization = request.repository_authorization.model_copy(
                update={"allow_commit": True}
            )
            # Explicit UI approval grants only the existing exact scope.
            app.store.put("review_lock", lock | {"phase": "COMMITTING"})
            try:
                commit = app.repository.commit_authorized_changes(
                    authorization,
                    f"feat: implement round {number} {qid} approved research",
                ).head_sha
            except Exception:
                # A failed commit may leave an index or have actually committed;
                # stop for inspection rather than replaying publication.
                app.store.put("review_lock", lock | {"phase": "INTERVENTION_REQUIRED"})
                raise
            lock = lock | {"approved_commit": commit, "phase": "AWAITING_REVIEW"}
            app.store.put("review_lock", lock)
        if push:
            authorization = request.repository_authorization.model_copy(
                update={
                    "allow_push": True,
                    "expected_head": commit or request.expected_forecasting_head,
                }
            )
            try:
                app.repository.push_authorized_head(authorization)
            except Exception:
                app.store.put("review_lock", lock | {"sync_error": True})
                raise ValueError(
                    "Push failed. Local commit is preserved; retry approval or inspect synchronization."
                ) from None
        if (
            app.repository.artifact_manifest(
                request.implementation_manifest_paths
            ).token
            != token
        ):
            raise ValueError("Implementation changed after publication")
        if delegated_review is None:
            app.workflow.approve_implementation(
                number, qid, token, event_id=event_id, expected_revision=q.revision
            )
        else:
            app.workflow.approve_implementation_by_supervisor(
                number,
                qid,
                token,
                delegation=delegated_review,
                event_id=event_id,
                expected_revision=q.revision,
            )
        app.store.put("review_lock", None)
    await app.dispatch(number)


async def reject_implementation(
    app, number, qid, *, revision, token, reason, event_id, reopen=False
):
    async with app.control_lock:
        lock, q, request, result = checked_review(app, number, qid, revision, token)
        if lock.get("approved_commit"):
            raise ValueError(
                "Committed evidence requires a new reviewed change; it cannot be silently discarded"
            )
        baseline = app.store.load_snapshot(lock["baseline"])
        updates = []
        for path in result.actual_changed_paths:
            original = baseline[path]["bytes"]
            applied = {
                ref.relative_path: ref for ref in result.implementation_manifest.entries
            }
            updates.append(
                RepositoryUpdate(
                    path=path,
                    new_bytes=base64.b64decode(original)
                    if original is not None
                    else None,
                    expected_content_version=applied[path].content_version,
                )
            )
        restoration = request.repository_authorization.model_copy(
            update={"allow_delete": True, "allow_create": True}
        )
        app.store.put("review_lock", lock | {"phase": "RESTORING"})
        try:
            if updates:
                app.repository.apply_authorized_writes(restoration, updates)
            app.repository.require_authoritative_state(
                expected_head=request.expected_forecasting_head
            )
        except Exception:
            app.store.put("review_lock", lock | {"phase": "INTERVENTION_REQUIRED"})
            raise
        if reopen:
            app.workflow.invalidate_research(
                number, qid, reason, event_id=event_id, expected_revision=q.revision
            )
        else:
            q = app.workflow.request_implementation_revision(
                number,
                qid,
                reason,
                event_id=event_id + ":revision",
                expected_revision=q.revision,
            )
            app.workflow.prepare_implementation_revision(
                number, qid, event_id=event_id + ":ready", expected_revision=q.revision
            )
        app.store.put("review_lock", None)
    await app.dispatch(number)


async def retry_implementation(app, number, qid):
    # Serialize eligibility checks and reservation, including concurrent clicks.
    async with app.dispatch_lock:
        if app.store.get("review_lock"):
            raise ValueError(
                "Resolve the current publication/review lock before retrying implementation"
            )
        action = next(
            (
                a
                for a in app.core.get_plan(number).actions
                if a.question_id == qid and a.action_kind.value == "RUN_IMPLEMENTATION"
            ),
            None,
        )
        if action is None:
            raise ValueError(
                "Question is not ready for implementation; refresh and inspect its current workflow state"
            )
        await launch_implementation(app, action, explicit_retry=True)


async def recover_implementation(app):
    """Explicit recovery after a dead owner; never automatic publication replay."""
    lock = app.store.get("review_lock")
    if not lock or lock["phase"] in {"AWAITING_REVIEW", "COMMITTING", "RESTORING"}:
        raise ValueError(
            "No recoverable interrupted execution. Publication uncertainty requires repository inspection."
        )
    task = app.tasks.get("implementation:" + lock["action_id"])
    if task and not task.done():
        raise ValueError("Implementation is still running")
    from marketmind_orchestrator.model_implementation.errors import JobConflictError

    try:
        record = app.executor.jobs.get(lock["action_id"])
    except JobConflictError:
        # Crash before Phase 7 reservation: only clear when baseline/HEAD and
        # public RUN_IMPLEMENTATION action remain current and unchanged.
        request = ScopedImplementationRequest.model_validate(lock["request"])
        app.repository.require_authoritative_state(
            expected_head=request.expected_forecasting_head
        )
        if request.action not in app.core.get_plan(lock["round_number"]).actions:
            raise ValueError("Interrupted dispatch no longer matches workflow")
        app.store.put("review_lock", None)
        app.store.put("implementation-attempt:" + lock["action_id"], None)
        return
    if not record.finished:
        await asyncio.to_thread(app.executor.recover_interrupted)
        record = app.executor.jobs.get(lock["action_id"])
    if (
        record.requires_human_review
        and record.implementation_version
        and record.finished
        and record.status.value
        in {"APPLIED", "COMMITTED", "PUSHED", "NO_CHANGES_NEEDED"}
    ):
        app.store.put(
            "review_lock",
            lock | {"phase": "AWAITING_REVIEW", "result": review_result(record)},
        )
    elif not record.applied and record.status.value == "INTERRUPTED":
        app.repository.require_authoritative_state()
        app.store.put("review_lock", None)
    else:
        app.store.put(
            "review_lock",
            lock | {"phase": "INTERVENTION_REQUIRED", "result": review_result(record)},
        )
