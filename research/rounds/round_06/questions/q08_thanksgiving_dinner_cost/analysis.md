# Q08: US Thanksgiving dinner cost for ten

## Question and resolution

Every November, the American Farm Bureau Federation surveys the price of a classic Thanksgiving dinner: turkey, stuffing, sweet potatoes, cranberries, pumpkin pie and more. What will the Farm Bureau report on Wednesday, November 18 as the average cost of the 2026 Thanksgiving dinner for ten people, in US dollars?

Resolves on the average cost of the classic Thanksgiving dinner for ten people, as published in the American Farm Bureau Federation’s 2026 Thanksgiving dinner survey on November 18, in US dollars to two decimal places. Additional items on the Farm Bureau’s expanded menu are not included.

Answer in US dollars, to 2 decimal places. Bullseye tolerance: ±1.25; partial tolerance: ±2.2, in the same units. The partial band includes bullseyes; “partial only” excludes them.

At the displayed 1,000-coin reference stake: 2,500 coins for a bullseye, 1,750 for a partial payout and 0 for a miss. The [saved definition](../../questions.json) records the full wording and accounting qualifications.

## Research and model

I built component scenarios from the classic Thanksgiving basket, separating turkey and other items. Advertisement proxies differ in week, geography and basket definition. Scenario weights and scales are judgmental; expanded menus and coupon bundles are excluded.

### Research update: 11 November 2026 (afternoon)

This update records the afternoon proposal. My final entry is listed separately below.

**Proposal: $59.26; confidence 63/100; 0 coins.**

AFBF classic Thanksgiving dinner for ten, 2026 release on 18 November, USD to two decimals. Exclude the expanded menu and unrelated supermarket bundles. Bands: bullseye ±1.25, partial-or-better ±2.2, in the displayed answer's units.

AFBF’s 2025 classic basket cost $55.18, including $21.50 turkey and $33.68 other items. USDA advertised-price information discussed by Auburn Extension suggests turkey increases around 14–25%, but dates and baskets differ from AFBF. Moderate, higher-price and discount branches centre on $59.20, $61.01 and $56.50. Expanded-menu totals and coupon bundles are excluded. There is no published consensus for the exact basket.

**Model and uncertainty.** 2025 AFBF classic 55.18 includes turkey 21.50 and other 33.68. Moderate 14% turkey/3% other gives 59.20; higher 24% turkey/2% other gives 61.01; discount branch 56.50. Auburn USDA-ad proxies span 14-25% turkey growth but different weeks/baskets. 50/25/25 weights and within-branch scales judgment. Exclude expanded menu, coupon bundles, 75.08 different basket.

The fitted parameters and law are retained in the model inputs. Mixture weights and uncertainty scales are judgments informed by the historical statistics; they do not establish predictive calibration. Quantiles 5% / 50% / 95%: 54.38 / 59.11 / 63.16 in the target unit. These are model intervals.

At the proposed answer: bullseye 40.7%; partial only 22.3%; miss 37.0%. Expected net return per 1,000 staked coins under conditional gross/proportional payouts: 407.91. The searched answer set runs from 45.00 to 80.00 in increments of 0.01. Outcome tails remain in the law beyond the answer-search domain.

Structural alternatives are rescored at the **same proposed answer**, not their own best answers:

| Alternative | Bullseye | Partial or better | Expected net / 1,000 |
|---|---:|---:|---:|
| discount | 20.2% | 36.5% | -210.25 |
| high_food | 16.6% | 30.7% | -337.96 |

**Planned checks before submission:** Check the latest comparable turkey advertising and AFBF survey guidance. Keep classic-basket components and survey timing consistent.

Sources:

- [AFBF 2025 Thanksgiving survey](https://www.fb.org/news-release/cost-of-thanksgiving-dinner-declines)
- [Auburn Extension Thanksgiving price analysis](https://www.aces.edu/blog/topics/home-family/thanksgiving-dinner-costs-rise-but-savvy-shoppers-can-save/)
- [Auburn Extension turkey advertising prices](https://www.aces.edu/blog/topics/farming/how-much-will-a-thanksgiving-turkey-cost-this-year/)

A material change to the evidence required revisiting the distribution, answer scoring and allocation.

The round’s saved allocation scenarios are in [allocation.json](../../allocation.json).

## Saved model results

| Saved version | Proposed answer | Bullseye | Partial only | Miss | Status |
|---|---:|---:|---:|---:|---|
| afternoon | 59.26 | 40.7% | 22.3% | 37.0% | saved proposal |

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
