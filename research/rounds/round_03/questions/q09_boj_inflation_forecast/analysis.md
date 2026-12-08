# Q09: BoJ median FY2027 core CPI forecast

## Question and resolution

On Friday, October 30, the Bank of Japan concludes its policy meeting and publishes its quarterly Outlook Report, which includes the policy board’s own inflation forecasts. What will the Bank publish as the median board forecast for core CPI (excluding fresh food) in fiscal year 2027?

Resolves on the median of policy board members’ forecasts for the year-on-year change in CPI (all items less fresh food) for fiscal 2027, as stated in the forecast table of the Bank of Japan’s October 2026 Outlook for Economic Activity and Prices, published October 30.

Answer in percentage points, to 1 decimal place. Bullseye tolerance: ±0.09; partial tolerance: ±0.15, in the same units. The partial band includes bullseyes; “partial only” excludes them.

At the displayed 1,000-coin reference stake: 2,500 coins for a bullseye, 1,750 for a partial payout and 0 for a miss. The [saved definition](../../questions.json) records the full wording and accounting qualifications.

## Research and model

I used a discrete inflation forecast law around the reported policy signal with a broader contamination component. With one-decimal publication and a ±0.09 bullseye band, the bullseye effectively requires the exact tenth. The source does not establish the scenario probabilities.

### Exact target and settlement

Input: Enter your prediction to one decimal place, e.g., 1.9% Unit: **percentage_points**. See the [question definitions](../../questions.json).

Bullseye ±0.09; partial ±0.15, inclusive under the working scoring implementation. At 1000 coins: bullseye 2500, partial 1750, miss 0 displayed coins. Scaling/gross-return planning is conditional on earlier observed settlements; Round 3 preview sliders were not changed. I assigned no value to unspecified bonuses. How confident are you that your forecast lands within ±0.15%? I did not model any separate confidence-scoring bonus.

### Facts and current evidence

July’s BoJ median FY2027 core CPI forecast is 2.4%. Reuters’October 20 report, based on four sources, says a minor upward revision is under consideration because energy pressure may persist. It gives no numeric replacement. October 21 Himino commentary supports continued inflation vigilance but does not itself identify the target median.

### Model, scenario averaging and base rate

The judgmental main discrete law over 2.2..2.8 assigns 1, 2, 28, 44, 18, 5, 2 percent, then retains 2% broader contamination over 1.5, 2.0, 3.0, 3.5. This is not a likelihood estimated from the anonymous-source report. Unchanged-dominant, stronger-upward and source-unreliable alternatives preserve competing readings. With±0.09 bullseye and one-decimal publication, the bullseye effectively requires exactly 2.5.

The numerical scenarios, outcome masses and assumptions are retained in [model_inputs.json](model_inputs.json) and [model_output.json](model_output.json). All paths are averaged; a most-likely-path selection is not used. Tail handling, support and normalization are preserved in the recipe. Scenario probabilities are not presented as measured chances that the entire model is wrong.

### Proposal and answer comparison

**Answer 2.5; confidence 88/100; proposed coins 2500.** Central bullseye 43.12%; partial-only 45.08%; miss 11.80%. Outside bullseye 56.88%. Confidence maps to rounded partial-or-better 88.20%, because that is the displayed event, not proprietary ex-post accuracy.

Best central bullseye answer 2.5; return-focused answer 2.5. Final choice uses a stress-floor tie break only within 0.25 percentage point of the best bullseye candidate. The declared grid is[0, 5, 0.1] with 51 candidates, fully scored. This is best among evaluated candidates, not a global-domain proof. Candidate scores are retained in the [model outputs](model_output.json). Outcome moments and reference payout variance are retained in analysis; approximate tail bucketing is disclosed.

Across the central and declared stress laws at this answer: bullseye 24.5–43.1%; partial-only 39.2–58.8%; miss 11.8–36.3%. Stress ranges are sensitivity bounds, not confidence intervals. Expected displayed return at 1000 is 1866.90; expected gross-assumption net 866.90. The portfolio comparison is in the [round allocation](../../allocation.json).

### Arguments against, gaps and reliability

The source report can be wrong, the Board median may not move, and energy effects may be assigned mainly to a nearer fiscal year. FY2027 is April 2027–March 2028, not calendar 2027. The broad 88% confidence setting reflects partial coverage of 2.4/2.5/2.6, while bullseye is only 43%. No unlegislated food-tax cut is assumed.

Source assessment: PRIMARY prior median; DIRECT Reuters original reporting but anonymous; numeric PMF/weights judgmental and uncalibrated. Explicit judgmental discrete forecast-of-forecast law, anchored in July table and Oct 20 Reuters sources. Not a surveyed numeric consensus or calibrated transition probability. Reproduction establishes numerical agreement only, not predictive calibration. 

### Catalysts and substantive update history

BoJ October Outlook October 30 around Tokyo midday; exact publication time not confirmed. Yen/energy moves and further authentic Board guidance before the meeting could shift the distribution.

21 October initial packagev 1: complete first research and scenario/candidate review. Final 21 October sweep: no acquired evidence justified a numerical version change; relevant inaccessible or stale sources remain coverage limitations, not a successful all-clear.

### Sources

- [https://www.boj.or.jp/en/mopo/outlook/highlight/ten202607.htm](https://www.boj.or.jp/en/mopo/outlook/highlight/ten202607.htm)
- [https://www.marketscreener.com/news/bank-of-japan-may-raise-inflation-forecast-stand-pat-on-rates-sources-say-ce785cdbd188f526](https://www.marketscreener.com/news/bank-of-japan-may-raise-inflation-forecast-stand-pat-on-rates-sources-say-ce785cdbd188f526)
- [https://uk.marketscreener.com/news/boj-s-himino-signals-readiness-to-raise-borrowing-costs-ce785cd8df8ef22d](https://uk.marketscreener.com/news/boj-s-himino-signals-readiness-to-raise-borrowing-costs-ce785cd8df8ef22d)

The numerical inputs are retained with each model version. Public source URLs may change.

## Saved model results

| Saved version | Proposed answer | Bullseye | Partial only | Miss | Status |
|---|---:|---:|---:|---:|---|
| oct21_2026_v1 | 2.5 | 43.1% | 45.1% | 11.8% | saved proposal |

These are estimates for the saved model proposals. They were not recalculated at my final entry; displayed percentages may not sum to 100% after rounding.

## Final entry and outcome

| Forecast | Actual | Confidence / 100 | Stake | Net coins | Outcome |
|---:|---:|---:|---:|---:|---|
| 2.5 | 2.6 | 88 | 2,500 | +1,875 | partial only |

## Files

- [Model inputs](model_inputs.json)
- [Saved model outputs](model_output.json)
- [Model code](model.py)

[Round overview](../../summary.md)

### Source calculations

The source recipe and input files for each version are listed in [model_inputs.json](model_inputs.json). Use the [source runner](../../../../scripts/run_source_model.py) to copy them to a fresh output directory and run the calculation. `model.py` reconstructs and scores the saved law.
