# Q06: Japan October visitors from mainland China

## Question and resolution

Mainland China has been one of Japan’s largest sources of tourists, and travel between the two countries is closely watched as a measure of both consumer demand and diplomatic relations. How many visitors from mainland China will the Japan National Tourism Organization report for October, in its estimate due on Wednesday, November 18, in thousands?

Resolves on JNTO’s preliminary estimate of visitor arrivals from China (mainland) for October 2026, as first published on November 18, rounded to the nearest thousand.

Answer in thousand visitors, as a whole number. Bullseye tolerance: ±19; partial tolerance: ±60, in the same units. The partial band includes bullseyes; “partial only” excludes them.

At the displayed 1,000-coin reference stake: 3,000 coins for a bullseye, 2,000 for a partial payout and 0 for a miss. The [saved definition](../../questions.json) records the full wording and accounting qualifications.

## Research and model

I used mainland-China arrivals with historical October/September ratios and a no-seasonal-drop branch. The seasonal mixture and scales allow for travel-policy, capacity and holiday differences. The saved model proposal was 399 thousand; my final entry was 339 thousand.

### Research update: 11 November 2026 (afternoon)

This update records the afternoon proposal. My final entry is listed separately below.

**Proposal: 399 thousand; confidence 75/100; 2,171 coins.**

JNTO preliminary mainland-China arrivals for October 2026, first published 18 November, rounded to the nearest thousand. Exclude Hong Kong and Taiwan. Bands: bullseye ±19, partial-or-better ±60, in the displayed answer's units.

JNTO’s mainland-China series reports 430,800 September visitors, following 418,000 in August and 428,296 in July. September multiplied by the median October/September ratio for 2015–2019 and 2023–2025 gives 394,165 visitors. The law includes a no-seasonal-decline branch centred on 430,800. Pandemic years are excluded from the seasonal comparison; the changed 2026 travel regime prevents narrow historical variation from being treated as reliable forecast uncertainty.

**Model and uncertainty.** Exact JNTO mainland China current-vintage history. Seasonal center 394.165k =Sep 430.8k times median Oct/Sep of 2015-19, 2023-25. 25% no seasonal drop branch 430.8k. Judgment 40k/60k scales cover changed travel-warning/air-capacity/holiday regime; narrow historical dispersion alone rejected.

The fitted parameters and law are retained in the model inputs. Mixture weights and uncertainty scales are judgments informed by the historical statistics; they do not establish predictive calibration. Quantiles 5% / 50% / 95%: 313.00 / 401.00 / 504.00 in the target unit. These are model intervals.

At the proposed answer: bullseye 31.5%; partial only 43.6%; miss 24.9%. Expected net return per 1,000 staked coins under conditional gross/proportional payouts: 816.30. The searched answer set runs from 100 to 900 in increments of 1. Outcome tails remain in the law beyond the answer-search domain.

Structural alternatives are rescored at the **same proposed answer**, not their own best answers:

| Alternative | Bullseye | Partial or better | Expected net / 1,000 |
|---|---:|---:|---:|
| holiday_rebound | 12.1% | 39.0% | -99.87 |
| weak_travel | 16.5% | 49.1% | 146.70 |

**Planned checks before submission:** Check fresh October traffic, capacity or travel-policy evidence that genuinely predicts mainland-China arrivals. Keep Hong Kong and Taiwan separate.

Sources:

- [JNTO historical visitor-arrival tables](https://www.jnto.go.jp/statistics/data/_files/20261021_1615-4.pdf)
- [JNTO September 2026 visitor release](https://www.jnto.go.jp/news/_files/20261021_1615.pdf)

A material change to the evidence required revisiting the distribution, answer scoring and allocation.

The round’s saved allocation scenarios are in [allocation.json](../../allocation.json).

## Saved model results

| Saved version | Proposed answer | Bullseye | Partial only | Miss | Status |
|---|---:|---:|---:|---:|---|
| afternoon | 399 | 31.5% | 43.6% | 24.9% | saved proposal |

These are estimates for the saved model proposals. They were not recalculated at my final entry; displayed percentages may not sum to 100% after rounding.

Recorded information cutoffs: afternoon: `2026-11-11T12:34:10.411103+00:00`.

The saved calculation is conditional on a valid resolution; an unconditional void probability was not estimated.

## Final entry and outcome

| Forecast | Actual | Confidence / 100 | Stake | Net coins | Outcome |
|---:|---:|---:|---:|---:|---|
| 339 | 380 | 75 | 2,200 | +2,200 | partial only |

The saved afternoon proposal was 399; 2,171 coins. The table records my final entry separately from that proposal.

## Files

- [Model inputs](model_inputs.json)
- [Saved model outputs](model_output.json)
- [Model code](model.py)

[Round overview](../../summary.md)
