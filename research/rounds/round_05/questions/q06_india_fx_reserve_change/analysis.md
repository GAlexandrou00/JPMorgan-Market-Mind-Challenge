# Q06: Weekly change in India total foreign exchange reserves

## Question and resolution

India holds one of the world’s largest stocks of foreign exchange reserves, and the Reserve Bank of India uses them to steady the rupee. The RBI publishes the total every Friday. By how much will India’s total foreign exchange reserves change in the week ending Friday, November 6, as reported by the RBI on Friday, November 13?

Resolves on the weekly variation in India’s total foreign exchange reserves for the week ending November 6, 2026, in US dollars, as published in the RBI’s Weekly Statistical Supplement on November 13. The figure, reported in US$ millions, is converted to billions and rounded to one decimal place.

Answer in US$ billions, to 1 decimal place. Bullseye tolerance: ±0.4; partial tolerance: ±3, in the same units. The partial band includes bullseyes; “partial only” excludes them.

At the displayed 1,000-coin reference stake: 3,500 coins for a bullseye, 2,250 for a partial payout and 0 for a miss. The [saved definition](../../questions.json) records the full wording and accounting qualifications.

## Research and model

I used changes in reserve stocks as a proxy for the published weekly variation. The mirror’s affiliation was unverified and rounded differences did not match the latest published change exactly. Gold-price and regime changes are substantial risks.

Saved conditional diagnostic, without independent scientific review: `0.8` usd_billions; proposed confidence `24%` for the partial band including bullseyes, conditional on valid resolution; proposed coins `0`. 

The saved law and its inputs are linked below. Repeating the calculation checks its arithmetic; it does not establish source accuracy or predictive calibration.

Exact probabilities: bullseye `0.03673281944208462`, partial-only `0.20004975071916514`, miss `0.76321742983875024`. I did not estimate an unconditional void probability. Per 1000 conditional gross/net: `578.67680716541773500` / `-421.32319283458226500`. Reported-law 5th/median/95th percentiles: `{'0.05': '-14.1', '0.5': '-0.2', '0.95': '15.0'}`.

Assumptions and limitations:

- This calculation did not receive an independently isolated scientific review.
- Gross/proportional payout, cash forfeiture and inclusive absolute bands require explicit conditional planning.
- Unverified-affiliation RBIHub mirror. Rounded stock differences proxy published weekly variation; latest differs 1 million. Recent gold/regime moves are a substantial structural risk.
- HALF_UP is a conditional reporting convention, not newly verified publisher tie policy. Latent continuous laws have zero exact tie mass, so HALF_UP/HALF_EVEN/HALF_DOWN induce the identical reported law. Truncation is a separate structural stress. Reporting-rule VERIFIED inside this planning branch means the convention is fixed for the conditional calculation; original intake remains unconfirmed.

Retained fixed-answer structural sensitivities (no occurrence frequencies assigned):

<details>
<summary>Exact sensitivity results</summary>

| Scenario | Bullseye probability | Partial-only probability | Miss probability | Void probability | Expected net / 1,000 |
|---|---:|---:|---:|---:|---:|
| Q06_recent_13 | 0.014389114322841623 | 0.087382505570813287 | 0.89822838010634509 | 0 | -753.027462335724423750 |
| Q06_recent_26 | 0.03135761834873663 | 0.16812572015975097 | 0.8005166614915124 | 0 | -511.96546541998211250 |
| Q06_reporting_truncate | 0.03674526516390508 | 0.20363867166788258 | 0.75961606316821234 | 0 | -413.20456067359641500 |

</details>

### Sources

- [RBI weekly foreign-exchange reserves](https://data-api.dbie.rbihub.in/api/tables/external_sector/r53_foreign_exchange_reserves_weekly/csv)

## Saved model results

| Saved version | Proposed answer | Bullseye | Partial only | Miss | Status |
|---|---:|---:|---:|---:|---|
| nov04_2026_v1 | 0.8 | 3.7% | 20.0% | 76.3% | saved proposal |
| nov04_2026_v2 | 0.8 | 3.7% | 20.0% | 76.3% | saved proposal |
| nov04_2026_v3 | 0.8 | 3.7% | 20.0% | 76.3% | saved proposal |

These are estimates for the saved model proposals. They were not recalculated at my final entry; displayed percentages may not sum to 100% after rounding.

Recorded information cutoffs: nov04_2026_v1: `2026-11-04T17:21:39.861101+00:00`; nov04_2026_v2: `2026-11-04T17:21:39.861101+00:00`; nov04_2026_v3: `2026-11-04T17:21:39.861101+00:00`.

The saved calculation is conditional on a valid resolution; an unconditional void probability was not estimated.

## Final entry and outcome

I did not allocate coins to this question. Its eventual outcome is not present in the retained result evidence.

## Files

- [Model inputs](model_inputs.json)
- [Saved model outputs](model_output.json)
- [Model code](model.py)

[Round overview](../../summary.md)
