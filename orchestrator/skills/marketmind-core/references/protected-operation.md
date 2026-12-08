# Shared MarketMind discipline

## Context and authority

Use with every specialized MarketMind skill. Obtain the round, question scope, information cutoff, intended artifact and authorized work scope.

`FORECASTING_REPO` means the configured forecasting repository, supplied by runtime context or `MARKETMIND_FORECASTING_REPO`; it is not a fixed user path. The repository must be accessible at runtime. Read its `README.md` and relevant current records; do not infer its contents from conversation. Follow this authority order:

1. `config/competition.yaml` and applicable `data/round_XX/questions.yaml`: official structured definitions.
2. the current reviewed workflow state: approved architecture decisions, without overriding official facts.
3. `README.md`: research, technical and monitoring conventions.
4. Current durable question research and real model evidence.
5. These reusable skills.
6. Temporary conversation/context.

For later rounds also read the relevant round summary and `README.md` when present. Use actual file content and current content hashes, not a metadata-only file listing, to apply recorded lessons.

Consult the mechanics fields in the question definitions for unconfirmed mechanics and the observed results and round summaries for learning after resolution. Read only relevant specialized procedures. References do not grant write authority. If required records are unavailable or conflicting, report the specific gap and stop affected conclusions rather than reconstructing them from memory.

## Invariant procedure

- Define the exact target before selecting evidence: variable, unit, sign, precision, reference period, horizon, resolution authority/time/timezone, vintage, first release versus revised, seasonal adjustment, market session/settlement/contract, aggregation/inclusions and tolerance/rounding where applicable. Preserve unknowns; a nearby series is not an equivalent target.
- Label OFFICIAL FACT, OBSERVED EVIDENCE, MODEL OUTPUT, ASSUMPTION, ANALYTICAL JUDGMENT, HUMAN DECISION and UNKNOWN / UNVERIFIED distinctly.
- Establish a comparable base rate where possible; explain population, horizon and regime limitations. Assess external forecasts, own models, markets and judgment by exact-target predictive usefulness, without a universal ranking. Apply [source-quality](../../source-quality/SKILL.md) for detailed evaluation.
- Explain any translation from market pricing or risk-neutral implications to physical real-world probability. Consider evidence above/below the central view or alternative scenarios without manufacturing symmetry.
- Aim for physical `p(Y)` before contest-band calculations. Preserve uncertainty, tails, assumptions and model risk. Probability, reliability of that estimate and the competition confidence slider are separate concepts. Missing uncertainty remains a limitation, not an invented Normal distribution.
- Use [forecasting-models](../../forecasting-models/SKILL.md) when quantitative work has value; complexity must earn its place against suitable baselines. Preserve negative findings and leakage/vintage limitations.
- Keep a dated Current View and information set. For new evidence preserve the earlier view, evidence novelty/strength/overlap, revised distribution and reason, including justified no-change decisions. Distinguish pre-lock catalysts from post-lock resolution events.

## Human authority and durability

Evidence and proposals do not become human decisions automatically. Explicit research/methodology approval precedes handoff; implemented-forecast readiness and allocation require separate human approvals. Record what version each approval covers; material changes require renewed review. Skills describe analytical checks, not deterministic state transitions or session ownership.

Conversation holds exploration. The forecasting repository holds interpreted QMD conclusions and preserved Update History, real machine-readable model outputs, current human forecast snapshots, append-only numerical revisions, monitoring evidence and outcomes. Never dump raw chat into QMD or fabricate run artifacts. Writes require scoped authorization; numerical decisions use the repository's existing revision writer and evidence links. Submission remains manual and must never be inferred from repository work.

Election questions, including Q09, follow the same AI research and supervisor review process as other questions. AI-authored numerical forecast proposals and probability distributions are permitted. Use neutral factual sources, distinguish assumptions and model judgments, evaluate uncertainty and source limitations, and avoid political advocacy or persuasion. For Q09 forecast AP Republican House calls at the exact observation cutoff, excluding uncalled races and later calls. Participant numerical input is optional; proposals remain analysis until the phase controls authorize official state. Apply this rule in every specialized procedure.

## Output and review

Provide the target, cutoff/repository version, evidence-based current view, assumptions, uncertainty, risks, unresolved issues and precise next human decision, at the level appropriate to the specialized task. Preserve comparable records across six rounds. After resolution use submitted lock-time decisions, separate observed payouts from modeled ones, expose sample counts and distinguish process quality from luck; carry supported calibration/postmortem lessons forward without universal rules from tiny samples.

Do not change official facts, forecasts, revisions, stakes, confidence or submission state merely by invoking a skill; do not create runtime infrastructure or schedules.
