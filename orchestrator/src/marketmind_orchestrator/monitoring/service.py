"""One local/remote evidence pipeline, with deferred plan review and Git first."""

import asyncio
from datetime import timedelta
import fcntl
import hashlib
import json
from pathlib import Path
from uuid import uuid4
from .models import (
    MonitoringAssessment,
    MonitoringEvidenceEvent,
    MonitoringRun,
    MonitoringSchedule,
    clock,
    utc,
)
from .configuration import load_configuration, generate_schedules
from .storage import MonitoringStore
from .collectors import CollectorRegistry
from .repository import history, read_state, persist, assessment_records
from marketmind_orchestrator.agents.common import AgentRole
from marketmind_orchestrator.auth.plan_usage import PlanFailure, FailureKind
from marketmind_orchestrator.model_implementation.artifacts import (
    write_json,
    private_directory,
)
from marketmind_orchestrator.runtime.store import canonical, version


class MonitoringDeferred(RuntimeError):
    pass


class MonitoringService:
    def __init__(
        self,
        repo,
        store,
        runtime,
        gate,
        *,
        app=None,
        collector=None,
        deployment="LOCAL",
        worker_mode=False,
    ):
        self.repo, self.store, self.runtime, self.gate, self.app = (
            repo,
            store,
            runtime,
            gate,
            app,
        )
        self.collector = collector or CollectorRegistry(repo)
        self.deployment, self.worker_mode = deployment, worker_mode
        self.owner = str(uuid4())
        self.task = None

    def config(self, number):
        return load_configuration(self.repo, number)

    def preview(self, number):
        config = self.config(number)
        schedules = generate_schedules(config, number)
        warnings = [
            q + " needs researched sources/queries"
            for q, c in config["questions"].items()
            if not c["ready"] or not (c["sources"] or c["topics"])
        ]
        return dict(
            config_version=config["version"],
            schedules=[s.model_dump(mode="json") for s in schedules],
            warnings=warnings,
            catalysts=[e.model_dump(mode="json") for e in config["catalysts"]],
            ownership=config["runtime"].get("ownership", "LOCAL"),
        )

    def activate(self, number, expected_version):
        config = self.config(number)
        if config["version"] != expected_version:
            raise ValueError("Monitoring preview is stale")
        self.store.install(number, generate_schedules(config, number), activate=True)
        rounds = self.store.get("monitoring_rounds") or []
        self.store.put("monitoring_rounds", sorted(set(rounds + [number])))
        self.store.put(f"config:{number}", config["version"])
        self.store.put(f"config_changed:{number}", False)

    def pause(self, number):
        self.store.install(number, self.store.schedules(number), activate=False)

    def manual(self, number, qid=None, *, event_id, prelock=False):
        config = self.config(number)
        targets = [qid] if qid else list(config["questions"])
        if set(targets) - set(config["questions"]):
            raise ValueError("Unknown monitoring question")
        # Caller event identity fixes the occurrence timestamp on first delivery.
        key = "manual:" + str(number) + ":" + event_id
        when = self.store.put_if_absent(key, clock().isoformat())
        ids = []
        for target in targets:
            plan = bool(config["questions"][target]["topics"])
            policy = config["watch"].get("scan_policy", {}).get("regular", {})
            lookback = int(policy.get("lookback_hours", 48) * 3600) if plan else None
            s = MonitoringSchedule(
                schedule_id=version("manual-schedule-v1", [number, target, prelock]),
                round_number=number,
                question_id=target,
                schedule_kind="PRELOCK_RECONCILIATION"
                if prelock
                else "STRUCTURED_POLL",
                next_due_at=utc(when),
                lookback_seconds=lookback,
                requires_plan_inference=plan,
                config_version=config["version"],
            )
            ids.append(self.store.enqueue(s, utc(when), manual_id=event_id))
        return ids

    def baseline(self, number, qid):
        captured = clock().isoformat()
        context = self.repo.get_question_context(number, qid, allow_dirty=True)
        result = dict(
            captured_at=captured,
            research_artifact_version=context.research.ref.content_version,
            repository_head=context.snapshot.head_sha,
            research_version=None,
            implementation_version=None,
        )
        if self.app:
            q = self.app.workflow.get_question(number, qid)
            result.update(
                research_version=q.current_research_version,
                implementation_version=q.current_implementation_version,
            )
        return result

    async def tick(self):
        self.store.put(
            "worker_activity", dict(at=clock().isoformat(), mode=self.deployment)
        )
        for number in self.store.get("monitoring_rounds") or []:
            config = self.config(number)
            if config["version"] != self.store.get(f"config:{number}"):
                # New/changed source plans require a new explicit preview, even
                # on a running installation. Lifecycle stop still applies below.
                self.store.install(
                    number, generate_schedules(config, number), activate=False
                )
                self.store.put(f"config_changed:{number}", True)
        # Ownership is per repository round, not just per process.
        eligible = {
            s.schedule_id
            for s in self.store.schedules()
            if self.config(s.round_number)["runtime"].get("ownership", "LOCAL")
            == self.deployment
        }
        self.store.due(eligible=eligible)
        groups = {}
        for job in self.store.jobs():
            if job["status"] not in {"PENDING", "RUNNING"}:
                continue
            schedule = MonitoringSchedule.model_validate(job["data"]["schedule"])
            config = self.config(job["round_number"])
            manual = schedule.schedule_id.startswith("manual-schedule-v1:")
            if (
                not manual
                and config["runtime"].get("ownership", "LOCAL") != self.deployment
            ):
                continue
            groups.setdefault((job["round_number"], job["question_id"]), []).append(job)
        for candidates in groups.values():
            # A pre-lock/deep scan subsumes overlapping recent/structured work.
            # Already-running work retains its exact persisted occurrence.
            candidates.sort(
                key=lambda j: (
                    j["status"] != "RUNNING",
                    j["data"]["schedule"]["priority"],
                    -(j["data"]["schedule"].get("lookback_seconds") or 0),
                )
            )
            job = candidates[0]
            claim = self.store.claim(job["id"], owner=self.owner)
            if claim:
                schedule = MonitoringSchedule.model_validate(claim["data"]["schedule"])
                if job["status"] == "PENDING":
                    schedule.requires_plan_inference = any(
                        c["data"]["schedule"]["requires_plan_inference"]
                        for c in candidates
                    )
                    schedule.lookback_seconds = max(
                        (
                            c["data"]["schedule"].get("lookback_seconds") or 1
                            for c in candidates
                        ),
                        default=1,
                    )
                    claim = self.store.coalesce(claim, candidates, schedule)
                await self.execute(claim)
        await self.flush()
        if self.app:
            await ingest_updates(self.app, self)

    async def daemon(self, *, interval=5):
        try:
            while True:
                try:
                    await self.tick()
                    self.store.put("worker_error", None)
                except Exception:
                    self.store.put(
                        "worker_error",
                        "Monitoring cycle failed; saved jobs need inspection",
                    )
                await asyncio.sleep(interval)
        finally:
            self.store.put("worker_stopped_at", clock().isoformat())

    def spool_path(self, identity):
        return (
            self.store.root
            / "payloads"
            / (hashlib.sha256(identity.encode()).hexdigest() + ".json")
        )

    def save_bundle(self, identity, bundle):
        safe = {k: v for k, v in bundle.items() if not k.startswith("_")}
        path = self.spool_path(identity)
        private_directory(path.parent)
        write_json(path.parent, path.name, safe)

    async def keep_alive(self, job):
        while True:
            await asyncio.sleep(20)
            self.store.heartbeat(job["id"], job["owner"])

    async def execute(self, job):
        heartbeat = asyncio.create_task(self.keep_alive(job))
        try:
            await self._execute(job)
        except asyncio.CancelledError:
            # Leave lease + staged evidence for recovery. Partial AI output is
            # never an assessment; expired claims retry with stable event IDs.
            raise
        except Exception:
            self.store.finish_job(
                job["id"],
                job["owner"],
                "FAILED",
                error="MONITORING_INCOMPLETE: worker failure; explicit retry required",
            )
        finally:
            heartbeat.cancel()
            await asyncio.gather(heartbeat, return_exceptions=True)

    async def _execute(self, job):
        number, qid = job["round_number"], job["question_id"]
        s = MonitoringSchedule.model_validate(job["data"]["schedule"])
        config = self.config(number)
        qconfig = config["questions"][qid]
        started = clock()
        resolved = config["runtime"].get("round_status") in {
            "locked",
            "resolved",
        } or qid in config["runtime"].get("resolved_questions", [])
        if (
            resolved
            or config["runtime"].get("lock_at")
            and started >= utc(config["runtime"]["lock_at"])
        ):
            self.store.finish_job(job["id"], job["owner"], "SKIPPED_LOCKED")
            return
        if s.config_version != config["version"]:
            self.store.finish_job(job["id"], job["owner"], "STALE_CONFIG")
            return
        if (
            self.deployment == "REMOTE"
            and config["runtime"].get("publication") == "APPLY_COMMIT_AND_PUSH"
        ):
            try:
                self.sync()
            except Exception:
                self.store.finish_job(
                    job["id"],
                    job["owner"],
                    "PENDING_REPOSITORY_SYNC",
                    error="Safe fast-forward blocked",
                )
                return
        staged = self.spool_path(job["id"])
        if staged.exists():
            bundle = json.loads(staged.read_text())
            # Evidence staged before an interrupted stream is reused exactly.
            if bundle.get("run"):
                await self.publish(job, bundle, config)
                return
        else:
            baseline = self.baseline(number, qid)
            state = read_state(self.repo, number)
            events = []
            observations = {}
            attempted = []
            succeeded = []
            failed = []
            gaps = []
            if not qconfig["ready"] or not (qconfig["sources"] or qconfig["topics"]):
                gaps.append("Question monitoring sources/queries need research")
            # Current sources are shared by deterministic/web/catalyst/pre-lock
            # checks; one due operation can assess its new evidence and web scan.
            for source in qconfig["sources"]:
                if not source.enabled:
                    if source.critical:
                        gaps.append(source.source_id + ": disabled critical source")
                    continue
                attempted.append(source.source_id)
                previous = state["source_versions"].get(source.source_id, {})
                observation = await self.collector.collect(source, previous)
                old = dict(previous)
                old["last_checked_at"] = observation.checked_at.isoformat()
                if observation.status_code is not None or not observation.success:
                    old["checked_at"] = observation.checked_at.isoformat()
                if observation.success:
                    succeeded.append(source.source_id)
                    old.update(
                        value=observation.value,
                        fingerprint=observation.fingerprint,
                        etag=observation.etag,
                        last_modified=observation.last_modified,
                        published_at=observation.published_at.isoformat()
                        if observation.published_at
                        else None,
                        failures=0,
                    )
                    old.pop("next_allowed_at", None)
                    if not observation.unchanged:
                        event = MonitoringEvidenceEvent(
                            event_id="evidence-v1:" + observation.fingerprint,
                            discovered_at=observation.checked_at,
                            published_at=observation.published_at,
                            question_ids=[qid],
                            source_type=source.source_type,
                            source_name=source.source_id,
                            source_ref=source.url or source.path,
                            headline="Observed change: " + source.source_id,
                            summary=canonical(observation.value)[:6000],
                            old_value=previous.get("value"),
                            new_value=observation.value,
                            information_fingerprint=observation.fingerprint,
                            status_reason="New deterministic observation; materiality awaits review",
                            notes=dict(
                                raw_fingerprint=observation.raw_fingerprint,
                                authoritative=source.authoritative,
                                materiality_cue=source.materiality_cue,
                            ),
                        )
                        known = {
                            e["information_fingerprint"]
                            for e in history(self.repo, number)["events.jsonl"]
                        }
                        if event.information_fingerprint not in known:
                            events.append(event.model_dump(mode="json"))
                else:
                    failed.append(source.source_id)
                    old["failures"] = old.get("failures", 0) + 1
                    old["next_allowed_at"] = (
                        clock()
                        + timedelta(seconds=observation.retry_after_seconds or 60)
                    ).isoformat()
                    gaps.append(source.source_id + ": " + observation.error)
                observations[source.source_id] = old
            if any(p["question_id"] == qid for p in self.store.pending(number)):
                gaps.append("Earlier AI evidence review is pending")
            prior = state["source_versions"].get("web:" + qid, {}).get("cutoff")
            web = s.requires_plan_inference and bool(qconfig["topics"])
            if s.schedule_kind == "PRELOCK_RECONCILIATION":
                begin = (
                    utc(config["runtime"]["active_period_start"])
                    if config["runtime"].get("active_period_start")
                    else started
                )
                if not config["runtime"].get("active_period_start"):
                    gaps.append("Pre-lock active_period_start is unknown")
            else:
                begin = started - timedelta(seconds=s.lookback_seconds or 1)
                if prior:
                    begin = min(begin, utc(prior))
            bundle = dict(
                number=number,
                qid=qid,
                events=events,
                sources=observations,
                baseline=baseline,
                started_at=started.isoformat(),
                cutoff=clock().isoformat(),
                window_start=begin.isoformat(),
                attempted=attempted,
                succeeded=succeeded,
                failed=failed,
                gaps=gaps,
                web=web,
                schedule=s.model_dump(mode="json"),
                scheduled_for=job["data"]["scheduled_for"],
            )
            self.save_bundle(job["id"], bundle)
        await self.complete_bundle(job, bundle, config)

    async def interpret(self, number, qid, bundle, config):
        self.gate.check()
        lock = None
        capacity = (self.store.root / "inference.lock").open("a+")
        try:
            fcntl.flock(capacity.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            capacity.close()
            raise MonitoringDeferred("DEFERRED_LOCAL_THROTTLE") from None
        # Standalone local worker can collect beside the app, but may not race
        # its rotating OAuth session. The app drains plan work while it owns auth.
        if self.worker_mode:
            lock = (self.runtime.oauth.store.root / "app.lock").open("a+")
            try:
                fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                lock.close()
                capacity.close()
                raise MonitoringDeferred("DEFERRED_AUTH_OWNER_BUSY") from None
        try:
            context = self.repo.get_question_context(number, qid, allow_dirty=True)
            payload = dict(
                tool_context=context.model_dump(mode="json"),
                monitoring=dict(
                    question_id=qid,
                    round_number=number,
                    baseline=bundle["baseline"],
                    information_cutoff=bundle["cutoff"],
                    window_start=bundle["window_start"],
                    search_topics=config["questions"][qid]["topics"]
                    if bundle["web"]
                    else [],
                    catalysts=[
                        e.model_dump(mode="json")
                        for e in config["catalysts"]
                        if qid in e.question_ids
                    ],
                    events=bundle["events"],
                    coverage_gaps=bundle["gaps"],
                    materiality_rules=config["questions"][qid]["raw"].get(
                        "materiality_rules", []
                    ),
                ),
            )
            result = await self.runtime.run(
                AgentRole.QUESTION_RESEARCH,
                number=number,
                target=qid,
                payload=payload,
                monitoring=True,
            )
            assessment = MonitoringAssessment.model_validate(result["output"])
            if (
                assessment.round_number != number
                or assessment.question_id != qid
                or assessment.information_cutoff != utc(bundle["cutoff"])
            ):
                raise ValueError("Monitoring assessment target/cutoff mismatch")
            if set(assessment.evidence_event_ids) != {
                e["event_id"] for e in bundle["events"]
            } or len(set(assessment.evidence_event_ids)) != len(
                assessment.evidence_event_ids
            ):
                raise ValueError("Unknown monitoring event reference")
            # Hosted search prose alone cannot invent provenance. Require each
            # claimed URL in actual SDK citation annotations or tool output.
            annotations = []

            def collect(value):
                if isinstance(value, dict):
                    if value.get("type") == "url_citation" and value.get("url"):
                        annotations.append(value["url"])
                    for v in value.values():
                        collect(v)
                elif isinstance(value, list):
                    for v in value:
                        collect(v)

            collect(result["items"])
            known_urls = set(annotations) | {e["source_ref"] for e in bundle["events"]}
            if any(ref.url not in known_urls for ref in assessment.source_references):
                raise ValueError("Unverified monitoring citation")
            return assessment, annotations
        finally:
            if lock:
                lock.close()
            capacity.close()

    async def complete_bundle(self, job, bundle, config):
        number, qid = bundle["number"], bundle["qid"]
        assessment = None
        deferred = None
        annotations = []
        needs_ai = bool(bundle["events"] or bundle["web"])
        if bundle.get("assessment_result"):
            assessment = MonitoringAssessment.model_validate(
                bundle["assessment_result"]
            )
            annotations = bundle.get("annotations", [])
        elif needs_ai:
            try:
                assessment, annotations = await self.interpret(
                    number, qid, bundle, config
                )
                bundle["assessment_result"] = assessment.model_dump(mode="json")
                bundle["annotations"] = annotations
                self.save_bundle(job["id"], bundle)
            except MonitoringDeferred as failure:
                deferred = str(failure)
                bundle["gaps"].append(deferred)
            except PlanFailure as failure:
                self.gate.fail(failure)
                deferred = (
                    "DEFERRED_USAGE_LIMIT"
                    if failure.kind == FailureKind.USAGE_LIMIT_REACHED
                    else "DEFERRED_" + failure.kind.value
                )
                bundle["gaps"].append(deferred)
            except (ValueError, TypeError):
                deferred = "DEFERRED_INVALID_ASSESSMENT"
                bundle["gaps"].append(deferred)
        gaps = list(bundle["gaps"])
        if assessment:
            gaps += assessment.unresolved_monitoring_gaps
        status = (
            "MONITORING_INCOMPLETE"
            if gaps
            else assessment.status
            if assessment
            else "CLEAR"
        )
        if needs_ai and not assessment and not bundle.get("retry_batch_id"):
            self.store.queue(
                dict(
                    round_number=number,
                    question_id=qid,
                    event_ids=[e["event_id"] for e in bundle["events"]],
                    cutoff=bundle["cutoff"],
                    originating_run=job["id"],
                    reason=deferred or "PENDING",
                    baseline=bundle["baseline"],
                )
            )
        if assessment:
            known = {
                e["information_fingerprint"]
                for e in history(self.repo, number)["events.jsonl"]
            }
            for ref in assessment.source_references:
                fingerprint = hashlib.sha256(
                    canonical(ref.model_dump(mode="json")).encode()
                ).hexdigest()
                if fingerprint in known or any(
                    e["information_fingerprint"] == fingerprint
                    for e in bundle["events"]
                ):
                    continue
                event = MonitoringEvidenceEvent(
                    event_id="evidence-v1:" + fingerprint,
                    discovered_at=utc(bundle["cutoff"]),
                    published_at=ref.published_at,
                    question_ids=[qid],
                    source_type="web_search",
                    source_name="ChatGPT-plan web search",
                    source_ref=ref.url,
                    headline=ref.title,
                    summary=ref.summary,
                    information_fingerprint=fingerprint,
                    status_reason="Verified SDK citation; monitoring interpretation is separate",
                    notes=dict(citation=ref.citation),
                )
                bundle["events"].append(event.model_dump(mode="json"))
        if assessment and assessment.status == "NEW_NO_UPDATE_REQUIRED":
            for original in list(bundle["events"]):
                reviewed = dict(
                    original,
                    status="reviewed_not_material",
                    status_reason=assessment.why_it_matters
                    or "Explicitly reviewed as not material",
                    event_id=version(
                        "evidence-review-v1",
                        [original["event_id"], assessment.assessment_id],
                    ),
                    notes=dict(original["notes"], review_of=original["event_id"]),
                    model_run_ref=assessment.assessment_id,
                )
                bundle["events"].append(reviewed)
        if assessment and not gaps and bundle["web"]:
            bundle["sources"]["web:" + qid] = dict(
                checked_at=bundle["cutoff"], cutoff=bundle["cutoff"]
            )
        wrapped = None
        if assessment:
            wrapped = dict(
                id=assessment.assessment_id,
                assessment=assessment.model_dump(mode="json"),
                baseline=bundle["baseline"],
                annotations=annotations,
                run_id=job["id"],
                coverage_complete=not gaps,
                evidence_event_ids=[
                    e["event_id"] for e in bundle["events"] if e["status"] == "new"
                ],
            )
        attempted = list(bundle["attempted"])
        succeeded = list(bundle["succeeded"])
        failed = list(bundle["failed"])
        if bundle["web"]:
            attempted.append("web:" + qid)
            (succeeded if assessment and not deferred else failed).append("web:" + qid)
        complete = status != "MONITORING_INCOMPLETE"
        run_type = {
            "RECENT_WEB_SCAN": "regular_48h",
            "DEEP_WEB_SWEEP": "deep_7d",
            "PRELOCK_RECONCILIATION": "final_reconciliation",
            "CATALYST_CHECK": "catalyst",
        }.get(bundle["schedule"]["schedule_kind"], "manual")
        run = MonitoringRun(
            run_id=job["id"],
            scheduled_for=utc(bundle["scheduled_for"]),
            started_at=utc(bundle["started_at"]),
            completed_at=clock(),
            run_type=run_type,
            time_window=dict(
                start=utc(bundle["window_start"]), end=utc(bundle["cutoff"])
            ),
            targeted_questions=[qid],
            completed_questions=[qid] if complete else [],
            attempted_sources=attempted,
            succeeded_sources=succeeded,
            failed_sources=failed,
            status="success"
            if complete and attempted
            else "partial"
            if succeeded
            else "failed",
            notes=dict(
                monitoring_status=status,
                gaps=gaps,
                assessment=wrapped,
                plan_usage_state=self.plan_state(),
                schedule_id=bundle["schedule"]["schedule_id"],
                coalesced_job_ids=job["data"].get("coalesced_job_ids", []),
                covered_schedule_kinds=job["data"].get("covered_schedule_kinds", []),
                reconciliation_id=bundle["scheduled_for"],
                repository_persistence_state="PERSISTED",
                worker_mode=self.deployment,
                retry_batch_id=bundle.get("retry_batch_id"),
            ),
        )
        bundle["run"] = run.model_dump(mode="json")
        self.save_bundle(job["id"], bundle)
        await self.publish(job, bundle, config)

    async def publish(self, job, bundle, config):
        try:
            if self.app and self.app.store.get("review_lock"):
                raise ValueError("Implementation publication owns repository")
            if (
                self.worker_mode
                and self.deployment == "LOCAL"
                and self.runtime.oauth.store.get("review_lock")
            ):
                raise ValueError("Local implementation publication owns repository")
            bundle["_save"] = lambda value: self.save_bundle(job["id"], value)
            persist(
                self.repo,
                bundle["number"],
                bundle,
                policy=config["runtime"].get("publication", "APPLY_AND_COMMIT"),
            )
            self.store.finish_job(
                job["id"], job["owner"], "COMPLETED", result_ref=bundle["run"]["run_id"]
            )
            retry_batch = bundle["run"]["notes"].get("retry_batch_id")
            if retry_batch and bundle["run"]["notes"].get("assessment"):
                self.store.consume(retry_batch)
        except Exception:
            self.save_bundle(job["id"], bundle)
            self.store.finish_job(
                job["id"],
                job["owner"],
                "PENDING_REPOSITORY_PERSISTENCE",
                result_ref=str(self.spool_path(job["id"])),
                error="Monitoring evidence retained; repository publication blocked",
            )

    async def flush(self):
        # Retry only repository persistence, never model calls.
        for row in self.store.jobs():
            if row["status"] == "PENDING_REPOSITORY_PERSISTENCE":
                bundle = json.loads(self.spool_path(row["id"]).read_text())
                claim = self.store.claim(row["id"], owner=self.owner, retry=True)
                if claim:
                    await self.publish(claim, bundle, self.config(row["round_number"]))

    async def retry_ai(self, number):
        pending = self.store.pending(number)
        if not pending:
            return 0
        self.gate.allow_manual_probe()
        reviewed = 0
        for item in pending:
            config = self.config(number)
            original = json.loads(self.spool_path(item["originating_run"]).read_text())
            identity = version(
                "monitor-review-job-v1",
                [
                    item["batch_id"],
                    self.store.get("review_attempt:" + item["batch_id"]) or 0,
                ],
            )
            schedule = MonitoringSchedule.model_validate(original["schedule"])
            # Separate review completion record; never rewrite the old incomplete
            # heartbeat. Stable batch identity guarantees at most one result.
            with self.store.connection() as c:
                c.execute(
                    "INSERT OR IGNORE INTO monitoring_jobs VALUES (?,?,?,?,?,?,?,?,?)",
                    (
                        identity,
                        number,
                        item["question_id"],
                        "PENDING",
                        None,
                        None,
                        canonical(
                            dict(
                                schedule=schedule.model_dump(mode="json"),
                                scheduled_for=clock().isoformat(),
                            )
                        ),
                        None,
                        None,
                    ),
                )
            job = self.store.claim(identity, owner=self.owner, retry=True)
            if not job:
                continue
            bundle = dict(original)
            bundle.pop("run", None)
            bundle.pop("applied_snapshot_paths", None)
            bundle.pop("applied_snapshot_hashes", None)
            bundle["retry_batch_id"] = item["batch_id"]
            bundle["gaps"] = [
                g for g in bundle["gaps"] if not g.startswith("DEFERRED_")
            ]
            bundle["started_at"] = clock().isoformat()
            bundle["cutoff"] = clock().isoformat()
            bundle["scheduled_for"] = bundle["cutoff"]
            # All completed event records retain original identity/body.
            bundle["events"] = [e for e in bundle["events"] if e["status"] == "new"]
            self.save_bundle(identity, bundle)
            await self.execute(job)
            stored = json.loads(self.spool_path(identity).read_text())
            final_job = next(j for j in self.store.jobs(number) if j["id"] == identity)
            if (
                stored["run"]["notes"].get("assessment")
                and final_job["status"] == "COMPLETED"
            ):
                self.store.consume(item["batch_id"])
                reviewed += 1
            else:
                if final_job["status"] == "COMPLETED":
                    self.store.finish_job(identity, job["owner"], "DEFERRED_AI")
                    # The next explicit probe uses a new attempt record while
                    # the pending evidence batch remains stable.
                    self.store.put(
                        "review_attempt:" + item["batch_id"],
                        (self.store.get("review_attempt:" + item["batch_id"]) or 0) + 1,
                    )
                break  # one availability probe, no spam on failure
        return reviewed

    def sync(self):
        snapshot = self.repo.require_authoritative_state()
        self.repo.fetch_remote()
        self.repo.fast_forward(expected_head=snapshot.head_sha)
        with self.store.connection() as c:
            c.execute(
                "UPDATE monitoring_jobs SET status='PENDING' WHERE status='PENDING_REPOSITORY_SYNC'"
            )

    def plan_state(self):
        oauth = getattr(self.runtime, "oauth", None)
        if oauth is not None:
            account = oauth.account
            if not account or not account.get("connected"):
                return "AUTH_REQUIRED"
            if "chatgpt.tokens.use.direct" not in account.get("scopes", []):
                return "PLAN_PERMISSION_MISSING"
        return self.gate.state["state"]

    def summary(self, number):
        config = self.config(number)
        state = read_state(self.repo, number)
        records = history(self.repo, number)
        pending = self.store.pending(number)
        latest = {}
        for qid in config["questions"]:
            value = state["source_versions"].get("question:" + qid, {})
            latest[qid] = value | dict(
                status=value.get("status", "NOT_YET_MONITORED"),
                events=[e for e in records["events.jsonl"] if qid in e["question_ids"]][
                    -8:
                ],
                catalysts=[
                    e.model_dump(mode="json")
                    for e in config["catalysts"]
                    if qid in e.question_ids
                ],
                pending_reviews=sum(p["question_id"] == qid for p in pending),
            )
        jobs = self.store.jobs(number)
        for job in jobs:
            if job["status"] in {
                "FAILED",
                "PENDING_REPOSITORY_PERSISTENCE",
                "PENDING_REPOSITORY_SYNC",
            }:
                latest[job["question_id"]]["status"] = "MONITORING_INCOMPLETE"
                latest[job["question_id"]]["gaps"] = latest[job["question_id"]].get(
                    "gaps", []
                ) + [job["error"] or job["status"]]
        blocked = [
            q
            for q, v in latest.items()
            if v["status"]
            in {"NOT_YET_MONITORED", "MONITORING_INCOMPLETE", "UPDATE_REQUIRED"}
        ]
        activity = self.store.get("worker_activity")
        remote_runs = [
            r
            for r in records["runs.jsonl"]
            if isinstance(r["notes"], dict)
            and r["notes"].get("worker_mode") == "REMOTE"
        ]
        remote_last = remote_runs[-1] if remote_runs else None
        remote_pending = (
            sum(
                any(g.startswith("DEFERRED_") for g in v.get("gaps", []))
                for v in latest.values()
            )
            if config["runtime"].get("ownership") == "REMOTE"
            else 0
        )
        final_runs = [
            r
            for r in records["runs.jsonl"]
            if r["run_type"] == "final_reconciliation" and isinstance(r["notes"], dict)
        ]
        if final_runs:
            group = final_runs[-1]["notes"].get("reconciliation_id")
            completed = {
                q
                for r in final_runs
                if r["notes"].get("reconciliation_id") == group
                and r["status"] == "success"
                for q in r["completed_questions"]
            }
            blocked = sorted(set(config["questions"]) - completed | set(blocked))
        else:
            blocked = sorted(config["questions"])
        return dict(
            questions=latest,
            schedules=[s.model_dump(mode="json") for s in self.store.schedules(number)],
            sources={
                q: [s.model_dump(mode="json") for s in c["sources"]]
                for q, c in config["questions"].items()
            },
            pending_reviews=max(len(pending), remote_pending),
            local_pending_reviews=len(pending),
            remote_pending_reviews=remote_pending,
            last_remote_run=remote_last["completed_at"] if remote_last else None,
            remote_plan_state=remote_last["notes"].get("plan_usage_state")
            if remote_last
            else None,
            plan_state=self.plan_state(),
            last_worker_activity=activity,
            worker_state="local consumer; remote health unknown"
            if config["runtime"].get("ownership") == "REMOTE"
            else "running"
            if self.task and not self.task.done()
            else "last activity known"
            if activity
            else "stopped",
            last_scan=records["runs.jsonl"][-1]["completed_at"]
            if records["runs.jsonl"]
            else None,
            prelock=dict(
                status="PRELOCK_MONITORING_INCOMPLETE"
                if blocked
                else "PRELOCK_MONITORING_COMPLETE",
                blockers=blocked,
            ),
            pending_persistence=sum(
                j["status"] == "PENDING_REPOSITORY_PERSISTENCE" for j in jobs
            ),
            config_changed=bool(self.store.get(f"config_changed:{number}")),
            ownership=config["runtime"].get("ownership", "LOCAL"),
            notices={
                q: self.store.get(f"notice:{number}:{q}") for q in config["questions"]
            },
        )


async def ingest_updates(app, monitoring):
    """Git signal -> local WorkflowService only, with stable idempotent events."""
    from marketmind_orchestrator.workflow.states import QuestionWorkflowState as Q

    for number in app.store.get("rounds") or []:
        for wrapped in assessment_records(app.repository, number):
            assessment = MonitoringAssessment.model_validate(wrapped["assessment"])
            if (
                wrapped["id"] != assessment.assessment_id
                or assessment.round_number != number
            ):
                raise ValueError("Invalid durable assessment identity/scope")
            identity = version(
                "monitoring-application-v1", [wrapped["id"], wrapped["baseline"]]
            )
            if (
                monitoring.store.applied(identity)
                or assessment.status != "UPDATE_REQUIRED"
            ):
                continue
            qid = assessment.question_id
            async with app.control_lock:
                q = app.workflow.get_question(number, qid)
                baseline = wrapped["baseline"]
                if baseline.get("research_version") is not None:
                    current = q.current_research_version == baseline[
                        "research_version"
                    ] and q.current_implementation_version == baseline.get(
                        "implementation_version"
                    )
                else:
                    current = (
                        app.repository.get_question_context(
                            number, qid, allow_dirty=True
                        ).research.ref.content_version
                        == baseline["research_artifact_version"]
                    )
                    # A remotely collected artifact-only baseline cannot prove
                    # a later local approval predated the evidence. Require its
                    # active approval timestamp not to postdate monitoring cutoff.
                    approvals = app.workflow.get_approvals(number)
                    current = current and not any(
                        a.question_id == qid
                        and a.status.value == "ACTIVE"
                        and utc(a.approved_at)
                        > utc(
                            baseline.get("captured_at", assessment.information_cutoff)
                        )
                        for a in approvals
                    )
                events = {e.event_id for e in app.workflow.get_events(number)}
                event_id = "monitoring:" + identity
                if event_id in events:
                    result = "APPLIED"
                elif not current:
                    result = "OBSOLETE"
                elif q.state in {
                    Q.RESEARCHING,
                    Q.AWAITING_RESEARCH_APPROVAL,
                    Q.NOT_STARTED,
                }:
                    result = "NOTICE_ONLY"
                elif app.store.get("review_lock") or any(
                    not t.done()
                    for key, t in app.tasks.items()
                    if key.startswith("implementation:")
                ):
                    # Never bypass Phase 7 publication restoration; retain the
                    # unapplied signal until protected review/reopen is possible.
                    monitoring.store.put(
                        f"notice:{number}:{qid}",
                        dict(
                            assessment_id=wrapped["id"],
                            status="UPDATE_REQUIRED",
                            reason="Implementation publication requires protected review first",
                        ),
                    )
                    continue
                else:
                    app.workflow.invalidate_research(
                        number,
                        qid,
                        "Monitoring update " + wrapped["id"],
                        event_id=event_id,
                        expected_revision=q.revision,
                    )
                    result = "APPLIED"
                monitoring.store.applied(identity, result)
                monitoring.store.put(
                    f"notice:{number}:{qid}",
                    dict(
                        assessment_id=wrapped["id"],
                        status=result,
                        what_changed=assessment.what_changed,
                        why_it_matters=assessment.why_it_matters,
                        evidence_event_ids=assessment.evidence_event_ids,
                    ),
                )
