# Q02: Canada October headline CPI inflation

## Question and resolution

On Monday, November 16, Statistics Canada will publish the Consumer Price Index for October. What will be the official headline annual inflation rate reported for October?

Resolves on the headline year-on-year change in the all-items Consumer Price Index for October 2026, not seasonally adjusted, as first published by Statistics Canada on November 16, to one decimal place. Later revisions do not change the result.

Answer in percentage points, to 1 decimal place. Bullseye tolerance: ±0.11; partial tolerance: ±0.2, in the same units. The partial band includes bullseyes; “partial only” excludes them.

At the displayed 1,000-coin reference stake: 2,500 coins for a bullseye, 1,750 for a partial payout and 0 for a miss. The [saved definition](../../questions.json) records the full wording and accounting qualifications.

## Research and model

I weighted the exact-month preview more heavily than a lower-quality calendar estimate. The scales and 75/25 weights are judgmental. An older forecast for a different month was excluded.

### Research update: 11 November 2026 (afternoon)

This update records the afternoon proposal. My final entry is listed separately below.

**Proposal: 3.2%; confidence 68/100; 0 coins.**

October 2026 all-items CPI, non-seasonally-adjusted headline year-on-year rate; one decimal. First release 16 November, 08:30 Eastern / 13:30 UK. Subsequent revisions excluded. Bands: bullseye ±.11, partial-or-better ±.2, in the displayed answer's units. Percentage-rate bands are treated as percentage-point distances under the captured absolute-band interpretation.

The exact October preview from Continuum, dated 3 November, gives 3.27% before rounding, or 3.3%. A secondary calendar shows 3.1% with weaker provenance. They receive judgmental weights of 75% and 25%. The 3.2% Investing header referred to the September forecast and was excluded from the evidence; the proposed 3.2% here is the independently calculated payout-optimal answer for the mixture.

**Model and uncertainty.** Continuum Nov 3 exact October preview 3.27 unrounded/3.3 rounded is the primary anchor. A lower-quality calendar snapshot has 3.1 for Oct, retained at judgment 25% weight; 75% on primary preview. Scale 0.20/0.25 pp is judgment with sparse mismatched calendar residuals. The old 3.2 September forecast is excluded.

The fitted parameters and law are retained in the model inputs. Mixture weights and uncertainty scales are judgments informed by the historical statistics; they do not establish predictive calibration. Quantiles 5% / 50% / 95%: 2.80 / 3.20 / 3.70 in the target unit. These are model intervals.

At the proposed answer: bullseye 46.3%; partial only 22.0%; miss 31.7%. Expected net return per 1,000 staked coins under conditional gross/proportional payouts: 542.98. The searched answer set runs from 1.0 to 6.0 in increments of 0.1. Outcome tails remain in the law beyond the answer-search domain.

Structural alternatives are rescored at the **same proposed answer**, not their own best answers:

| Alternative | Bullseye | Partial or better | Expected net / 1,000 |
|---|---:|---:|---:|
| higher_wider | 28.9% | 46.6% | 32.27 |
| lower_anchor | 39.4% | 60.2% | 349.60 |

**Planned checks before submission:** Check whether a target-matched October consensus is now available. Do not reuse the September calendar forecast or mistake a single preview for a survey median.

Sources:

- [Continuum economic data previews](https://continuumeconomics.com/article-list/data-previews)
- [Statistics Canada September CPI](https://www150.statcan.gc.ca/n1/daily-quotidien/261019/dq261019a-eng.htm?indgeo=0&indid=3665-2)
- [Fin Scans Canadian calendar snapshot](https://finscans.com/asset/cad)

A material change to the evidence required revisiting the distribution, answer scoring and allocation.

The round’s saved allocation scenarios are in [allocation.json](../../allocation.json).

## Saved model results

| Saved version | Proposed answer | Bullseye | Partial only | Miss | Status |
|---|---:|---:|---:|---:|---|
| afternoon | 3.2 | 46.3% | 22.0% | 31.7% | saved proposal |

These are estimates for the saved model proposals. They were not recalculated at my final entry; displayed percentages may not sum to 100% after rounding.

Recorded information cutoffs: afternoon: `2026-11-11T12:34:10.411103+00:00`.

The saved calculation is conditional on a valid resolution; an unconditional void probability was not estimated.

## Final entry and outcome

I did not allocate coins to this question. Its eventual outcome is not present in the retained result evidence.

## Files

- [Model inputs](model_inputs.json)
- [Saved model outputs](model_output.json)
- [Model code](model.py)

[Round overview](../../summary.md)
