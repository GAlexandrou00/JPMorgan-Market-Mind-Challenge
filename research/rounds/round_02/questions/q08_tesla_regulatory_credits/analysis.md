# Q08: Tesla automotive regulatory credits

## Question and resolution

Tesla reports third-quarter results on Wednesday, October 21. Part of its automotive revenue comes not from selling cars but from selling regulatory credits to other carmakers who need them to meet emissions rules. What will Tesla report as automotive regulatory credits revenue for Q3 2026, in $ millions?

Resolves on the "Automotive regulatory credits" revenue figure for Q3 2026 in Tesla's shareholder update published October 21, in $ millions.

Answer in US$ millions, as a whole number. Bullseye tolerance: ±31; partial tolerance: ±100, in the same units. The partial band includes bullseyes; “partial only” excludes them.

At the displayed 1,000-coin reference stake: 3,000 coins for a bullseye, 2,000 for a partial payout and 0 for a miss. The [saved definition](../../questions.json) records the full wording and accounting qualifications.

## Research and model

I used a joint scenario tree for regulatory credits, including regulation, transfer timing and shared contract volume. Conditional dependence is retained between revenue components. Sparse history from a different regime was excluded from calibration, and wide alternative laws test the finite support.

### Information set and limitations

Confidence, bonuses, payout scaling and gross/profit remain unconfirmed mechanics; arbitrary-stake planning is conditional. Partial-only excludes bullseye. All probabilities are model estimates; source reproducibility does not establish predictive calibration. Monitoring is not scheduled, and missing checks remain explicit gaps.

### Q08: modeled update, 14 October

**Research proposal: $145 million** automotive regulatory-credit revenue. The exact whole-million model maximum is 145; **146 is essentially tied** and the one-million distinction has no evidential significance. This is an uncalibrated conditional judgment model, not a recorded competition forecast. No site, app, Documents repository, stake, confidence, approval or submission was modified.

### New information and novelty

