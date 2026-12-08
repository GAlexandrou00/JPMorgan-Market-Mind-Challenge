# Q05: US payroll combined August September revision

## Question and resolution

Each US jobs report restates the two previous months as more data arrives. The report published on Friday, November 6 will revise the payroll gains previously reported for August and September. What will be the combined net revision to those two months, in thousands of jobs?

Resolves on the net two-month revision to nonfarm payrolls (August and September combined) as stated in the BLS Employment Situation release of November 6, in thousands.

Answer in thousands of jobs, as a whole number. Bullseye tolerance: ±11; partial tolerance: ±35, in the same units. The partial band includes bullseyes; “partial only” excludes them.

At the displayed 1,000-coin reference stake: 3,000 coins for a bullseye, 2,000 for a partial payout and 0 for a miss. The [saved definition](../../questions.json) records the full wording and accounting qualifications.

## Research and model

I reconstructed paired payroll revisions from first, second and third published values. Each observation adds the older month’s second revision to the newer month’s first revision. Rolling comparisons support checking a median baseline, while the remaining dispersion is large.

### Exact target and settlement

Input: Enter your prediction as a whole number of thousands; negative if revised down, e.g., -45 or 30 Unit: **thousands_of_jobs**. See the [question definitions](../../questions.json).

Bullseye ±11; partial ±35, inclusive under the working scoring implementation. At 1000 coins: bullseye 3000, partial 2000, miss 0 displayed coins. Scaling/gross-return planning is conditional on earlier observed settlements; Round 3 preview sliders were not changed. I assigned no value to unspecified bonuses. How confident are you that your forecast lands within ±35? I did not model any separate confidence-scoring bonus.

### Facts and current evidence

The September employment release reported 29k new jobs and revised July/August down by 60k combined. That is context, not the answer: the contest concerns the next ordinary revisions to August and September together. Current August is 133k. The November release’s explicit combined-revision wording is authoritative.

### Model, scenario averaging and base rate

49 paired same-release revision events since 2022 are reconstructed from BLS first/second/third-published columns; 29 are since 2024. The calculation adds the older month’s second revision to the newer month’s first revision. February benchmark-release pairs and missing shutdown cases are excluded. The empirical kernel bandwidth is 23.47k. Thirty-one rolling folds favor a rolling median over zero in MAE 55.0k versus 64.2k, but dispersion is large.

The numerical scenarios, outcome masses and assumptions are retained in [model_inputs.json](model_inputs.json) and [model_output.json](model_output.json). All paths are averaged; a most-likely-path selection is not used. Tail handling, support and normalization are preserved in the recipe. Scenario probabilities are not presented as measured chances that the entire model is wrong.

### Proposal and answer comparison

**Answer -30; confidence 40/100; proposed coins 250.** Central bullseye 13.50%; partial-only 26.36%; miss 60.15%. Outside bullseye 86.50%. Confidence maps to rounded partial-or-better 39.85%, because that is the displayed event, not proprietary ex-post accuracy.

Best central bullseye answer-25; return-focused answer-40. Final choice uses a stress-floor tie break only within 0.25 percentage point of the best bullseye candidate. The declared grid is[-350,200, 1] with 551 candidates, fully scored. This is best among evaluated candidates, not a global-domain proof. Candidate scores are retained in the [model outputs](model_output.json). Outcome moments and reference payout variance are retained in analysis; approximate tail bucketing is disclosed.

Across the central and declared stress laws at this answer: bullseye 9.0–14.3%; partial-only 17.7–26.4%; miss 60.0–73.3%. Stress ranges are sensitivity bounds, not confidence intervals. Expected displayed return at 1000 is 932.07; expected gross-assumption net-67.93. The portfolio comparison is in the [round allocation](../../allocation.json).

### Arguments against, gaps and reliability

Annual benchmark revisions are a different object. A2026 birth/death methodology break, response rates and correlated revisions can invalidate stationary histories. The narrow±11k bullseye captures little mass: −30k is an answer around the modal region, not a strong-confidence call.

Source assessment: PRIMARY exact-vintage columns; modest sample; substantial regime risk and weak bullseye opportunity. Paired revision columns retain within-release dependence. Excludes February benchmark pairs and shutdown missing values. No annual benchmark error used as ordinary monthly revision. Reproduction establishes numerical agreement only, not predictive calibration. 

### Catalysts and substantive update history

Employment Situation November 6 at 08:30 EST; use the first published combined August/September ordinary revision, not later revised history.

21 October initial packagev 1: complete first research and scenario/candidate review. Final 21 October sweep: no acquired evidence justified a numerical version change; relevant inaccessible or stale sources remain coverage limitations, not a successful all-clear.

### Sources

- [https://www.bls.gov/web/empsit/cesnaicsrev.htm](https://www.bls.gov/web/empsit/cesnaicsrev.htm)
- [https://www.bls.gov/news.release/empsit.nr0.htm](https://www.bls.gov/news.release/empsit.nr0.htm)
- [https://www.dol.gov/newsroom/economicdata/empsit_10022026.pdf](https://www.dol.gov/newsroom/economicdata/empsit_10022026.pdf)

The numerical inputs are retained with each model version. Public source URLs may change.

## Saved model results

| Saved version | Proposed answer | Bullseye | Partial only | Miss | Status |
|---|---:|---:|---:|---:|---|
| oct21_2026_v1 | -30 | 13.5% | 26.4% | 60.1% | saved proposal |

These are estimates for the saved model proposals. They were not recalculated at my final entry; displayed percentages may not sum to 100% after rounding.

## Final entry and outcome

| Forecast | Actual | Confidence / 100 | Stake | Net coins | Outcome |
|---:|---:|---:|---:|---:|---|
| -30 | 84 | 40 | 250 | -250 | miss |

## Files

- [Model inputs](model_inputs.json)
- [Saved model outputs](model_output.json)
- [Model code](model.py)

[Round overview](../../summary.md)

### Source calculations

The source recipe and input files for each version are listed in [model_inputs.json](model_inputs.json). Use the [source runner](../../../../scripts/run_source_model.py) to copy them to a fresh output directory and run the calculation. `model.py` reconstructs and scores the saved law.
