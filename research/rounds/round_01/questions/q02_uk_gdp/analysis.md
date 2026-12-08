# Q02: UK monthly GDP growth

## Question and resolution

On Thursday, October 15 2026, the Office for National Statistics will publish its GDP monthly estimate for August. What will be the official month-on-month percentage change in UK GDP reported for August?

Headline August GDP month-on-month percentage change; first publication, ignoring later revisions.

Answer in percentage points, to 1 decimal place. Bullseye tolerance: ±0.11; partial tolerance: ±0.2, in the same units. The partial band includes bullseyes; “partial only” excludes them.

At the displayed 1,000-coin reference stake: 2,500 coins for a bullseye, 1,750 for a partial payout and 0 for a miss. The [saved definition](../../questions.json) records the full wording and accounting qualifications.

## Research and model

I compared reported monthly GDP outcomes using a discrete predictive law and alternative assumptions. The small first-release sample and judgmental mixture weights limit how precisely its probabilities can be interpreted.

### Exact target and resolved identifier

**OFFICIAL FACT: question YAML:** First-published headline August 2026 UK GDP monthly percentage change, signed one-decimal answer; ONS release scheduled 15 October 2026 07:00 BST (06:00 UTC). Bullseye distance ≤0.11 percentage points; partial-only distance >0.11 and ≤0.20. Reference-stake displayed amounts 2500/1750/0 at 1000 coins. Scaling, gross/profit semantics and confidence scoring were not established.

