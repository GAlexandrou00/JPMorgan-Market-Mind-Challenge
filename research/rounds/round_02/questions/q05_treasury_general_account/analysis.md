# Q05: Treasury General Account Wednesday balance

## Question and resolution

Every Thursday the Federal Reserve publishes its weekly balance sheet, the H.4.1 release. One line is the US Treasury General Account, the government's main bank account at the Fed. What will the Treasury General Account balance be as of Wednesday, October 21, as published on Thursday, October 22?

Resolves on the "U.S. Treasury, General Account" Wednesday level in the H.4.1 release published October 22, in $ billions rounded to the nearest billion.

Answer in US$ billions, as a whole number. Bullseye tolerance: ±28; partial tolerance: ±50, in the same units. The partial band includes bullseyes; “partial only” excludes them.

At the displayed 1,000-coin reference stake: 2,500 coins for a bullseye, 1,750 for a partial payout and 0 for a miss. The [saved definition](../../questions.json) records the full wording and accounting qualifications.

## Research and model

I combined a professional cash-calendar bridge with a historical-change fallback and a broad operational-surprise branch. Laplace distributions were integrated over whole-billion reporting bins. The assumed reduction in uncertainty from calendar information was not demonstrated forecasting skill.

### Information set and limitations

Confidence, bonuses, payout scaling and gross/profit remain unconfirmed mechanics; arbitrary-stake planning is conditional. Partial-only excludes bullseye. All probabilities are model estimates; source reproducibility does not establish predictive calibration. Monitoring is not scheduled, and missing checks remain explicit gaps.

### Q05: October 14 numerical research update

Cutoff: **2026-10-14 18:28:50 UTC / 19:28:50 BST**. This refresh searched new publications on October 13–14 only and reused previously acquired official history. Separate workspace calculations are authorized; official forecasts, stakes, confidence, approvals, submission records and both Documents repositories remain unchanged.

**Numerical research proposal: 946 ($bn), with 949 effectively equivalent.** The model's preferred displayed-payout candidate is 946, but it improves expected displayed coins over the professional point anchor 949 by only **2.48 coins at the 1,000 reference stake**. That is far smaller than parameter uncertainty. This is a conditional research proposal, not a calibrated forecast or an official competition entry.

### Material new evidence

Wrightson's October 14 table projects October 21 cash **949 bn**, versus **956 bn in yesterday's vintage**. Today's projected starting cash is 878 bn. Its forecast financing-after-interest is 44 bn on October 15 and 32 bn on October 20. The implied remaining net cash flow through the target is −5 bn: **878+44+32−5=949**. The October 21 path falls 40 bn from the preceding day. These are forecasts, not actual balances. Rounded columns have a 1 bn arithmetic discrepancy, so preserve the directly displayed financing-after-interest column rather than recomputing it from other rounded entries. [October 14 forecast](https://www.wrightson.com/commentary/treasury-commentary-for-wednesday-october-14-2026), [October 13 vintage](https://www.wrightson.com/commentary/treasury-commentary-for-tuesday-october-13-2026)

The earlier conclusion that no direct professional forecast was acquired is superseded. Wrightson provides a current target-date specialist projection, which is more directly relevant than stale weekly persistence or an unvalidated experiment. It is still one forecaster with unknown measured skill and interval. A 7 bn vintage revision is **not an actual forecast error**. No independent signals are multiplied, and the earlier Mc Grath 961 projection receives no numerical weight.

Primary Fiscal Data October 13 DTS PDF and latest-data API remain inaccessible. This is a real gap in current actual-cash verification, not evidence that the data do not exist. No unsupported claim that my own cash bridge independently verifies Wrightson is made.

### Actual model and assumptions

The source calculation uses the standard library. It creates complete discretized whole-billion distributions by integrating Laplace CDFs over rounding bins. Nonpositive simulated cash is assigned to the physical floor 0; residual mass above 2,500 bn is assigned to an overflow bucket. Base floor probability is 0.00000190, upper overflow 0.00000000462. Both are reported. The 2,500 modeling endpoint is unrelated to the competition's maximum stake.

