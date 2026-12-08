# Quantitative methodology

## Inputs and model value gate

Apply [marketmind-core](../../marketmind-core/SKILL.md). Read `FORECASTING_REPO/README.md`, `README.md` and relevant existing forecasting utilities/output conventions before proposing duplicates. Obtain exact target/horizon, cutoff, data availability/vintages, current evidence, approved experimentation scope and decision-relevant uncertainty gap.

Before implementation answer: What gap would this model improve? What simple baseline competes? Is history comparable and adequate? Can evaluation avoid leakage? Could the output materially improve the distribution/decision, information quality, reproducibility or auditability? If not, explain why modeling is not worthwhile. Skill invocation itself authorizes neither production coding nor a new methodology.

## Procedure

1. Apply [source-quality](../../source-quality/SKILL.md) to inputs and outcomes. Record `observed_at` separately from `available_at`, publication versions and resolution vintage. Define inclusion/exclusion, missing-data handling, horizon and sample comparability.
2. Specify appropriate simple baselines first: unconditional/recent empirical distributions, persistence/random walk, moving average, matched professional estimate, simple AR/regression or seasonal analogues as relevant. Richer regression, volatility, event-conditioned, simulation, component, hierarchical/mixture or time-series methods are candidate experiments, not mandatory winners.
3. Plan rolling/expanding-origin evaluation where feasible. At every cutoff use only available vintages, releases, prices, forecasts and event-calendar knowledge; fit transformations, features, parameters and tuning inside training folds. Audit callbacks' external files, closures and manually chosen features for leakage. Revised present-day history is not a real-time backtest; label retrospective tests honestly when archives are inadequate.
4. Compare candidates on identical eligible folds. Report requested/evaluated/train counts, MAE/RMSE/bias and relevant distributional scoring/calibration, regime sensitivity, selection effects and failed/negative results. Fit ensemble weights on a separate prior period, nested time splits or explicit predeclared judgment, never the evaluation sample used to claim superiority. Synthetic tests establish software correctness, not predictive skill.
5. Separate point-center and uncertainty models when appropriate. Construct finite empirical/scenario distributions, residual-based samples, justified bootstrap/simulation or explicit mixtures; expose weights, assumptions, tails and sensitivity. A point estimate plus comparable actual-minus-vintage-prediction errors is one defensible path; do not silently center errors, invent Normality or extrapolate tiny samples into precise tails.
6. Combine evidence with explicit labelled weights, overlap assessment and rationale. Preserve pre-adjustment distribution and judgment effects on center, spread, tails or support. Prefer simpler methods with comparable performance; additional complexity needs evidence or a clear information/audit benefit.
7. Apply physical `p(Y)` to admissible contest answers only through verified rules and existing Decimal scoring utilities. Preserve exclusive bullseye/partial-only/miss categories. An optimal step-payoff answer may differ from the mean/median; its selection stays subject to human review and current repository optimizer restrictions.

## Outputs and failures

Deliver model-value rationale, data provenance/cutoff/vintage contract, baselines and candidate plan/results, leakage controls, fold/sample counts, uncertainty construction, comparisons, negative findings, sensitivity/model risk and recommended methodology for human approval. Real worthwhile runs may supply machine-readable evidence with run/version/input/cutoff metadata under authorized scope; unrun work remains a plan, never fabricated output.

If history, vintages or validation are inadequate, state the gap, retrospective limits and credible simpler alternative; do not claim demonstrated superiority. Core's neutral election-forecasting standards apply to electoral models too; AI numerical proposals are permitted. No automatic forecast writer, stake optimizer, confidence decision or submission follows model execution.
