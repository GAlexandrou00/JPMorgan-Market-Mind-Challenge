# Q08: Five-day total net southbound Stock Connect buying

## Question and resolution

Through the Stock Connect scheme, investors in mainland China can buy shares listed in Hong Kong, and their buying has become one of the biggest forces in the Hong Kong market. What will be the total net southbound buying through Stock Connect over the five trading days from Monday, November 9 to Friday, November 13, in Hong Kong dollar billions?

Resolves on HKEX’s daily Stock Connect statistics for November 9 to 13, 2026. For each day, southbound net buying is buy turnover minus sell turnover, combined across the Shanghai and Shenzhen connects; the result is the sum of the five days, in HK$ billions to one decimal place.

Answer in HK$ billions, to 1 decimal place. Bullseye tolerance: ±5.6; partial tolerance: ±18, in the same units. The partial band includes bullseyes; “partial only” excludes them.

At the displayed 1,000-coin reference stake: 3,000 coins for a bullseye, 2,000 for a partial payout and 0 for a miss. The [saved definition](../../questions.json) records the full wording and accounting qualifications.

## Research and model

I modelled the target-week net flow level from complete nonoverlapping weeks. The proxy was checked against selected official daily rows and monthly totals. Its nonstationary mean and limited sample leave material uncertainty.

Saved conditional diagnostic, without independent scientific review: `21.8` hkd_billions; proposed confidence `63%` for the partial band including bullseyes, conditional on valid resolution; proposed coins `2294`. 

The saved law and its inputs are linked below. Repeating the calculation checks its arithmetic; it does not establish source accuracy or predictive calibration.

Exact probabilities: bullseye `0.23232892861438442`, partial-only `0.39384797698731688`, miss `0.3738230943982987`. I did not estimate an unconditional void probability. Per 1000 conditional gross/net: `1484.68273981778702000` / `484.68273981778702000`. Reported-law 5th/median/95th percentiles: `{'0.05': '-13.0', '0.5': '20.1', '0.95': '55.3'}`.

Assumptions and limitations:

- This calculation did not receive an independently isolated scientific review.
- Gross/proportional payout, cash forfeiture and inclusive absolute bands require explicit conditional planning.
- Eastmoney current proxy matched three official HKEX daily buy-minus-sell rows and two monthly totals.79 complete nonoverlapping weeks; nonstationary mean. Direct target-week level law, not a one-step lag extrapolation.
- HALF_UP is a conditional reporting convention, not newly verified publisher tie policy. Latent continuous laws have zero exact tie mass, so HALF_UP/HALF_EVEN/HALF_DOWN induce the identical reported law. Truncation is a separate structural stress. Reporting-rule VERIFIED inside this planning branch means the convention is fixed for the conditional calculation; original intake remains unconfirmed.

Retained fixed-answer structural sensitivities (no occurrence frequencies assigned):

<details>
<summary>Exact sensitivity results</summary>

| Scenario | Bullseye probability | Partial-only probability | Miss probability | Void probability | Expected net / 1,000 |
|---|---:|---:|---:|---:|---:|
| Q08_recent_20 | 0.16357073824387147 | 0.43201183596430663 | 0.4044174257918219 | 0 | 354.73588666022767000 |
| Q08_recent_40 | 0.20001150082086527 | 0.38771687880978323 | 0.4122716203693515 | 0 | 375.46826008216227000 |
| Q08_reporting_truncate | 0.23233124799635524 | 0.39384347068769996 | 0.3738252813159448 | 0 | 484.68068536446564000 |

</details>

### Sources

- [HKEX Stock Connect daily statistics](https://www.hkex.com.hk/Mutual-Market/Stock-Connect/Statistics/Historical-Daily?sc_lang=en)
- [HKEX 4 November data](https://www.hkex.com.hk/eng/csm/DailyStat/data_tab_daily_20261104e.js)

## Saved model results

| Saved version | Proposed answer | Bullseye | Partial only | Miss | Status |
|---|---:|---:|---:|---:|---|
| nov04_2026_v1 | 21.8 | 23.2% | 39.4% | 37.4% | saved proposal |
| nov04_2026_v2 | 21.8 | 23.2% | 39.4% | 37.4% | saved proposal |
| nov04_2026_v3 | 21.8 | 23.2% | 39.4% | 37.4% | saved proposal |

These are estimates for the saved model proposals. They were not recalculated at my final entry; displayed percentages may not sum to 100% after rounding.

Recorded information cutoffs: nov04_2026_v1: `2026-11-04T17:21:39.861101+00:00`; nov04_2026_v2: `2026-11-04T17:21:39.861101+00:00`; nov04_2026_v3: `2026-11-04T17:21:39.861101+00:00`.

The saved calculation is conditional on a valid resolution; an unconditional void probability was not estimated.

## Final entry and outcome

| Forecast | Actual | Confidence / 100 | Stake | Net coins | Outcome |
|---:|---:|---:|---:|---:|---|
| 21.8 | 11.9 | 63 | 2,295 | +2,295 | partial only |

## Files

- [Model inputs](model_inputs.json)
- [Saved model outputs](model_output.json)
- [Model code](model.py)

[Round overview](../../summary.md)