The law averages every branch before scoring:

| Top-level branch | Weight | Construction |
|---|---:|---|
| Current professional calendar bridge | 80% | Conditional shared-flow regimes below |
| Cash-calendar conditioning failure | 15% | Last official 885.783 bn plus six observed two-week changes, each equally weighted, with 12 bn Laplace smoothing |
| Large operational/regime surprise | 5% | Anchor 949, Laplace scale 100 bn |

Within the first branch, ordinary cash flows receive 75% (center 949, scale 20 bn), lower receipts/higher outlays 15% (center 919, scale 30 bn), and stronger receipts/delayed outlays 10% (center 979, scale 25 bn). These are **judgmental conditional assumptions**, not measured forecaster accuracy. Flow regime deviations act across the complete cash path; independent daily surprises are not added as if government cash components lacked dependence.

The 20 bn scale is a conservative working dispersion relative to the new 7 bn reanchoring but materially smaller than unconditional historical cash-change variation because financing/calendar information conditions the forecast. That reduction is a hypothesis, not demonstrated skill. Its fragility is tested at 1.5× and 2× error scale and with higher fallback weight.

The fallback's six real changes span −115.730 to +103.612 bn, with descriptive two-week persistence MAE 57.307 bn. They are overlapping August/September **cash changes**, not comparable analyst residuals, and are explicitly used to represent failure of the calendar model. No fitted regression, held-out cash-bridge backtest or archived analyst-error calibration is claimed. All weights and scales remain visible in code/output; no empirical evidence establishes that these are optimal weights.

### Distribution and scoring

Base mean **937.67 bn**, median **945 bn**, SD **57.70 bn**, variance **3,329.10bn²**. Conditional central 50% range **919–965**, 80% **877–990**, 90% **826–1,007**, 95% **780–1,028**. These are model quantiles, not demonstrated coverage intervals.

| Answer | Bullseye | Partial-only | Miss | Expected displayed coins / 1,000 reference stake |
|---:|---:|---:|---:|---:|
| 886 | 15.25% | 18.09% | 66.67% | 697.64 |
| **946** | **57.69%** | **19.73%** | **22.58%** | **1,787.61** |
| 949 | 57.71% | 19.57% | 22.72% | 1,785.13 |
| 961 | 54.72% | 20.40% | 24.87% | 1,725.14 |

At 946, modeled displayed-coin variance is **1,014,464** and SD **1,007.21 coins**. Rewards use exactly 2,500/1,750/0 at the observed 1,000 reference stake, with inclusive 28/50 distances on rounded integer outcomes. Expected amounts are **displayed coins**, without assuming gross/profit semantics, Round 2 stake scaling, bonus returns or confidence contribution.

All integer candidates 850–1,020 were scored, including stale baseline and external anchors. The optimum is conditional on the explicit law; the model center and best contest answer differ because bands/rewards and skew matter.

### Stress results at the base answer 946

| Variant | Bullseye | Partial-only | Miss | Expected displayed coins |
|---|---:|---:|---:|---:|
| Base | 57.69% | 19.73% | 22.58% | 1,787.61 |
| Anchor −20 bn | 51.63% | 21.72% | 26.65% | 1,670.87 |
| Anchor +20 bn | 48.10% | 25.35% | 26.56% | 1,645.97 |
| Forecast errors 1.5× | 47.60% | 20.65% | 31.76% | 1,551.27 |
| Forecast errors 2× | 40.31% | 20.01% | 39.68% | 1,357.97 |
| Empirical fallback doubled to 30% | 50.31% | 19.65% | 30.04% | 1,601.56 |
| Large-tail reserve doubled to 10% | 55.57% | 19.47% | 24.96% | 1,730.00 |
| Downside regime doubled to 30% | 53.96% | 21.24% | 24.80% | 1,720.72 |
| Combined −20 bn, 1.5× errors, 10% tails | 41.62% | 20.86% | 37.52% | 1,405.57 |

