# Q01: US durable goods headline orders MoM

## Question and resolution

On Tuesday, October 27, the US Census Bureau will publish its advance report on durable goods orders for September. What will be the official month-on-month percentage change in new orders for manufactured durable goods?

Resolves on the headline month-on-month percentage change in new orders for manufactured durable goods as first published in the Census Bureau’s advance report on October 27. Later revisions do not change the result.

Answer in percentage points, to 1 decimal place. Bullseye tolerance: ±0.9; partial tolerance: ±1.5, in the same units. The partial band includes bullseyes; “partial only” excludes them.

At the displayed 1,000-coin reference stake: 2,500 coins for a bullseye, 1,750 for a partial payout and 0 for a miss. The [saved definition](../../questions.json) records the full wording and accounting qualifications.

## Research and model

I combined a vendor forecast-error kernel with an aircraft-upside scenario for durable goods orders. The bullseye-oriented answer differs from the return-focused answer. Nine errors and uncertain aircraft-to-dollar conversion leave substantial model risk.

### Exact target and settlement

Input: Enter your prediction to one decimal place; the figure may be positive or negative, e.g., 1.2% or -0.8% Unit: **percentage_points**. See the [question definitions](../../questions.json).

Bullseye ±0.9; partial ±1.5, inclusive under the working scoring implementation. At 1000 coins: bullseye 2500, partial 1750, miss 0 displayed coins. Scaling/gross-return planning is conditional on earlier observed settlements; Round 3 preview sliders were not changed. I assigned no value to unspecified bonuses. How confident are you that your forecast lands within ±1.5%? I did not model any separate confidence-scoring bonus.

### Facts and current evidence

The latest Census advance report puts August headline orders at $338.6 bn, unchanged month on month. The current vendor forecast anchor is −0.2%; it is a vendor point estimate with an unrecovered survey cutoff, not a verified broad consensus. September aircraft-order headlines imply upside, but order counts cannot be converted directly into seasonally adjusted Census dollar bookings.

### Model, scenario averaging and base rate

Nine actual-minus-calendar-forecast errors form an empirical kernel law. A 70% vendor-anchor branch at −0.2 and 30% aircraft-upside branch at +2.0 average all paths. The aircraft weight and dollar translation are judgments. Alternative vendor errors, broader dispersion and aircraft-dominant weights are preserved. The best bullseye answer differs from the return-focused −0.2%.

The numerical scenarios, outcome masses and assumptions are retained in [model_inputs.json](model_inputs.json) and [model_output.json](model_output.json). All paths are averaged; a most-likely-path selection is not used. Tail handling, support and normalization are preserved in the recipe. Scenario probabilities are not presented as measured chances that the entire model is wrong.

### Proposal and answer comparison

**Answer 0.1; confidence 64/100; proposed coins 2500.** Central bullseye 50.81%; partial-only 12.77%; miss 36.42%. Outside bullseye 49.19%. Confidence maps to rounded partial-or-better 63.58%, because that is the displayed event, not proprietary ex-post accuracy.

Best central bullseye answer 0.1; return-focused answer-0.2. Final choice uses a stress-floor tie break only within 0.25 percentage point of the best bullseye candidate. The declared grid is[-10, 12, 0.1] with 221 candidates, fully scored. This is best among evaluated candidates, not a global-domain proof. Candidate scores are retained in the [model outputs](model_output.json). Outcome moments and reference payout variance are retained in analysis; approximate tail bucketing is disclosed.

Across the central and declared stress laws at this answer: bullseye 31.2–65.3%; partial-only 12.8–17.3%; miss 21.1–52.9%. Stress ranges are sensitivity bounds, not confidence intervals. Expected displayed return at 1000 is 1493.80; expected gross-assumption net 493.80. The portfolio comparison is in the [round allocation](../../allocation.json).

### Arguments against, gaps and reliability

Only nine errors, unarchived forecast publication times and imperfect aircraft recognition make the central 50.8% bullseye estimate fragile. Historical forecast errors are descriptive, not a validated horizon-matched probability calibration. Avoid treating the extra decimal places in computed probabilities as certainty.

Source assessment: PRIMARY latest actual; SECONDARY vendor point/errors; LOW aircraft-to-dollar mapping; HIGH model risk. Descriptive actual-minus-vendor forecast errors. Historical snapshot publication times not recovered; no validated current-horizon calibration. Reproduction establishes numerical agreement only, not predictive calibration. 

### Catalysts and substantive update history

Census first advance September release October 27 at 08:30 EDT; subsequent factory-orders revisions do not settle this target. Boeing results later that morning are not an earlier signal for the Census release.

21 October initial packagev 1: complete first research and scenario/candidate review. Final 21 October sweep: no acquired evidence justified a numerical version change; relevant inaccessible or stale sources remain coverage limitations, not a successful all-clear.

### Sources

- [https://www.census.gov/manufacturing/m3/adv/pdf/durgd.pdf](https://www.census.gov/manufacturing/m3/adv/pdf/durgd.pdf)
- [https://www.tipranks.com/calendars/economic/durable-goods-orders-mom-76](https://www.tipranks.com/calendars/economic/durable-goods-orders-mom-76)
- [https://www.forexfactory.com/calendar/349-us-durable-goods-orders-mm](https://www.forexfactory.com/calendar/349-us-durable-goods-orders-mm)
- [https://tradingeconomics.com/united-states/durable-goods-orders](https://tradingeconomics.com/united-states/durable-goods-orders)

The numerical inputs are retained with each model version. Public source URLs may change.

## Saved model results

| Saved version | Proposed answer | Bullseye | Partial only | Miss | Status |
|---|---:|---:|---:|---:|---|
| oct21_2026_v1 | 0.1 | 50.8% | 12.8% | 36.4% | saved proposal |

These are estimates for the saved model proposals. They were not recalculated at my final entry; displayed percentages may not sum to 100% after rounding.

## Final entry and outcome

| Forecast | Actual | Confidence / 100 | Stake | Net coins | Outcome |
|---:|---:|---:|---:|---:|---|
| 0.1 | 1.8 | 64 | 2,500 | -2,500 | miss |

## Files

- [Model inputs](model_inputs.json)
- [Saved model outputs](model_output.json)
- [Model code](model.py)

[Round overview](../../summary.md)

### Source calculations

The source recipe and input files for each version are listed in [model_inputs.json](model_inputs.json). Use the [source runner](../../../../scripts/run_source_model.py) to copy them to a fresh output directory and run the calculation. `model.py` reconstructs and scores the saved law.
