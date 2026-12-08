# Evidence monitoring and review

## Inputs and authority

Apply [marketmind-core](../../marketmind-core/SKILL.md). Obtain question scope, incorporated information set/current view, cutoff and lock/resolution status, researched watchlist/catalysts/materiality rules, previous source values/versions and actual event/run/state/digest records. Read `FORECASTING_REPO/README.md` and relevant existing helper contracts; do not create a competing schema.

## Three monitoring layers

- **Structured:** use deterministic comparisons for researched APIs/feeds/tables/prices/release timestamps or hashes. Record old/new values, source version and actual availability before interpretation; AI is not needed for every comparison.
- **Unstructured:** use bounded research/news searches with overlap and information-level deduplication. Methodology defaults are daily trailing approximately 48 hours, roughly every three days a trailing seven-day sweep, and pre-lock reconciliation of the whole active research/round period. These are policy windows, not permission to schedule jobs or claims that monitoring has run.
- **Catalysts:** target known sourced events at event time, first post-event and follow-up as configured. Distinguish pre-lock information from post-lock resolution. Check local awake/running coverage; external monitoring is separately configured and verified.

## Procedure

1. Establish actual scan window, critical checks and expected source availability. Missing researched source/rule configuration is a coverage limitation, not a successful empty scan.
2. Perform only available, authorized checks. Record attempted/succeeded/failed sources and affected questions with timezone-aware start/completion times. Apply [source-quality](../../source-quality/SKILL.md), preserving publication, discovery and version separately; unknown publication times remain unknown.
3. Compare new information against the incorporated information set, not just previously seen URLs. Deduplicate shared announcements, syndication and revised records with IDs/versions/hashes plus explicit semantic review. Fingerprints alone do not establish independence.
4. Assess materiality using researched question-specific thresholds/rationale: conceptual `LOW`, `MEDIUM`, `HIGH`; missing criteria or missing/invalid values require manual review (`unclassified` in existing records). Do not invent universal thresholds. High materiality may be an immediate attention candidate; this skill does not send notifications.
5. Separate world evidence (`monitoring/events.jsonl`), interpreted QMD Update History and human numerical decisions (`revisions.jsonl`). Preserve earlier evidence/reasoning; append review/status records according to existing contracts, never overwrite events. Conceptual event labels `NEW`, `INCORPORATED`, `REVIEWED_NOT_MATERIAL`, `SUPERSEDED`, `INVALID` map to the authoritative lowercase stored values, not new state-machine code.
6. Return a per-question digest assessment: `CLEAR`, `NEW_NO_UPDATE_REQUIRED`, `UPDATE_REQUIRED`, `MONITORING_INCOMPLETE`. The repository's human digest uses spaced wording; use its existing formats when writing authorized records. `CLEAR` requires successful required coverage and no unreviewed material evidence. New evidence judged immaterial needs a reason. Missing/unconfigured/failed critical checks take precedence: **monitoring failure is not no news**.
7. Route substantive evidence to [question-research](../../question-research/SKILL.md) for interpretation/rerun and human review. Preserve prior distribution, novelty/strength and reason for updates or no change. Core's neutral election-forecasting standards remain applicable; analytical proposals never silently change official state.

## Outputs and boundaries

Report window, cutoff, coverage/failures, genuinely new items and provenance, old/new comparisons, materiality/rationale, event disposition, proposed review/rerun and next catalyst. A completed run record is the heartbeat; no events does not prove a run succeeded. Storage run status (`success`, `partial`, `failed`) is distinct from per-question digest status. Do not advance successful-scan timestamps after partial/failing runs or fabricate heartbeats.

Prepare record/QMD/digest proposals unless scoped writes are authorized. Reconcile interrupted append/snapshot/digest updates using real logs, not invented completion. Monitoring never writes official forecasts/revisions, allocation, confidence or submission state; it requests human review. Do not implement scheduling, adapters, notification services or deterministic workflow transitions through this skill.
