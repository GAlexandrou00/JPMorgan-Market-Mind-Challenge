# Q03: Cboe equity put/call ratio on November 9

## Question and resolution

Investors buy put options to protect against falls and call options to bet on rises, so the ratio of the two is a daily gauge of nervousness. What will be the Cboe equity put/call ratio on Monday, November 9?

Resolves on the “Equity Put/Call Ratio” for Monday, November 9, as published on Cboe’s US options daily market statistics page, to two decimal places.

Answer in ratio, to 2 decimal places. Bullseye tolerance: ±0.04; partial tolerance: ±0.07, in the same units. The partial band includes bullseyes; “partial only” excludes them.

At the displayed 1,000-coin reference stake: 2,500 coins for a bullseye, 1,750 for a partial payout and 0 for a miss. The [saved definition](../../questions.json) records the full wording and accounting qualifications.

## Research and model

I anchored the equity put–call ratio on recent exact equity readings and used a robust historical scale. A seven-year archive gap and changes in market structure make that scale a reference-class proxy rather than a matched forecast-error estimate.

Saved conditional diagnostic, without independent scientific review: `0.60` ratio; proposed confidence `56%` for the partial band including bullseyes, conditional on valid resolution; proposed coins `476`. 

The saved law and its inputs are linked below. Repeating the calculation checks its arithmetic; it does not establish source accuracy or predictive calibration.

Exact probabilities: bullseye `0.36574193482441114`, partial-only `0.19693689271396766`, miss `0.4373211724616212`. I did not estimate an unconditional void probability. Per 1000 conditional gross/net: `1258.99439931047125500` / `258.99439931047125500`. Reported-law 5th/median/95th percentiles: `{'0.05': '0.42', '0.5': '0.60', '0.95': '0.78'}`.

Assumptions and limitations:

- This calculation did not receive an independently isolated scientific review.
- Gross/proportional payout, cash forfeiture and inclusive absolute bands require explicit conditional planning.
- Recent exact primary EQUITY ratios .60,.67,.60 anchor median.60. Judgment Student df = 5 scale 1.4826*MAD of post 2012-definition legacy 2006-2019 archive. Seven-year history gap and changed market structure prevent calibration claim; historical scale is a reference-class proxy, not a matched 2026 forecast-error estimate.
- HALF_UP is a conditional reporting convention, not newly verified publisher tie policy. Latent continuous laws have zero exact tie mass, so HALF_UP/HALF_EVEN/HALF_DOWN induce the identical reported law. Truncation is a separate structural stress. Reporting-rule VERIFIED inside this planning branch means the convention is fixed for the conditional calculation; original intake remains unconfirmed.

Retained fixed-answer structural sensitivities (no occurrence frequencies assigned):

<details>
<summary>Exact sensitivity results</summary>

| Scenario | Bullseye probability | Partial-only probability | Miss probability | Void probability | Expected net / 1,000 |
|---|---:|---:|---:|---:|---:|
| Q03_reporting_truncate | 0.3651459550167546 | 0.1968199775719700 | 0.4380340674112754 | 0 | 257.2998482928340000 |
| Q03_scale_0.5 | 0.6419215671280448 | 0.2055336355632295 | 0.1525447973087257 | 0 | 964.4877800557636250 |
| Q03_scale_2 | 0.19151045983234066 | 0.12072809276563779 | 0.68776144740202155 | 0 | -309.94968807928221750 |

</details>

### Sources

- [Cboe daily options statistics: 26 October](https://www.cboe.com/markets/us/options/market-statistics/daily?dt=2026-10-26)
- [Cboe daily options statistics: 2 November](https://www.cboe.com/markets/us/options/market-statistics/daily?dt=2026-11-02)

## Saved model results

| Saved version | Proposed answer | Bullseye | Partial only | Miss | Status |
|---|---:|---:|---:|---:|---|
| nov04_2026_v1 | 0.60 | 36.6% | 19.7% | 43.7% | saved proposal |
| nov04_2026_v2 | 0.60 | 36.6% | 19.7% | 43.7% | saved proposal |
| nov04_2026_v3 | 0.60 | 36.6% | 19.7% | 43.7% | saved proposal |

These are estimates for the saved model proposals. They were not recalculated at my final entry; displayed percentages may not sum to 100% after rounding.

Recorded information cutoffs: nov04_2026_v1: `2026-11-04T17:21:39.861101+00:00`; nov04_2026_v2: `2026-11-04T17:21:39.861101+00:00`; nov04_2026_v3: `2026-11-04T17:21:39.861101+00:00`.

The saved calculation is conditional on a valid resolution; an unconditional void probability was not estimated.

## Final entry and outcome

| Forecast | Actual | Confidence / 100 | Stake | Net coins | Outcome |
|---:|---:|---:|---:|---:|---|
| 0.60 | .56 | 56 | 475 | +713 | bullseye |

## Files

- [Model inputs](model_inputs.json)
- [Saved model outputs](model_output.json)
- [Model code](model.py)

[Round overview](../../summary.md)
