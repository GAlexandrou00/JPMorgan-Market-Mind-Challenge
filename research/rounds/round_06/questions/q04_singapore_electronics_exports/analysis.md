# Q04: Singapore October electronics NODX growth

## Question and resolution

Singapore is a hub for semiconductor assembly and testing, and its monthly export figures are an early signal of global electronics demand. By what percentage will Singapore’s electronics non-oil domestic exports in October change compared with October 2025, as reported by Enterprise Singapore on Tuesday, November 17?

Resolves on the year-on-year percentage change in electronics NODX for October 2026, as published by Enterprise Singapore on November 17, to one decimal place.

Answer in percentage points, to 1 decimal place. Bullseye tolerance: ±3.1; partial tolerance: ±10, in the same units. The partial band includes bullseyes; “partial only” excludes them.

At the displayed 1,000-coin reference stake: 3,000 coins for a bullseye, 2,000 for a partial payout and 0 for a miss. The [saved definition](../../questions.json) records the full wording and accounting qualifications.

## Research and model

I bridged September electronics exports to October using historical October/September ratios and the prior-year denominator. The exact electronics series matters. Exceptional current conditions and revised history limit the seasonal model.

### Research update: 11 November 2026 (afternoon)

This update records the afternoon proposal. My final entry is listed separately below.

**Proposal: +96.9%; confidence 36/100; 0 coins.**

October 2026 electronics NODX year-on-year percentage change, not total NODX; one decimal. Release 17 November, 08:30 Singapore / 00:30 UK. Bands: bullseye ±3.1, partial-or-better ±10, in the displayed answer's units. Percentage-rate bands are treated as percentage-point distances under the captured absolute-band interpretation.

The exact Sing Stat Total Electronic Products series has September 2026 exports of S$8,198,824.8 thousand and October 2025 exports of S$4,492,835.2 thousand. Applying the median October/September ratio from 2015–2025 gives 96.9126% year-on-year growth. The unusually high answer is consistent with September’s 107.6% electronics growth and the small comparison base. The seasonal robust scale is about 18.9 percentage points, widened to a 20-point minimum. The unrelated M451071 commodity table was rejected; M450981 is used.

**Model and uncertainty.** Exact nominal-electronics bridge: September 2026 multiplied by median October/September ratio in 2015-25, divided by October 2025, minus 1. Primary current-vintage history. Robust seasonal spread 18.90 pp enlarged to 20 pp judgment floor for exceptional 2026 AI regime. Not aggregate NODX and not a real-time backtest.

The fitted parameters and law are retained in the model inputs. Mixture weights and uncertainty scales are judgments informed by the historical statistics; they do not establish predictive calibration. Quantiles 5% / 50% / 95%: 56.60 / 96.90 / 137.20 in the target unit. These are model intervals.

At the proposed answer: bullseye 11.9%; partial only 24.4%; miss 63.7%. Expected net return per 1,000 staked coins under conditional gross/proportional payouts: -154.26. The searched answer set runs from -20.0 to 220.0 in increments of 0.1. Outcome tails remain in the law beyond the answer-search domain.

Structural alternatives are rescored at the **same proposed answer**, not their own best answers:

| Alternative | Bullseye | Partial or better | Expected net / 1,000 |
|---|---:|---:|---:|
| continuing_surge | 6.5% | 20.4% | -527.29 |
| flat_nominal | 7.9% | 24.8% | -425.49 |

**Planned checks before submission:** Check the official electronics series and Enterprise Singapore release notice for revisions or corrections. Do not substitute total NODX forecasts.

Sources:

- [Sing Stat domestic-export product series M450981](https://tablebuilder.singstat.gov.sg/api/table/tabledata/M450981?limit=20000)
- [Enterprise Singapore September trade report](https://www.enterprisesg.gov.sg/resources/media-centre/media-releases/2026/october/mr04626_singapore-external-trade-september-2026)

A material change to the evidence required revisiting the distribution, answer scoring and allocation.

The round’s saved allocation scenarios are in [allocation.json](../../allocation.json).

## Saved model results

| Saved version | Proposed answer | Bullseye | Partial only | Miss | Status |
|---|---:|---:|---:|---:|---|
| afternoon | 96.9 | 11.9% | 24.4% | 63.7% | saved proposal |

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