**OBSERVED EVIDENCE:** ONS identifies **MGDP/ECYX** as “Gross Value Added - Monthly (period on period growth) : CVM SA.” ECY2 is the corresponding monthly **index rounded to one decimal**, not the growth field. Both currently have release vintage 11 September 2026 and next release 15 October 2026. These exact primary series pages close the prior field-identifier gap without depending on a workbook download: [ECYX](https://www.ons.gov.uk/economy/grossdomesticproductgdp/timeseries/ecyx/mgdp), [ECY2](https://www.ons.gov.uk/economy/grossdomesticproductgdp/timeseries/ecy2/mgdp).

Resolution uses the first August headline in the dated bulletin, cross-checked against **August ECYX in the October 15 vintage**. It is not quarterly balanced GDP, three-month growth, annual growth or nominal GDP. The conceptual growth denominator is **July output in the same October 15 vintage**, not July's September 11 first-published index. Rounded ECY2 values cannot reliably reconstruct ECYX; take the published headline/growth series. July can be revised while August is first published. The [July bulletin](https://www.ons.gov.uk/economy/grossdomesticproductgdp/bulletins/gdpmonthlyestimateuk/july2026) announces that the entire series is open for revisions in October. The [September 30 quarterly accounts](https://www.ons.gov.uk/economy/grossdomesticproductgdp/bulletins/quarterlynationalaccounts/apriltojune2026) already incorporate Blue Book 2026 changes, revised seasonal adjustment and industry weights.

**ANALYTICAL DECISION:** Forecast reported growth directly. A precise pre-release August/July level bridge is unnecessary for this method; the unreleased October denominator remains unknown but is represented as uncertainty. The quarterly webpage does not expose a complete indicative monthly path. I do not substitute quarterly balanced levels for the missing monthly path or claim to have acquired it.

### Current view

**ANALYTICAL JUDGMENT:** Propose **+0.1% m/m**. The physical distribution below has mean +0.1253, median +0.1, positive-growth probability 63.56%, and 5th–95th percentiles −0.2 to +0.5. These are outputs of the declared empirical/scenario mixture, not estimated calibration or a professional consensus distribution. Forecast reliability is **low-to-moderate**; the exact band probability is substantially sensitive to judgment weights.

For +0.1: **53.72% bullseye, 20.59% partial-only, 25.69% miss**. Conditional on my mixture, the reference-stake probability-weighted displayed amount is 1703.36 coins. This is not gross return, profit, arbitrary-stake EV, confidence or a staking instruction.

### Evidence and weighting

| Evidence family | Verified observed information | Target fitness / use |
|---|---|---|
| ONS retail, published September 18 | August volume +0.5% after July −0.5% | Hard component evidence; supports modest growth, aggregate mapping limited. [Source](https://www.ons.gov.uk/businessindustryandtrade/retailindustry/bulletins/retailsales/august2026) |
| S&P August flash PMI, August 21 | Composite 52.5 vs July 52.2; stronger services and softer manufacturing momentum; roughly 0.3% **quarterly** GDP indicated | Directional proxy, not monthly 0.3%. Counts as one PMI family, not several independent forecasts. [Source](https://www.spglobal.com/market-intelligence/en/news-insights/research/2026/08/uk-flash-pmi-signals-stronger-economic-growth-and-improved-confidence-in-august) |
| ONS BICS, September 24 | 28% reported lower August turnover, +6 pp vs July; similar August 2025; wave September 7–20 | Downside breadth check; nominal turnover, voluntary survey, no mechanical real-GVA mapping. [Source](https://www.ons.gov.uk/businessindustryandtrade/business/businessservices/bulletins/businessinsightsandimpactontheukeconomy/24september2026) |
| NIESR, September 11 | Q3 forecast 0.7%; expects more subdued August/September | Professional quarterly proxy only; public page lacks exact August estimate. Full restricted report not accessed. [Source](https://niesr.ac.uk/publications/growth-surprises-risks-remain) |
| S&P September flash, September 23 | Composite 51.7 vs August 52.5; Q3 signal 0.2% | Later reference month; weaker contextual evidence, useful against extrapolating July. [Source](https://www.spglobal.com/market-intelligence/en/news-insights/research/2026/09/uk-flash-pmi-signals-slower-growth-and-rising-inflation-in-september) |
| Prior preserved research | Construction PMI44.3, final services 52.5, manufacturing 51.7 | Retained provenance; final provider releases not freshly reacquired. Directional context only, zero separate numerical likelihood or fitted coefficient. |

**SOURCE-WEIGHT JUDGMENT:** Historical first-release outcomes anchor 60%; a single combined current-indicator scenario contributes 30%; broad Blue Book/unknown reserve contributes 10%. This is a mixture, not independent likelihood multiplication. Retail, PMI, July data, NIESR and BICS share underlying activity information. None receives fictitious contributor weights or a universal quality score.

**CONSENSUS UNKNOWN:** Searches on October 7 for the exact August 2026 m/m Reuters/provider poll did not acquire an eligible value, timestamp, contributor count or provenance. Official `consensus_forecast_published:true` does not identify a number or establish pre-lock availability. Consensus has **zero numerical weight**. A quarterly NIESR forecast, prior July consensus or a calendar's stale forecast is not an exact August survey. This is an accepted information limitation rather than an endless implementation blocker. No poll has been fabricated.

**MARKET-IMPLIED EXPECTATIONS:** No exact-target traded monthly-GDP probability contract or defensible risk-neutral-to-physical mapping was acquired. Gilts/sterling/rate pricing respond to inflation and policy as well as growth; no physical GDP probabilities are inferred from them.

### Base rate, real calculations and rejected complexity

The preserved first-release extraction has **18 successful monthly records of 31 requested**, January 2024–June 2025; later failures were mainly HTTP 429. Their unconditional mean is +0.1222. This is a limited available-archive prior, not a complete random sample, not a current revised series, and not actual-minus-survey errors. Its headlines, publication dates, URLs, original access times and hashes are preserved in [preserved-baseline-snapshot.json](source_models/desktop_20261007_v1/preserved-baseline-snapshot.json) and `calculation-results.json`.

The existing seven-days-before-release expanding-origin exercise has 12 common folds: zero MAE 0.2083/RMSE 0.2566; persistence 0.3000/0.3536; recent-three mean 0.2417/0.2861; expanding mean 0.2212/0.2550. My real audit recomputes every prediction from its stated available first-release training inputs; all 12 pass. Seven days is a research proxy, not the actual competition lock. No new model-performance claim follows. Zero remains a credible comparator; extrapolating July+0.4 is rejected. No PMI regression, annual-revision estimator or survey-error model has been run; the sample and vintage coverage do not justify asserting superiority from extra complexity.

### Predictive distribution construction

**ASSUMPTION/JUDGMENT, fully reproducible:** Let H be uniform over the 18 preserved first-release outcomes. Apply independent grid kernel K with P(−0.1)=0.2, P(0)=0.6, P(+0.1)=0.2. This smooths an extremely small discrete archive and acknowledges modest month/measurement variation; it is not an estimated residual kernel. Current component S assigns masses 0.20/0.35/0.30/0.15 to 0.0/+0.1/+0.2/+0.3. That scenario reflects retail/services improvement, payback from July, construction/turnover weakness and unobserved production/public services; no precision beyond these broad scenarios is claimed.

Tail component G is two-sided geometric on the 0.1 grid: outcome 0.1+0.1k has mass `(1−q)/(1+q)*q^abs(k)`, integer k, **q=0.8**. Its mean is 0.1 and SD≈0.632 pp. The actual mixture is **0.60(H+K)+0.30S+0.10G**. G allocates nonzero mass outside the old −0.3/+0.5 support, including exceptional annual-revision/measurement/activity surprises. It is explicitly judgmental widening; there is no claim that 10% or q = 0.8 is empirically calibrated. Extremely remote impossible negative growth below−100% can be absorbed at−100 without any consequential band effect; implementation tail buckets represent remote mass and never treat the central table as all support.

The saved central outcome table covers−1.0 to+1.0 with **0.9783% probability outside it**. Exact geometric CDF/tail sums are retained; implementation finite tail buckets preserve total probability and all candidate bands in the declared candidate range. The previous mixture's hard support and unsupported precision are superseded. Exact probabilities and all outcome masses live in the [model inputs](model_inputs.json) and source calculation.

| Answer | Bullseye | Partial only | Miss |
|---:|---:|---:|---:|
|0.0|47.21%|21.12%|31.66%|
|**0.1**|**53.72%**|**20.59%**|**25.69%**|
|0.2|46.71%|26.12%|27.16%|
|0.3|36.34%|24.73%|38.93%|

For one-decimal outcomes, bullseye is answer−0.1/answer/answer+0.1; partial-only answer±0.2. This implements the official 0.11 and 0.20 inclusive distances exactly. Finite Decimal classification was cross-checked against analytic probabilities. Candidate 0.1 has the highest displayed amount among the explicit candidates; this is a comparison, not an allocation optimizer.

**Sensitivity at 0.1:** Empirical-only bullseye 42.22%; more-base-rate weights 80/10/10 yield 45.17%; more-current-signal 40/50/10 yield 62.28%; double-tail 50/30/20 yield 52.39%. Thus practical bullseye reliability is closer to a broad 45–62% sensitivity range than confidence in 53.72%. The central point remains a defensible compromise, but exact probability digits are for reproducibility.

### Arguments, catalysts and acceptance

Higher: retail rebound, expanding services/tech/travel, positive manufacturing survey signal and NIESR's stronger Q3 view. Lower: July concentrated gains can unwind; weak construction and turnover; energy costs; public services and non-manufacturing production poorly observed; annual revisions can change the previous-month base. Blue Book can move the headline either way; it is not automatically negative.

Information cutoff is the run timestamp on October 7. Exact official lock remains unconfirmed; documents only describe approximate October 8 midnight. No data later than this research cutoff are used. October 8 BICS stays **excluded**, as instructed in prior research. Any genuinely eligible poll or correction discovered before verified lock triggers research review; an acquired median≥0.1 pp from 0.1 is a material new signal but is not mechanically substituted. An exact poll without historical errors changes center/scenarios only with explicit judgment and renewed version review. October 15 GDP/components are post-lock resolution, not forecast inputs; October 30 Blue Book revisions cannot replace the first headline outcome.

### Model revisions

October 6 proposal 0.1 and its mass table are preserved. October 7 follow-up had declined a numerical revision because of missing survey/identifier/artifact and unjustified tails. This completion resolves identifier/artifact/denominator method, accepts missing consensus explicitly, and replaces uncertainty with a reproducible mixture. The original +0.3 band arithmetic 41/29/30 was correct for its old table; the proposed 42% correction was wrong. That does not rescue the old table's unjustified narrow support.

### Answer comparison and retained stresses

At my reviewed answer, the saved bullseye estimate was 53.72%; the lowest retained stress estimate was 42. These estimates were not calibrated frequencies.

The earlier rejected law assigned the following masses. Its narrow support lacked a defensible tail model:

| Outcome | Probability |
|---:|---:|
| -0.3 | 0.01 |
| -0.2 | 0.03 |
| -0.1 | 0.08 |
| 0.0 | 0.18 |
| 0.1 | 0.28 |
| 0.2 | 0.24 |
| 0.3 | 0.12 |
| 0.4 | 0.05 |
| 0.5 | 0.01 |

## Saved model results

| Saved version | Proposed answer | Bullseye | Partial only | Miss |
|---|---:|---:|---:|---:|
| desktop_20261007_v1 | 0.1 | 53.7% | 20.6% | 25.7% |

These estimates describe the saved model proposals, not calibrated success rates. Percentages are rounded for display; exact scores remain in [model_output.json](model_output.json).

## Final entry and outcome

| Forecast | Actual | Confidence / 100 | Stake | Net coins | Outcome |
|---:|---:|---:|---:|---:|---|
| 0.1 | .1 | 55 | 500 | +750 | bullseye |

## Files

- [Model inputs](model_inputs.json)
- [Saved model outputs](model_output.json)
- [Model code](model.py)

[Round overview](../../summary.md)

### Source calculations

The source recipe and input files for each version are listed in [model_inputs.json](model_inputs.json). Use the [source runner](../../../../scripts/run_source_model.py) to copy them to a fresh output directory and run the calculation. `model.py` reconstructs and scores the saved law.
