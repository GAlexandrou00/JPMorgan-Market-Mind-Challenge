# Q01: India October headline CPI inflation

## Question and resolution

On Thursday, November 12, India’s Ministry of Statistics and Programme Implementation will publish consumer price inflation for October. What will be the official headline annual inflation rate reported for October?

Resolves on the headline year-on-year inflation rate for the All-India CPI (Combined), October 2026, as first published by MoSPI on November 12, to two decimal places. Later revisions do not change the result.

Answer in percentage points, to 2 decimal places. Bullseye tolerance: ±0.14; partial tolerance: ±0.25, in the same units. The partial band includes bullseyes; “partial only” excludes them.

At the displayed 1,000-coin reference stake: 2,500 coins for a bullseye, 1,750 for a partial payout and 0 for a miss. The [saved definition](../../questions.json) records the full wording and accounting qualifications.

## Research and model

I anchored the CPI law on the exact-month Reuters poll median of 5.93%. A Student-t scale of 0.20 percentage points was a judgment informed by sparse, mismatched calendar residuals. The economists’ forecast range is not an outcome probability interval.

### Research update: 11 November 2026 (afternoon)

This update records the afternoon proposal. My final entry is listed separately below.

**Proposal: 5.93%; confidence 74/100; 682 coins.**

October 2026 All-India CPI (Combined), first-published headline year-on-year rate; two decimals. Release 12 November, 16:00 India / 10:30 UK. Bands: bullseye ±.14, partial-or-better ±.25, in the displayed answer's units. Percentage-rate bands are treated as percentage-point distances under the captured absolute-band interpretation.

Reuters’ 2–6 November poll of 36 economists reports a 5.93% median and a 5.50–6.60% range. September’s official rate is 5.54%. The poll is the central anchor; the range of economists’ forecasts is not treated as the probability interval for the outcome. Nine calendar forecast residuals offer only a rough scale check because the survey definitions differ.

**Model and uncertainty.** Reuters Nov 2-6 poll 36 economists median 5.93 range 5.50..6.60. Scale 0.20 pp is judgment, informed by nine current-vintage calendar residuals [.14,.02,-.05,.08,-.07,-.32,-.08,.11,.35]; survey definitions differ, so no fitted error-calibration claim. df = 5 is a heavy-tail convention; no bias adjustment from nine points.

The fitted parameters and law are retained in the model inputs. Mixture weights and uncertainty scales are judgments informed by the historical statistics; they do not establish predictive calibration. Quantiles 5% / 50% / 95%: 5.53 / 5.93 / 6.33 in the target unit. These are model intervals.

At the proposed answer: bullseye 49.9%; partial only 24.3%; miss 25.8%. Expected net return per 1,000 staked coins under conditional gross/proportional payouts: 672.19. The searched answer set runs from 3.00 to 9.00 in increments of 0.01. Outcome tails remain in the law beyond the answer-search domain.

Structural alternatives are rescored at the **same proposed answer**, not their own best answers:

| Alternative | Bullseye | Partial or better | Expected net / 1,000 |
|---|---:|---:|---:|
| higher_anchor | 24.0% | 43.2% | -63.18 |
| wider | 35.1% | 56.6% | 253.31 |

**Planned checks before submission:** Check the latest exact-October Reuters poll, any MoSPI schedule/base-methodology notice and food-price news. Replace the poll anchor only with a timestamped, target-matched update.

Sources:

- [Reuters India October inflation poll](https://au.marketscreener.com/news/india-s-october-consumer-inflation-likely-nears-top-of-rbi-target-on-food-costs-ce785fddde8ef420)
- [India official CPI release](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2322244&lang=1&reg=3)
- [India CPI calendar history](https://www.investing.com/economic-calendar/cpi-973)

A material change to the evidence required revisiting the distribution, answer scoring and allocation.

The round’s saved allocation scenarios are in [allocation.json](../../allocation.json).

## Saved model results

| Saved version | Proposed answer | Bullseye | Partial only | Miss | Status |
|---|---:|---:|---:|---:|---|
| afternoon | 5.93 | 49.9% | 24.3% | 25.8% | saved proposal |

These are estimates for the saved model proposals. They were not recalculated at my final entry; displayed percentages may not sum to 100% after rounding.

Recorded information cutoffs: afternoon: `2026-11-11T12:34:10.411103+00:00`.

The saved calculation is conditional on a valid resolution; an unconditional void probability was not estimated.

## Final entry and outcome

| Forecast | Actual | Confidence / 100 | Stake | Net coins | Outcome |
|---:|---:|---:|---:|---:|---|
| 5.95 | 6.09 | 74 | 700 | +1,050 | bullseye |

The saved afternoon proposal was 5.93; 682 coins. The table records my final entry separately from that proposal.

## Files

- [Model inputs](model_inputs.json)
- [Saved model outputs](model_output.json)
- [Model code](model.py)

[Round overview](../../summary.md)
