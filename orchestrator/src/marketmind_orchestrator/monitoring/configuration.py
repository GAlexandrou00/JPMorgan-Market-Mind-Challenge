"""Backward-compatible runtime extension of the actual schema-v1 watchlist."""

from datetime import timedelta
from zoneinfo import ZoneInfo
from .models import Source, Catalyst, MonitoringSchedule, utc, clock
from marketmind_orchestrator.runtime.store import version


def load_configuration(repo, number):
    base = f"data/round_{number:02d}/monitoring/"
    watch = repo.read_document(base + "watchlist.yaml").data
    catalysts = repo.read_document(base + "catalysts.yaml").data
    if (
        watch.get("schema_version") != 1
        or watch.get("round") != number
        or catalysts.get("schema_version") != 1
        or catalysts.get("round") != number
    ):
        raise ValueError("Monitoring config must match schema and round")
    required = repo.get_round_context(number, allow_dirty=True).question_ids
    if set(watch.get("questions", {})) != set(required):
        raise ValueError("Watchlist must cover exactly the repository questions")
    runtime = watch.get("runtime", {})
    ZoneInfo(runtime.get("timezone", "UTC"))
    if runtime.get("catch_up", "coalesce") not in {"coalesce", "skip"}:
        raise ValueError("Invalid catch-up policy")
    if runtime.get("publication", "APPLY_AND_COMMIT") not in {
        "LOCAL_ONLY",
        "APPLY_AND_COMMIT",
        "APPLY_COMMIT_AND_PUSH",
    }:
        raise ValueError("Unknown publication policy")
    if runtime.get("ownership", "LOCAL") not in {"LOCAL", "REMOTE"}:
        raise ValueError("Unknown scheduler ownership")
    if not 1 <= runtime.get("max_concurrent_inference", 1) <= 4:
        raise ValueError("Monitoring concurrency must be between one and four")
    questions = {}
    ids = set()
    for qid, raw in watch["questions"].items():
        sources = [Source.model_validate(s) for s in raw.get("structured_sources", [])]
        for source in sources:
            if source.source_id in ids:
                raise ValueError("Source IDs must be unique across a round")
            ids.add(source.source_id)
            if source.path:
                normalized, _ = repo.resolve_path(source.path, write=True)
                if not normalized.startswith(
                    f"data/round_{number:02d}/monitoring/inputs/"
                ):
                    raise ValueError(
                        "Local values must be explicitly placed under monitoring/inputs"
                    )
        topics = raw.get("search_topics", [])
        if not isinstance(topics, list) or any(
            not isinstance(x, str) or not x.strip() for x in topics
        ):
            raise ValueError("Search topics must be nonempty text")
        questions[qid] = dict(
            raw=raw,
            sources=sources,
            topics=topics,
            ready=raw.get("status") in {"ready", "configured", "active"},
        )
    events = [Catalyst.model_validate(e) for e in catalysts.get("events", [])]
    if len({e.id for e in events}) != len(events) or any(
        set(e.question_ids) - set(required) for e in events
    ):
        raise ValueError("Invalid catalyst identity/question scope")
    return dict(
        watch=watch,
        runtime=runtime,
        questions=questions,
        catalysts=events,
        version=version("monitoring-config-v1", [watch, catalysts]),
    )


def generate_schedules(config, number, *, now=None):
    now = utc(now or clock())
    runtime, policy = config["runtime"], config["watch"].get("scan_policy", {})
    zone = runtime.get("timezone", "UTC")
    cutoff = utc(runtime["lock_at"]) if runtime.get("lock_at") else None
    resolved = set(runtime.get("resolved_questions", []))
    stopped = (
        runtime.get("round_status") in {"locked", "resolved"}
        or cutoff is not None
        and now >= cutoff
    )
    schedules = []

    def add(
        qid,
        kind,
        due,
        interval=None,
        lookback=None,
        catalyst=None,
        plan=False,
        priority=10,
    ):
        identity = [
            number,
            qid,
            kind,
            catalyst,
            utc(due).isoformat()
            if catalyst or kind == "PRELOCK_RECONCILIATION"
            else None,
        ]
        schedules.append(
            MonitoringSchedule(
                schedule_id=version("schedule-v1", identity),
                round_number=number,
                question_id=qid,
                schedule_kind=kind,
                next_due_at=due,
                interval_seconds=interval,
                lookback_seconds=lookback,
                timezone=zone,
                expires_at=cutoff,
                enabled=not stopped
                and qid not in resolved
                and config["questions"][qid]["ready"],
                requires_plan_inference=plan,
                catalyst_id=catalyst,
                config_version=config["version"],
                catch_up=runtime.get("catch_up", "coalesce"),
                priority=priority,
            )
        )

    for qid, q in config["questions"].items():
        local = q["raw"].get("runtime", {})
        if q["sources"]:
            cadence = local.get(
                "structured_interval_seconds",
                runtime.get("structured_interval_seconds"),
            )
            if not cadence:
                raise ValueError(
                    "Structured sources require an explicit polling interval"
                )
            add(qid, "STRUCTURED_POLL", now, int(cadence))
        if q["topics"]:
            regular, deep = policy.get("regular", {}), policy.get("deep", {})
            cadence = local.get(
                "recent_interval_seconds",
                86400 if regular.get("frequency") == "daily" else None,
            )
            if cadence:
                add(
                    qid,
                    "RECENT_WEB_SCAN",
                    now,
                    int(cadence),
                    int(regular["lookback_hours"] * 3600),
                    plan=True,
                )
            if deep.get("approximately_every_days"):
                add(
                    qid,
                    "DEEP_WEB_SWEEP",
                    now,
                    int(deep["approximately_every_days"] * 86400),
                    int(deep["lookback_days"] * 86400),
                    plan=True,
                )
        if cutoff:
            for offset in runtime.get("prelock_offsets_seconds", []):
                if type(offset) is not int or offset < 0:
                    raise ValueError("Pre-lock offsets must be nonnegative seconds")
                if not runtime.get("active_period_start"):
                    raise ValueError(
                        "Pre-lock reconciliation requires active_period_start"
                    )
                add(
                    qid,
                    "PRELOCK_RECONCILIATION",
                    cutoff - timedelta(seconds=offset),
                    plan=bool(q["topics"]),
                    priority=0,
                )
    for event in config["catalysts"]:
        if event.status != "scheduled":
            continue
        offsets = {-x for x in event.pre_event_offsets} | set(event.post_event_offsets)
        if event.check_at_event:
            offsets.add(0)
        if event.first_check_delay is not None:
            offsets.add(event.first_check_delay)
        if event.follow_up_check is not None:
            offsets.add(event.follow_up_check)
        for qid in event.question_ids:
            for offset in sorted(offsets):
                add(
                    qid,
                    "CATALYST_CHECK",
                    utc(event.scheduled_at) + timedelta(seconds=offset),
                    catalyst=event.id,
                    plan=bool(config["questions"][qid]["topics"]),
                    priority=1,
                )
    return schedules
