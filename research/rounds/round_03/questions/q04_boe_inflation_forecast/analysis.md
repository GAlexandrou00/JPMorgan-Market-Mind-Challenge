# Q04: BoE modal CPI forecast 2027 Q4

## Question and resolution

On Thursday, November 5, the Bank of England announces its interest rate decision and publishes its Monetary Policy Report, which contains the Bank’s own forecasts. What will the Bank project for CPI inflation in the fourth quarter of 2027 in its central forecast?

Resolves on the modal projection for four-quarter CPI inflation in 2027 Q4, conditioned on market interest rate expectations, as stated in the forecast table of the Bank of England’s November 2026 Monetary Policy Report published November 5.

Answer in percentage points, to 1 decimal place. Bullseye tolerance: ±0.06; partial tolerance: ±0.2, in the same units. The partial band includes bullseyes; “partial only” excludes them.

At the displayed 1,000-coin reference stake: 3,000 coins for a bullseye, 2,000 for a partial payout and 0 for a miss. The [saved definition](../../questions.json) records the full wording and accounting qualifications.

## Research and model

I averaged faster-disinflation, modest-persistence and persistent-inflation regimes on the reported one-decimal grid. Complete alternative laws expose uncertainty in the weights; the central probabilities are judgmental.

### Exact target and settlement

Input: Enter your prediction to one decimal place, e.g., 2.1% Unit: **percentage_points**. See the [question definitions](../../questions.json).

Bullseye ±0.06; partial ±0.2, inclusive under the working scoring implementation. At 1000 coins: bullseye 3000, partial 2000, miss 0 displayed coins. Scaling/gross-return planning is conditional on earlier observed settlements; Round 3 preview sliders were not changed. I assigned no value to unspecified bonuses. How confident are you that your forecast lands within ±0.2%? I did not model any separate confidence-scoring bonus.

### Facts and current evidence

The July BoE report modal 2027 Q4 CPI projection is 2.1%. A September BoE speech raised the nearer Q1 2027 outlook to 4.2%; that is a different horizon and cannot simply replace the target. The contest forecasts the Bank’s November conditional projection, rather than realized 2027 inflation. A21 October Treasury independent-forecast release was found, but the exact document could not be acquired in the final check, so it supplies no new numerical input.

### Model, scenario averaging and base rate

Three explicitly judgmental forecast-update regimes are averaged: 25% faster disinflation with support 1.8–2.2; 50% modest persistence 2.1–2.6; 25% persistent inflation 2.5–3.3. Discrete reported one-decimal outcomes are retained. Disinflation, persistence and wider unknown-policy alternatives alter the full law. No claimed historical calibration supports these weights.

The numerical scenarios, outcome masses and assumptions are retained in [model_inputs.json](model_inputs.json) and [model_output.json](model_output.json). All paths are averaged; a most-likely-path selection is not used. Tail handling, support and normalization are preserved in the recipe. Scenario probabilities are not presented as measured chances that the entire model is wrong.

### Proposal and answer comparison

**Answer 2.2; confidence 49/100; proposed coins 250.** Central bullseye 12.95%; partial-only 35.60%; miss 51.45%. Outside bullseye 87.05%. Confidence maps to rounded partial-or-better 48.55%, because that is the displayed event, not proprietary ex-post accuracy.

Best central bullseye answer 2.2; return-focused answer 2.3. Final choice uses a stress-floor tie break only within 0.25 percentage point of the best bullseye candidate. The declared grid is[0.5, 5, 0.1] with 46 candidates, fully scored. This is best among evaluated candidates, not a global-domain proof. Candidate scores are retained in the [model outputs](model_output.json). Outcome moments and reference payout variance are retained in analysis; approximate tail bucketing is disclosed.

Across the central and declared stress laws at this answer: bullseye 3.0–13.0%; partial-only 16.7–42.3%; miss 50.4–79.2%. Stress ranges are sensitivity bounds, not confidence intervals. Expected displayed return at 1000 is 1100.42; expected gross-assumption net 100.42. The portfolio comparison is in the [round allocation](../../allocation.json).

### Arguments against, gaps and reliability

The bullseye tolerance 0.06 percentage point effectively requires the exact published one-decimal number. Market-rate conditioning, energy futures, wages and the fiscal information set can shift the Bank’s forecast. A central answer 2.2 has only about 13% bullseye probability, despite 49% partial-or-better.

Source assessment: PRIMARY exact prior forecast and speech; LOW measured forecast-update distribution; high horizon/conditioning risk. Judgmental forecast-of-forecast law; historical revisions insufficient for calibration. Range weights are not sourced probabilities. Reproduction establishes numerical agreement only, not predictive calibration. 

### Catalysts and substantive update history

November MPR November 5 at 12:00 GMT. Autumn fiscal announcements, energy prices and the Bank’s market-curve cutoff can matter after lock.

21 October initial packagev 1: complete first research and scenario/candidate review. Final 21 October sweep: no acquired evidence justified a numerical version change; relevant inaccessible or stale sources remain coverage limitations, not a successful all-clear.

### Sources

- [https://www.bankofengland.co.uk/monetary-policy-report/2026/july-2026](https://www.bankofengland.co.uk/monetary-policy-report/2026/july-2026)
- [https://www.bankofengland.co.uk/speech/2026/september/clare-lombardelli-speech-at-the-sixth-biennial-conference-poland](https://www.bankofengland.co.uk/speech/2026/september/clare-lombardelli-speech-at-the-sixth-biennial-conference-poland)
- [https://www.gov.uk/government/collections/data-forecasts](https://www.gov.uk/government/collections/data-forecasts)

The numerical inputs are retained with each model version. Public source URLs may change.

### 22 October 2026: post-lock coverage audit

The ONS bulletin released on 21 October reports September CPI **3.5%**, core CPI 2.8% and services CPI 3.7%. Although available before lock, this primary release was not explicitly incorporated in the frozen input file or interpreted in yesterday’s note. This is a documented research-coverage gap. It is not a direct measurement of the Bank’s future 2027Q4 modal projection and does not mechanically select a replacement answer. Preserve the original model and proposal; no hindsight overwrite or new submitted forecast is made. Future final checks must reconcile each primary release due before cutoff and record its inclusion or a reason for exclusion. [ONS September CPI](https://www.ons.gov.uk/economy/inflationandpriceindices/bulletins/consumerpriceinflation/september2026).

## Saved model results

| Saved version | Proposed answer | Bullseye | Partial only | Miss | Status |
|---|---:|---:|---:|---:|---|
| oct21_2026_v1 | 2.2 | 13.0% | 35.6% | 51.5% | saved proposal |

These are estimates for the saved model proposals. They were not recalculated at my final entry; displayed percentages may not sum to 100% after rounding.

## Final entry and outcome

| Forecast | Actual | Confidence / 100 | Stake | Net coins | Outcome |
|---:|---:|---:|---:|---:|---|
| 2.2 | 4 | 49 | 250 | -250 | miss |

## Files

- [Model inputs](model_inputs.json)
- [Saved model outputs](model_output.json)
- [Model code](model.py)

[Round overview](../../summary.md)

### Source calculations

The source recipe and input files for each version are listed in [model_inputs.json](model_inputs.json). Use the [source runner](../../../../scripts/run_source_model.py) to copy them to a fresh output directory and run the calculation. `model.py` reconstructs and scores the saved law.
