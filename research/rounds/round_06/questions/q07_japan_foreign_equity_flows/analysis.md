# Q07: Japan weekly foreign equity net purchases

## Question and resolution

Japan’s Ministry of Finance reports every Thursday how much foreign investors bought or sold of Japanese shares in the previous week. What will be non-residents’ net purchases of Japanese equities for the week of Sunday, November 8 to Saturday, November 14, as published on Thursday, November 19, in ¥ billions?

Resolves on non-residents’ net purchases of Japanese equity and investment fund shares for the week of November 8–14, 2026, as published by Japan’s Ministry of Finance on November 19, converted to ¥ billions and rounded to the nearest whole number.

Answer in ¥ billions, as a whole number. Bullseye tolerance: ±60; partial tolerance: ±450, in the same units. The partial band includes bullseyes; “partial only” excludes them.

At the displayed 1,000-coin reference stake: 3,500 coins for a bullseye, 2,250 for a partial payout and 0 for a miss. The [saved definition](../../questions.json) records the full wording and accounting qualifications.

## Research and model

I modelled signed equity-and-fund-share flows from recent and longer weekly windows. Source units of ¥100 million are divided by ten to obtain ¥ billions. The next release before lock is a predictor for an earlier week, not the target outcome.

### Research update: 11 November 2026 (afternoon)

This update records the afternoon proposal. My final entry is listed separately below.

**Proposal: +¥325 billion; confidence 34/100; 0 coins.**

Non-residents’ net purchases of Japanese equity AND investment-fund shares during 8–14 November 2026, released 19 November at 08:50 Tokyo / 18 November at 23:50 UK. Source units of ¥100 million must be divided by ten for whole ¥ billions. Bands: bullseye ±60, partial-or-better ±450, in the displayed answer's units.

The official MOF history contains 669 weekly observations from 2014, with the latest target-compatible row covering 25–31 October 2026. The 52-week median is +¥363.85 bn and robust scale ¥1,056.95 bn; the 156-week median is +¥263.9 bn and scale ¥779.48 bn. A 75/25 mixture preserves broad and signed flow uncertainty. These are the Ministry’s equity-and-fund-share net flows, not a Tokyo Stock Exchange subset. The next regular release, 12 November at 08:50 Tokyo, is 11 November at 23:50 UK: nine minutes before the reported 23:59 lock. It covers an earlier week, not the target week.

**Model and uncertainty.** Primary MOF weekly foreign equity and fund-share net acquisitions, source 100 million yen divided 10. Unconditional future-week level law; target Nov 8-14 is not latest Oct 25-31. Locations/scales=52 week and 156 week medians/1.4826MAD. 75/25 window weights and df = 5 judgment. Current-vintage history cannot prove real-time skill; two-week information lag, quarter-end and policy tails remain.

The fitted parameters and law are retained in the model inputs. Mixture weights and uncertainty scales are judgments informed by the historical statistics; they do not establish predictive calibration. Quantiles 5% / 50% / 95%: -1,655.00 / 333.00 / 2,352.00 in the target unit. These are model intervals.

At the proposed answer: bullseye 4.7%; partial only 28.9%; miss 66.3%. Expected net return per 1,000 staked coins under conditional gross/proportional payouts: -183.46. The searched answer set runs from -3000 to 4000 in increments of 25. Outcome tails remain in the law beyond the answer-search domain. This question uses a coarser-than-entry grid; the result is best among evaluated answers, not a full integer-grid optimum.

Structural alternatives are rescored at the **same proposed answer**, not their own best answers:

| Alternative | Bullseye | Partial or better | Expected net / 1,000 |
|---|---:|---:|---:|
| recent 26 weeks | 3.9% | 28.4% | -311.95 |
| wider_tail | 2.9% | 21.2% | -486.26 |

**Planned checks before submission:** Check corrections to the last available MOF history. The scheduled 12 November Tokyo release is available at 23:50 UK on 11 November if published on schedule. Any use before the 23:59 lock requires a matching capture; the schedule alone does not establish that it was incorporated.

Sources:

- [Japan MOF weekly securities transactions](https://www.mof.go.jp/policy/international_policy/reference/itn_transactions_in_securities/week.csv)

A material change to the evidence required revisiting the distribution, answer scoring and allocation.

The round’s saved allocation scenarios are in [allocation.json](../../allocation.json).

## Saved model results

| Saved version | Proposed answer | Bullseye | Partial only | Miss | Status |
|---|---:|---:|---:|---:|---|
| afternoon | 325 | 4.7% | 28.9% | 66.3% | saved proposal |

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