Diagnostic endpoints: calendar bridge alone implies 67.19% bullseye/2,031.27 displayed coins; empirical fallback alone only 17.98%/790.93 at 946. These endpoints are not weighted equally or presented as likely states. They show that my forecast depends heavily on a current calendar forecast actually adding information. Under stressed centers the preferred answer shifts to 926/966; doubling the fallback produces 943 and doubling downside weight 942. Forecast reliability is therefore **moderate at best**, with probability uncertainty high.

### What changed and what could still overturn it

Yesterday's research had no supported final center and a material persistence-versus-experiment conflict. A fresh specialist target-date forecast now supports the **mid-940s neighborhood**. The new law supplies explicit, reproducible uncertainty rather than silently declaring the professional point accurate. No full calibration improvement is claimed.

Before my intended submission, a genuinely available primary DTS close materially different from Wrightson's reanchoring would warrant an updated bridge. A confirmed net financing change, special disbursement, buyback settlement or new forecaster vintage of approximately 10 bn is a review trigger. Tomorrow's H.4.1 may occur after lock and must not be used retrospectively. October 22/23 settlements remain outside the October 21 target. Exact official lock and correction conventions remain unverified.

No further participant assumptions are requested: this analytical version owns its weights, tails, regime definitions and proposal. I may challenge them, but nothing has been written to official numerical state.

#### Interpreting robustness diagnostics

The very low 17.98% bullseye case at 946 is the **100% unconditional-persistence diagnostic**, not a plausible base stress with the professional calendar forecast still incorporated. It entirely discards the newly available target-date financing forecast. Its comparison population has only six overlapping cash changes and unlike calendar positioning; it is weak evidence for rejecting the mid-940s center. The current model already assigns a 15% fallback component, and doubling it to 30% is a credible adverse sensitivity: bullseye remains 50.31%. A maximin/regret procedure that treats the 100% fallback endpoint as equally credible can pull the answer downward (for example toward 919/940). That is a robustness objective driven by a low-credibility diagnostic endpoint, not evidence that those are better physical forecasts. Compare robustness across the substantive stresses separately from these diagnostic extremes, and preserve their differing credibility rather than blindly taking the minimum.

### Final-check update

October 13 official DTS closing cash 920.214 bn replaces the stale fallback origin. Answer 947 supersedes 946, while the specialist October 21 cash anchor remains 949. Full updated distribution and genuine rerun are in oct14_2026_v2. Two-week historical changes on an eight-day target horizon remain an uncalibrated conservative fallback.

### Outcome and allocation review: 21 October 2026

At the reviewed model answer 947, the bullseye estimate was 59.58%; the lowest retained stress estimate was 30.25%. These are uncalibrated model estimates. My final entry and outcome are listed below.

### Target release: 22 October 2026

The dated Federal Reserve H.4.1 release reports the **Wednesday 21 October TGA level 945,153 million dollars**, or 945.153 billion, resolving to **945** under the nearest-billion rule. The weekly average 952,002 million is a different column and is not the target. The forecast of 947 falls within the ±28 bullseye band. My final entry and competition payout are recorded below. [Federal Reserve release](https://www.federalreserve.gov/releases/h41/20261022/).

## Saved model results

| Saved version | Proposed answer | Bullseye | Partial only | Miss |
|---|---:|---:|---:|---:|
| oct14_2026_v1 | 946 | 57.7% | 19.7% | 22.6% |
| oct14_2026_v2 | 947 | 59.6% | 19.4% | 21.0% |

These estimates describe the saved model proposals, not calibrated success rates. Percentages are rounded for display; exact scores remain in [model_output.json](model_output.json).

## Final entry and outcome

| Forecast | Actual | Confidence / 100 | Stake | Net coins | Outcome |
|---:|---:|---:|---:|---:|---|
| 947 | 945 | 60 | 1,250 | +1,875 | bullseye |

## Files

- [Model inputs](model_inputs.json)
- [Saved model outputs](model_output.json)
- [Model code](model.py)

[Round overview](../../summary.md)

### Source calculations

The source recipe and input files for each version are listed in [model_inputs.json](model_inputs.json). Use the [source runner](../../../../scripts/run_source_model.py) to copy them to a fresh output directory and run the calculation. `model.py` reconstructs and scores the saved law.
