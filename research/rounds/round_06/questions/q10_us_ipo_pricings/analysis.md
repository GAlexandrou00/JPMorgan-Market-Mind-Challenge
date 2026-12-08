# Q10: US exchange IPOs priced in the window

## Question and resolution

Initial public offerings are a measure of how much appetite investors have for risk: companies list when they think buyers will pay a good price. How many companies will price an IPO on a US exchange between Thursday, November 12 and Friday, November 20, according to Renaissance Capital?

Resolves on the number of IPOs listed as priced between November 12 and November 20, 2026 on Renaissance Capital’s US IPO calendar, as recorded by the Amplify ME team at 18:00 ET on November 20.

Answer in companies, as a whole number. Bullseye tolerance: ±1.7; partial tolerance: ±3, in the same units. The partial band includes bullseyes; “partial only” excludes them.

At the displayed 1,000-coin reference stake: 2,500 coins for a bullseye, 1,750 for a partial payout and 0 for a miss. The [saved definition](../../questions.json) records the full wording and accounting qualifications.

## Research and model

I distinguished IPO pricing dates from trading debuts and treated postponements, extra issuers and resolver eligibility as uncertainty. The pipeline did not establish a hard ceiling of four. The saved afternoon model proposed four; my final entry was three.

### Research update: 11 November 2026 (afternoon)

This update records the afternoon proposal. My final entry is listed separately below.

**Proposal: 4 IPOs; confidence 95/100; 2,500 coins.**

Renaissance Capital eligible US IPOs priced 12–20 November 2026, snapshot 20 November at 18:00 Eastern / 23:00 UK. Pricing date, not first-trading date. Excludes SPACs, funds and excluded small deals. Bands: bullseye ±1.7, partial-or-better ±3, in the displayed answer's units.

Renaissance’s pipeline includes VVVV and WWB, whose expected 13 November trading dates suggest possible 12 November pricing; RZRA’s expected 12 November debut suggests 11 November pricing, outside the window unless delayed. ANT is a following-week candidate; RGNA’s timing needs confirmation. Trading-date proxies are not confirmed pricing dates. Renaissance’s small-company screen concerns market capitalisation, not simply IPO proceeds, so a sub-$50m offering is not automatically excluded. The count law includes postponements, additions and eligibility uncertainty.

**Model and uncertainty.** Renaissance calendar: VVVV/WWB likely price Nov 12 for Nov 13 trades; RZRA likely Nov 11 before the window with delay risk; ANT week Nov 16; RGNA timing not established, market-capitalisation threshold distinct from proceeds. Judgment count-center 3 with 70% weight plus 5 with 30%; discrete scales 1/1.5 include postponements, additions, microdeal eligibility uncertainty and full nonnegative tail. Timing proxies do not establish priced dates. Not an independently calibrated pipeline-probability model.

The fitted parameters and law are retained in the model inputs. Mixture weights and uncertainty scales are judgments informed by the historical statistics; they do not establish predictive calibration. Quantiles 5% / 50% / 95%: 1.00 / 3.00 / 7.00 in the target unit. These are model intervals.

At the proposed answer: bullseye 66.6%; partial only 28.3%; miss 5.0%. Expected net return per 1,000 staked coins under conditional gross/proportional payouts: 1,161.47. The searched answer set runs from 0 to 40 in increments of 1. Outcome tails remain in the law beyond the answer-search domain.

Structural alternatives are rescored at the **same proposed answer**, not their own best answers:

| Alternative | Bullseye | Partial or better | Expected net / 1,000 |
|---|---:|---:|---:|
| busy_pipeline | 18.0% | 61.1% | 203.55 |
| postponements | 18.2% | 79.3% | 523.81 |

**Planned checks before submission:** Check every named IPO’s actual pricing/deferral and Renaissance eligibility. In particular, confirm whether RZRA priced on 11 November; distinguish 12 November trading from 12 November pricing.

Sources:

- [Renaissance Capital IPO calendar](https://www.renaissancecapital.com/IPO-Center/Calendar)
- [Renaissance Capital IPO week ahead](https://www.renaissancecapital.com/IPO-Center/News/122632/us-ipo-week-ahead-dental-tech-vvardis-and-two-biotechs-on-deck-as)
- [Stock Analysis IPO calendar](https://stockanalysis.com/ipos/calendar/)
- [Renaissance Capital IPO statistics and eligibility](https://www.renaissancecapital.com/IPO-Center/Stats)

A material change to the evidence required revisiting the distribution, answer scoring and allocation.

The round’s saved allocation scenarios are in [allocation.json](../../allocation.json).

## Saved model results

| Saved version | Proposed answer | Bullseye | Partial only | Miss | Status |
|---|---:|---:|---:|---:|---|
| afternoon | 4 | 66.6% | 28.3% | 5.0% | saved proposal |

These are estimates for the saved model proposals. They were not recalculated at my final entry; displayed percentages may not sum to 100% after rounding.

Recorded information cutoffs: afternoon: `2026-11-11T12:34:10.411103+00:00`.

The saved calculation is conditional on a valid resolution; an unconditional void probability was not estimated.

## Final entry and outcome

| Forecast | Actual | Confidence / 100 | Stake | Net coins | Outcome |
|---:|---:|---:|---:|---:|---|
| 3 | 3 | 95 | 2,500 | +3,750 | bullseye |

The saved afternoon proposal was 4; 2,500 coins. The table records my final entry separately from that proposal.

## Files

- [Model inputs](model_inputs.json)
- [Saved model outputs](model_output.json)
- [Model code](model.py)

[Round overview](../../summary.md)
