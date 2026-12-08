# Q03: Hospices de Beaune auction hammer total

## Question and resolution

Every year on the third Sunday of November, the Hospices de Beaune in Burgundy holds the world’s best-known charity wine auction, selling barrels from its own vineyards. It is watched as a barometer of demand for fine wine. What will be the total hammer price of the 2026 auction on Sunday, November 15, in € millions?

Resolves on the total hammer price of the 2026 Hospices de Beaune wine auction held on November 15, including the Presidents’ Barrel and excluding buyers’ premium, as announced by the Hospices de Beaune and Sotheby’s at the close of the sale, in € millions to one decimal place.

Answer in € millions, to 1 decimal place. Bullseye tolerance: ±0.39; partial tolerance: ±3, in the same units. The partial band includes bullseyes; “partial only” excludes them.

At the displayed 1,000-coin reference stake: 3,500 coins for a bullseye, 2,250 for a partial payout and 0 for a miss. The [saved definition](../../questions.json) records the full wording and accounting qualifications.

## Research and model

I compared barrel-count and catalogue-value bridges for the auction, with a separate upside bidding scenario. The bridges share prior-year information, so their agreement is not independent confirmation. Buyers’ premium is excluded and the Presidents’ Barrel is included.

### Research update: 11 November 2026 (afternoon)

This update records the afternoon proposal. My final entry is listed separately below.

**Proposal: €15.1 million; confidence 74/100; 2,147 coins.**

15 November 2026 auction total hammer price, including the Presidents’ Barrel, excluding buyers’ premium; EUR millions to one decimal. Bands: bullseye ±.39, partial-or-better ±3, in the displayed answer's units.

The official 2026 catalogue has 433 wine barrel-equivalents: 348 red and 85 white. Applying 2025 red/white average hammer prices gives €14.54234m before a judgmental allowance for the Presidents’ Barrel and spirits. A separate catalogue-midpoint bridge, using the 2025 hammer-to-estimate ratio of 1.40217, gives approximately €14.50m including a €0.5m charity-barrel allowance. The blended central anchor is €14.8m, with an upside branch. PDF and official workbook totals independently agree: €8,188,700 low and €11,784,400 high, excluding the Presidents’ Barrel. Catalogue estimates are not statistical bounds.

**Model and uncertainty.** 2026 catalogue 433 wine barrel equivalents: 348 red and 85 white. Prior-year average hammer prices 27480/58580 imply 14.54234m wine, plus judgment 0.56m president/spirits yields 15.10m. Independently, 2025 actual/ex-president divided by 2025 catalogue midpoint=1.40217; applied to 2026 catalogue plus 0.5m president yields 14.503m. Equal anchor average rounded 14.80m. 20% upside branch 18m allows scarcity/bidding strength. Scales 2m/3m and weights are judgment, not estimated from one year. Catalogue low/high estimates are not probability bounds; separate low-estimate stress retained.

The fitted parameters and law are retained in the model inputs. Mixture weights and uncertainty scales are judgments informed by the historical statistics; they do not establish predictive calibration. Quantiles 5% / 50% / 95%: 10.90 / 15.20 / 20.90 in the target unit. These are model intervals.

At the proposed answer: bullseye 11.5%; partial only 62.6%; miss 25.9%. Expected net return per 1,000 staked coins under conditional gross/proportional payouts: 810.43. The searched answer set runs from 3.0 to 35.0 in increments of 0.1. Outcome tails remain in the law beyond the answer-search domain.

Structural alternatives are rescored at the **same proposed answer**, not their own best answers:

| Alternative | Bullseye | Partial or better | Expected net / 1,000 |
|---|---:|---:|---:|
| scarcity_upside | 5.3% | 46.7% | 117.83 |
| weak_demand | 5.9% | 53.2% | 271.78 |

**Planned checks before submission:** Check official catalogue amendments, lot withdrawals, changed barrel counts and charity-barrel information. Recompute both bridges if the inventory changes.

Sources:

- [Sotheby’s 2026 auction catalogue](https://www.sothebys.com/en/docs/pdf/pf2612-catalogue-new.pdf)
- [Hospices de Beaune 2025 auction results](https://hospices-de-beaune.press/wp-content/uploads/2025/11/2025-11-16_RESULTS-Hospices-de-Beaune-2025-PR.pdf)
- [Hospices de Beaune 2026 barrel inventory](https://hospices-beaune.com/en/hospices-2026-auction-433-barrels-for-sale-clos-de-vougeot-for-charity-barrel)

A material change to the evidence required revisiting the distribution, answer scoring and allocation.

The round’s saved allocation scenarios are in [allocation.json](../../allocation.json).

## Saved model results

| Saved version | Proposed answer | Bullseye | Partial only | Miss | Status |
|---|---:|---:|---:|---:|---|
| afternoon | 15.1 | 11.5% | 62.6% | 25.9% | saved proposal |

These are estimates for the saved model proposals. They were not recalculated at my final entry; displayed percentages may not sum to 100% after rounding.

Recorded information cutoffs: afternoon: `2026-11-11T12:34:10.411103+00:00`.

The saved calculation is conditional on a valid resolution; an unconditional void probability was not estimated.

## Final entry and outcome

| Forecast | Actual | Confidence / 100 | Stake | Net coins | Outcome |
|---:|---:|---:|---:|---:|---|
| 15.1 | 14.4 | 74 | 2,100 | +2,625 | partial only |

The saved afternoon proposal was 15.1; 2,147 coins. The table records my final entry separately from that proposal.

## Files

- [Model inputs](model_inputs.json)
- [Saved model outputs](model_output.json)
- [Model code](model.py)

[Round overview](../../summary.md)
