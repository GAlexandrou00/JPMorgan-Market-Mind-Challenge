# Q05: ICE-certified Arabica coffee stock change

## Question and resolution

Coffee that can be delivered against the benchmark Arabica futures contract must be graded and stored in warehouses licensed by the exchange, and ICE publishes how much is held there every day. By how many bags will ICE-certified Arabica coffee stocks change between the report of Wednesday, November 11 and the report of Friday, November 20?

Resolves on the ICE Coffee “C” certified stocks figure, in 60-kg bags, in ICE’s daily certified stock report dated November 20, 2026, minus the figure in the report dated November 11, 2026. If no report is dated November 11, the most recent report before it is used.

Answer in bags 60 kg, as a whole number. Bullseye tolerance: ±10000; partial tolerance: ±18000, in the same units. The partial band includes bullseyes; “partial only” excludes them.

At the displayed 1,000-coin reference stake: 2,500 coins for a bullseye, 1,750 for a partial payout and 0 for a miss. The [saved definition](../../questions.json) records the full wording and accounting qualifications.

## Research and model

I used slow, central and fast certification scenarios for the change in coffee stocks. The official starting inventory was not acquired and pending grading is not guaranteed certification. The signed law’s lower support cannot be verified without the starting stock.

### Research update: 11 November 2026 (afternoon)

This update records the afternoon proposal. My final entry is listed separately below.

**Proposal: +41,500 bags; confidence 32/100; 0 coins.**

ICE Coffee C certified stocks on 20 November minus 11 November 2026, in whole 60-kg bags. If no 11 November report exists, use the latest report before it. Preserve the sign. Bands: bullseye ±10000, partial-or-better ±18000, in the displayed answer's units.

The ICE report selector was located, but its actual current certified-stock table was not acquired. Secondary reports identify 104,370 Brazilian bags pending grading on 10 November, total stocks of 241,403 on 9 November and 232,456 on 6 November. Pending bags need not all pass grading or enter stocks before 20 November, and withdrawals may offset additions. The 11 November starting value remains missing. This is the weakest evidence package and receives no allocation.

**Model and uncertainty.** Primary ICE daily table not acquired; secondary Nov 10 report 104370 bags Brazilian pending grading, Nov 9 total 241403, Nov 6 total 232456. Future Nov 11 denominator unknown. Judgment net-change scenarios: slow 0, central 45000, fast 85000 bags, with 30/50/20% weights and wide processing/withdrawal uncertainty. Complete signed law retained; hard lower support unknown until starting inventory known. LOW evidence quality; refresh required.

The fitted parameters and law are retained in the model inputs. Mixture weights and uncertainty scales are judgments informed by the historical statistics; they do not establish predictive calibration. Quantiles 5% / 50% / 95%: -23,552.00 / 37,101.00 / 116,492.00 in the target unit. These are model intervals.

At the proposed answer: bullseye 18.1%; partial only 13.5%; miss 68.4%. Expected net return per 1,000 staked coins under conditional gross/proportional payouts: -311.26. The searched answer set runs from -100000 to 200000 in increments of 500. Outcome tails remain in the law beyond the answer-search domain. This question uses a coarser-than-entry grid; the result is best among evaluated answers, not a full integer-grid optimum.

Structural alternatives are rescored at the **same proposed answer**, not their own best answers:

| Alternative | Bullseye | Partial or better | Expected net / 1,000 |
|---|---:|---:|---:|
| delayed_certification | 8.4% | 16.4% | -650.36 |
| faster_certification | 10.1% | 18.4% | -603.12 |

**Planned checks before submission:** Acquire ICE’s actual 11 November certified and pending stock figures, or document the permitted fallback. Update certification/withdrawal scenarios and the physical lower bound.

Sources:

- [ICE certified-stock report selector](https://www.ice.com/report/42)
- [Barchart coffee-market report via Yahoo](https://finance.yahoo.com/markets/commodities/articles/coffee-prices-slide-brazilian-real-192207559.html)
- [Comunicaffe market report](https://www.comunicaffe.com/coffee-futures-first-lots-traded-under-the-ice-arabicas-new-metric-contract/)
- [Market Lab coffee-news archive](https://marketlabanalytics.com/analytics/kc-news/)

A material change to the evidence required revisiting the distribution, answer scoring and allocation.

The round’s saved allocation scenarios are in [allocation.json](../../allocation.json).

## Saved model results

| Saved version | Proposed answer | Bullseye | Partial only | Miss | Status |
|---|---:|---:|---:|---:|---|
| afternoon | 41500 | 18.1% | 13.5% | 68.4% | saved proposal |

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
