# Approved research to implementation specification

## Inputs and reconciliation

Apply [marketmind-core](../../marketmind-core/SKILL.md). Obtain round/question, full relevant research conversation and decision history, explicit human research approval with covered version/scope, latest repository state and permitted implementation/write scope. This procedure derives from Master Prompt 2; the receiving Codex session cannot depend on access to the conversation.

Read current `FORECASTING_REPO/README.md`, README, official config/question YAML, applicable methodology/decision log, question QMD/model evidence, forecasts/revisions and monitoring records plus relevant code/tests. Record HEAD and cutoff; distinguish local from verified remote/main state and report unavailable remote checks.

## Procedure and readiness gate

1. Reconstruct the full relevant conversation, including objections, changed views, rejected approaches and explicit later decisions. Reconcile it against current durable state and exact official target. Do not turn a repeated assistant suggestion into agreement.
2. Build an auditable decision ledger: `AGREED_LOCKED`, `CANDIDATE_TO_TEST`, `REJECTED_OR_SUPERSEDED`, `UNRESOLVED`, each with decision/provenance/version and implementation consequence. Official facts override conversational interpretation; later explicit discretionary decisions supersede earlier exploration.
3. Check explicit approval still covers the research, target clarity, established data sources/vintages, justified baselines/candidate experiments, leakage-safe evaluation, uncertainty strategy or accepted limitation, authorized artifacts and write scope. Material newer evidence requires renewed approval. Nonblocking uncertainties may be declared experiments; unresolved critical forecasting judgment must return to research, not be delegated to Codex.
4. If grounding, approval or a critical analytical requirement is missing, output `HANDOFF NOT READY` with concrete blockers and the required decision/research. Do not manufacture a complete specification.
5. Otherwise produce one self-contained specification using the contract below. Audit fidelity to the ledger, source traceability, implementability, scope and honest failure reporting. Recheck relevant repository HEAD/state immediately before delivery; reconcile material changes or mark the handoff stale. Require Codex to inspect actual current repository before coding too.

## Implementation specification contract

Include:

- Identity: round/question, repository/version, cutoff, exact official target/conventions, approval provenance and covered research version.
- Decision ledger: agreed methodology, explicit candidate experiments, rejected choices and remaining questions; no unresolved discretionary forecasting decisions handed to Codex.
- Data contract: established URLs/identifiers, definitions, publication/availability/vintage constraints, acquisition limits, allowed substitutions and behavior when evidence is unavailable.
- Analytical work: baselines/candidates, evaluation folds/sample reporting, leakage controls, distribution construction and justified contest calculations. Reference [forecasting-models](../../forecasting-models/SKILL.md) and authoritative methodology rather than choosing new methods.
- Artifact scope: exact allowed paths, QMD interpreted updates/history, real model-output metadata/provenance, monitoring implications, prohibited files/actions and preservation of world-event/interpretation/numerical histories. Use existing `source_notes` links; no redundant schema migration.
- Verification: the full repository tests plus required actual validation/summary commands from current repository instructions, reproducibility inputs, acceptance criteria, failure conditions and report-back evidence. Sophisticated models failing to beat baselines are valid results, not failures to hide.
- Git/execution scope: follow current repository instructions within explicit task authorization; its direct-main policy does not grant unrelated write/push authority. Keep the repository private, preserve history, avoid unnecessary new infrastructure, duplicate engines or dependency expansion.

Select exactly one official numerical-state mode based on explicit authority:

- `NO_OFFICIAL_FORECAST_WRITE` — default; research/model artifact scope must still be explicit.
- `DRAFT_FORECAST_WRITE_AUTHORIZED` — scoped human permission to record draft numerical state; no submitted-state downgrade or fabricated decision.
- `APPROVED_REVISION_WRITE_AUTHORIZED` — specific approved numerical revision, evidence/reason and existing revision writer required.

Never infer the more permissive mode from research approval alone. Submitted commitments, confirmed locks and writer restrictions still apply. Website submission is a separate actual event, never a coding outcome.

## Output and boundaries

Return readiness, repository version/cutoff, ledger/blockers and one implementation-ready specification when ready, plus compact fidelity/scope QA. Apply core's neutral election-forecasting rule; transfer reviewed AI or participant electoral proposals faithfully without inventing new evidence. Do not conduct new deep research, choose portfolio stakes, change agreed methodology, execute Codex or write official state through handoff generation. Subsequent implementation evidence returns to question review and a separate human implemented-forecast approval.