Refreshed only October 13–14 publications. [October 13 Zacks preview](https://www.zacks.com/stock/news/3006021/tesla-gears-up-to-report-q3-earnings-heres-what-to-expect) and [October 14 Zacks preview](https://www.zacks.com/stock/news/3007028/earnings-preview-tesla-tsla-q3-earnings-expected-to-decline) discuss aggregate earnings/revenue rather than a credit-line forecast. Direct opens were interrupted; search extraction supplied text. [October 14 margins preview](https://www.zacks.com/stock/news/3006672/tesla-to-post-q3-earnings-will-automotive-margins-play-a-spoilsport) repeats the already-known Q2$146m figure. New publication is not new underlying credit evidence. No numerical likelihood update from these proxies.

[October 14 OANDA preview](https://www.oanda.com/eu-en/blog/tesla-q3-2026-earnings-preview-deliveries-beat-estimates) adds no direct credit estimate and contains an operational-release-date error, so receives zero direct numerical weight. No new October 13–14 exact-line issuer disclosure was located in the issuer/index check; indexing completeness is limited. No older news research was repeated. All historical facts/primary policy evidence come from the acquired October 13 dossier.

### What changed from yesterday

I recommend **70% persistent lower monetization /25% a temporary timing trough with rebound /5% near-old monetization** as explicit analyst judgments. They are not posterior probabilities derived from a validated likelihood. Q2 follows the effective federal-rule change for a full quarter; collapsed credit revenue and restricted contracts make the persistent regime the majority view. Surviving international programs and lumpy transfer timing prevent treating the collapse as permanent or deterministic.

I do not turn $220m next-twelve-month long-contract recognition into all-credit revenue by dividing it by four. The model separately sums legacy long-duration arrangements and other/new/short contracts. Legacy stock is capped at$287m; new long contracts can enter the other component. Exact prices/quarter transfers were not established.

### Reproducible model and dependencies

The source recipe uses the Python standard library and runs deterministically on the retained inputs. Twenty-seven core branches sum regulation regime × conditional delayed/ordinary/batch transfer × shared contract-volume factor. Transfer weights depend on regime; delayed/batch timing influences both legacy and other revenue. A common volume factor influences both components. Within each branch the component marginals are discrete triangular judgment kernels, coupled as 80% conditional independence/20% comonotonic; an 80%-comonotonic stress tests additional positive dependence.

All branch weights are summed; I do not forecast only the most likely branch. Parameter modes/bounds, regime probabilities and couplings are analyst assumptions, exposed in JSON. No model weights fitted to historical scores. The twelve-quarter old error series is **not used in any PMF**, because it cannot calibrate the new regime. Alternate uncertainty shape uses a transparent wider judgment law instead.

A5% uncertainty component retains unusual-contract/model-omission scenarios: 4% broad 0–1200 judgment law and 1% wide 0–10000 law. This weight is not a measured probability that the model is wrong. Every central outcome mass on the whole-million grid through 10000 is retained, including tails far outside candidate scoring windows. A20000-upper-support variant tests the arbitrary support assumption. Beyond 20000 and negative correction outcomes are not identified; finite bounds/nonnegative outcomes remain explicit model limitations, not proven impossibilities.

Closed-quarter regulatory credits may share latent global demand or prior European dollar conversion with Q02/Q09. No estimated cross-question correlation or claimed independent portfolio law is exported. Future GDP/FX releases can reveal conditions but cannot mechanically change already-recognized Q3 transactions. Contract timing is an important idiosyncratic driver.

### Answer comparisons at the official 1000-coin reference

| Answer $m | Bullseye ±31 | Partial-only 31<error≤100 | Miss | Expected displayed coins |
|---:|---:|---:|---:|---:|
|145|24.22%|37.52%|38.26%|1476.97|
|146 persistence|24.13%|37.63%|38.24%|1476.44|
|263 H1 mean|9.82%|26.87%|63.30%|832.21|
|398 near-four-quarter median|5.55%|12.18%|82.28%|409.92|
|417 prior-Q3|5.11%|11.26%|83.63%|378.59|

The bullseye-focused candidate is approximately 129; payout-focused 145 benefits from broader partial coverage. Central mean 277.47 and median 186 are higher because rebound and extreme positive tails pull the distribution upward. Mean is not the optimal answer for this step payout. Central 10–90% outcome quantiles 77–513; 5–95%59–655. These are model quantiles, not empirically calibrated coverage intervals.

At 145 central displayed payout variance approximately**1,499,053 coins²**, standard deviation**1224.36 coins**; there is substantial payout risk despite an expected amount above 1000. If the displayed win amounts are gross, implied expected net is 476.97; if they are win profit excluding returned stake, implied expected net is 1094.36. Those are conditional accounting interpretations, not confirmed payout semantics.

### Sensitivity and recommendation

Variants change regime weights, component centers±20%, coupling, uncertainty-component weight 5→10%, tail support 10000→20000, and conditional-error shape. Payoff-maximizing answers span**125–165**. At 145, stress bullseye approximately 19.35–27.79%, partial-only 30.90–43.59%, miss 29.81–49.72%, displayed expectation 1199.47–1681.74. Sensitivity ranges are not confidence intervals. The minimax regret alternative is 143, sacrificing less thanone central expected coin; choose 145 as the clear central research proposal, rather than pretending 143 versus 145 is a meaningful forecasting distinction.

The wider tail hardly changes the preferred answer but substantially changes variance/mean. That is precisely why no tail mass is dropped. Full conditional branches, laws, candidate grid 0–20000, all variant optima and candidate stress rows are in [saved model outputs](model_output.json). This is a candidate search against a research PMF, not a stake optimizer or official-state action.

The authorized research calculation is now complete; framework implementation/approval remains separate. Any genuinely new exact-line contract/issuer evidence before lock warrants reassessment. Exact lock, official revision policy, confidence scoring, payout scaling/accounting and actual boundary inclusivity remain unresolved.

### Outcome and allocation review: 21 October 2026

At the reviewed model answer 145, the bullseye estimate was 24.22%; the lowest retained stress estimate was 19.35%. These are uncalibrated model estimates. My final entry and outcome are listed below.

### 22 October 2026: observed settlement

The authenticated site now reports Q3 Tesla automotive regulatory-credit revenue of **$113m**. Its signed-error field is +32; adding the actual reconstructs my **$145m** entry, matching the frozen proposal. A 500-coin stake received 1,000 total return and **+500 net**, classified **partial**. Confidence was 24; site accuracy 89. Tesla’s primary statement independently confirms 113. The frozen law assigned about 24.22% bullseye, 37.52% partial-only and 38.26% miss at 145; this partial was a modeled possibility and a profitable outcome, not evidence that all low-bullseye stakes are bad. The new 22 October objective prioritizes expected profit; it does not retroactively change the old proposal or calibrate the law from one result. Exact settlement/entry timestamps were not established. The [Tesla statement](https://ir.tesla.com/_flysystem/s3/sec/000162828026066738/tsla-20261021-gen.pdf) confirms the revenue figure.

## Saved model results

| Saved version | Proposed answer | Bullseye | Partial only | Miss |
|---|---:|---:|---:|---:|
| oct14_2026_v1 | 145 | 24.2% | 37.5% | 38.3% |

These estimates describe the saved model proposals, not calibrated success rates. Percentages are rounded for display; exact scores remain in [model_output.json](model_output.json).

## Final entry and outcome

| Forecast | Actual | Confidence / 100 | Stake | Net coins | Outcome |
|---:|---:|---:|---:|---:|---|
| 145 | 113 | 24 | 500 | +500 | partial only |

## Files

- [Model inputs](model_inputs.json)
- [Saved model outputs](model_output.json)
- [Model code](model.py)

[Round overview](../../summary.md)

### Source calculations

The source recipe and input files for each version are listed in [model_inputs.json](model_inputs.json). Use the [source runner](../../../../scripts/run_source_model.py) to copy them to a fresh output directory and run the calculation. `model.py` reconstructs and scores the saved law.
