# Q03: S&P 500 largest absolute daily return

## Question and resolution

The week of October 26 to 30 brings the Federal Reserve’s rate decision, results from Microsoft, Alphabet, Meta, Apple and Amazon, and the first estimate of US third-quarter GDP. What will be the largest single-day percentage move in the S&P 500, up or down, measured close to close, across the five sessions from Monday, October 26 to Friday, October 30?

Resolves on the S&P 500’s official closing levels from Friday, October 23 to Friday, October 30. The result is the largest absolute close-to-close percentage change among the five daily moves, to two decimal places, known after the close on October 30.

Answer in percentage points, to 2 decimal places. Bullseye tolerance: ±0.23; partial tolerance: ±0.4, in the same units. The partial band includes bullseyes; “partial only” excludes them.

At the displayed 1,000-coin reference stake: 2,500 coins for a bullseye, 1,750 for a partial payout and 0 for a miss. The [saved definition](../../questions.json) records the full wording and accounting qualifications.

## Research and model

I used complete five-session weeks scaled by pre-origin VIX, with a separate earnings-calendar proxy. A chronological comparison supported the point forecast relative to an unscaled median, but did not establish bullseye calibration.

### Exact target and settlement

Input: Enter your prediction as a positive percentage to two decimal places, e.g., 1.35 Unit: **percentage_points**. See the [question definitions](../../questions.json).

Bullseye ±0.23; partial ±0.4, inclusive under the working scoring implementation. At 1000 coins: bullseye 2500, partial 1750, miss 0 displayed coins. Scaling/gross-return planning is conditional on earlier observed settlements; Round 3 preview sliders were not changed. I assigned no value to unspecified bonuses. How confident are you that your forecast lands within ±0.4%? I did not model any separate confidence-scoring bonus.

### Facts and current evidence

The last source-confirmed complete VIX daily close available in Cboe CSV is 17.31 on October 20. A refresh at 22:14 UTC still ends there; a delayed October 21 intraday 16.73 quote is not promoted to an official completed close. The target is the maximum of five absolute close-to-close daily returns, including Monday versus the preceding Friday, not the weekly price range or net return.

### Model, scenario averaging and base rate

399 complete five-session weeks are scaled by their pre-origin VIX, matching the Tuesday of the prior week. The current law blends 60% all-week history and 40% late-month earnings-calendar proxy weeks (55 observations). Quiet-week, shock-week and event-proxy-only full laws test the assumption. An actual 295-fold chronological comparison gives VIX-scaled median MAE 0.635 percentage points versus 0.794 for an unscaled median; these are point-error results, not bullseye calibration.

The numerical scenarios, outcome masses and assumptions are retained in [model_inputs.json](model_inputs.json) and [model_output.json](model_output.json). All paths are averaged; a most-likely-path selection is not used. Tail handling, support and normalization are preserved in the recipe. Scenario probabilities are not presented as measured chances that the entire model is wrong.

### Proposal and answer comparison

**Answer 1.23; confidence 52/100; proposed coins 250.** Central bullseye 32.55%; partial-only 19.18%; miss 48.28%. Outside bullseye 67.45%. Confidence maps to rounded partial-or-better 51.72%, because that is the displayed event, not proprietary ex-post accuracy.

Best central bullseye answer 1.19; return-focused answer 1.19. Final choice uses a stress-floor tie break only within 0.25 percentage point of the best bullseye candidate. The declared grid is[0.01, 10, 0.01] with 1000 candidates, fully scored. This is best among evaluated candidates, not a global-domain proof. Candidate scores are retained in the [model outputs](model_output.json). Outcome moments and reference payout variance are retained in analysis; approximate tail bucketing is disclosed.

Across the central and declared stress laws at this answer: bullseye 15.9–33.8%; partial-only 12.8–20.7%; miss 48.3–71.3%. Stress ranges are sensitivity bounds, not confidence intervals. Expected displayed return at 1000 is 1149.22; expected gross-assumption net 149.22. The portfolio comparison is in the [round allocation](../../allocation.json).

### Arguments against, gaps and reliability

VIX is risk-neutral variance information, not a physical event probability. The earnings proxy does not exactly match FOMC weeks or modern AI exposure, and holiday weeks are excluded by design. The Fed meeting, mega-cap earnings and GDP can cluster; no independence assumption is used to multiply their separate odds.

Source assessment: PRIMARY Cboe anchor; secondary raw S&P close history checked against official-source latest reference; strongest long-history model alongside Cushing, but target-event mismatch. Chronological price history, no dividend-adjusted close. VIX-to-physical scaling and future event mixture remain assumptions. Reproduction establishes numerical agreement only, not predictive calibration. 

### Catalysts and substantive update history

Five target sessions October 26–30; FOMC October 28, Alphabet results October 28 and Amazon October 29, plus major macro releases. The October 23 close supplies Monday’s denominator.

21 October initial packagev 1: complete first research and scenario/candidate review. Final 21 October sweep: no acquired evidence justified a numerical version change; relevant inaccessible or stale sources remain coverage limitations, not a successful all-clear.

### Sources

- [https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv](https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv)
- [https://www.cboe.com/tradable-products/vix](https://www.cboe.com/tradable-products/vix)
- [https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm](https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm)
- [https://www.aboutamazon.com/news/company-news/amazon-earnings-q3-2026-report](https://www.aboutamazon.com/news/company-news/amazon-earnings-q3-2026-report)

The numerical inputs are retained with each model version. Public source URLs may change.

## Saved model results

| Saved version | Proposed answer | Bullseye | Partial only | Miss | Status |
|---|---:|---:|---:|---:|---|
| oct21_2026_v1 | 1.23 | 32.5% | 19.2% | 48.3% | saved proposal |

These are estimates for the saved model proposals. They were not recalculated at my final entry; displayed percentages may not sum to 100% after rounding.

## Final entry and outcome

| Forecast | Actual | Confidence / 100 | Stake | Net coins | Outcome |
|---:|---:|---:|---:|---:|---|
| 1.23 | 1.82 | 52 | 250 | -250 | miss |

## Files

- [Model inputs](model_inputs.json)
- [Saved model outputs](model_output.json)
- [Model code](model.py)

[Round overview](../../summary.md)

### Source calculations

The source recipe and input files for each version are listed in [model_inputs.json](model_inputs.json). Use the [source runner](../../../../scripts/run_source_model.py) to copy them to a fresh output directory and run the calculation. `model.py` reconstructs and scores the saved law.
