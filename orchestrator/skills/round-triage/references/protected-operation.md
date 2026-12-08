# Round triage and briefs

## Inputs and scope

Apply [marketmind-core](../../marketmind-core/SKILL.md). Obtain round identity, repository location/version, official question list, lock status, research cutoff and existing research/model/monitoring records. Read current main when available; distinguish a local checkout from verified remote state. Inspect the applicable round rather than assuming future questions exist. The expected round contract is Q01–Q10; missing or conflicting official question coverage is a discrepancy to resolve, never a reason to invent briefs.

This is the operational triage procedure derived from Master Prompt 1. Stop each question scan once it supports a defensible research plan; no deep solutions, production models, exhaustive backtests, final distributions, participant forecasts, confidence settings or stakes.

## Procedure

1. Extract each exact official target and resolution convention. Separate observation/resolution time from lock time and mark approximate deadlines. A material target ambiguity blocks affected modeling and must be surfaced for clarification.
2. Use bounded current public research to identify direct professional forecasts first, related forecasts with explicit mismatch, their freshness/cutoff/update frequency, market signals, historical/base-rate datasets and vintage feasibility. Apply [source-quality](../../source-quality/SKILL.md); independent signals matter more than source count.
3. Identify what custom quantitative work could add, credible competing simple baselines and plausible uncertainty paths. Candidate model families are hypotheses to test, never mandatory choices. If a point forecast lacks comparable vintage error history, make uncertainty research an explicit priority.
4. Identify scheduled pre-lock catalysts, continuously changing inputs and unstructured developments. Record sourced timing/timezone, affected questions, channel, potential rerun needs and urgency; keep post-lock resolution events separate. Do not invent thresholds.
5. Record target mismatch, leakage/revisions, small samples, regime breaks, nonindependence and other question-specific risks. Map shared sources, drivers, datasets, catalysts and reusable work across questions without forcing a common model.
6. Assign provisional classifications with rationale. Historical-data feasibility: `STRONG`, `USABLE_WITH_LIMITATIONS`, `WEAK`, `UNKNOWN`. Methodology: `EXTERNAL_ANCHOR_HEAVY`, `HYBRID`, `OWN_MODEL_OR_BASE_RATE_HEAVY`, `RESEARCH_FIRST_UNCERTAIN`. Urgency: `URGENT`, `HIGH`, `MEDIUM`, `LOW`. Distinguish urgency from importance and disclose triage confidence.
7. Recommend research order based on imminent catalysts, acquisition dependencies, workload and marginal research value. Recheck the relevant repository version before delivery; reconcile changed definitions/evidence and disclose unavailable remote checks.

## Output contract

Deliver a round summary with initial/final repository version, cutoff, lock confirmation status, question count, unresolved mechanics; a concise triage matrix; research order and rationale; dependency map; low-confidence conclusions and first verification tasks.

For each official question produce a self-contained structured brief with these fields (a prose contract, not an implemented Python schema):

- Identity/context: `round`, `question_id`, `title`, `repository_version`, `information_cutoff`, `lock_status`.
- Definition: `exact_target_summary`, `target_conventions`, `resolution_source`, `resolution_timing`.
- Evidence leads: `direct_forecast_leads`, `related_forecast_leads`, `market_evidence_leads`, `historical_data_leads`, `historical_data_feasibility`; each material lead includes provenance, freshness and limitations.
- Research plan: `provisional_methodology_class`, classification rationale, `urgency`, urgency rationale, `candidate_baselines`, `candidate_models`, `uncertainty_path`, `research_priorities`.
- Review context: `catalysts`, `monitoring_leads`, `risks`, `dependencies`, `unresolved_questions`, `triage_confidence`.

Include: “These are triage hypotheses. Independently verify them and override them when deeper evidence contradicts them.” Keep leads and candidate methods separate from conclusions. Carry missing evidence forward explicitly; do not populate guesses. Audit official IDs once each, expected count against configuration, cross-question consistency, source traceability and absence of premature numerical anchoring.

## Failures and boundaries

If repository grounding is unavailable, return the access blocker instead of completed grounded briefs. For weak landscape evidence, identify the first deep-research check. Apply core's neutral evidence standards when specifying election research; Q09 may receive AI numerical proposals. Do not modify durable repository state, launch sessions, grant approval or finalize forecasts through triage; pass briefs to [question-research](../../question-research/SKILL.md).
