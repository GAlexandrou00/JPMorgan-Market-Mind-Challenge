# Q02: Mexico October headline annual INPC inflation

## Question and resolution

On Monday, November 9, Mexico’s national statistics institute, INEGI, will publish consumer price inflation for October. What will be the official headline annual inflation rate reported for October?

Resolves on the headline annual INPC inflation rate for October 2026 as first published by INEGI on November 9, to two decimal places. Later revisions do not change the result.

Answer in percentage points, to 2 decimal places. Bullseye tolerance: ±0.06; partial tolerance: ±0.1, in the same units. The partial band includes bullseyes; “partial only” excludes them.

At the displayed 1,000-coin reference stake: 2,500 coins for a bullseye, 1,750 for a partial payout and 0 for a miss. The [saved definition](../../questions.json) records the full wording and accounting qualifications.

## Research and model

I used an annual CPI bridge derived from the primary index series. The current-vintage inputs do not establish first-release availability or exact bulletin rounding, so the calculation does not claim real-time predictive skill.

Saved conditional diagnostic, without independent scientific review: `3.62` percentage_points; proposed confidence `62%` for the partial band including bullseyes, conditional on valid resolution; proposed coins `2230`. 

The saved law and its inputs are linked below. Repeating the calculation checks its arithmetic; it does not establish source accuracy or predictive calibration.

Exact probabilities: bullseye `0.4320162486700338`, partial-only `0.1855330597654193`, miss `0.3824506915645469`. I did not estimate an unconditional void probability. Per 1000 conditional gross/net: `1404.7234762645682750` / `404.7234762645682750`. Reported-law 5th/median/95th percentiles: `{'0.05': '3.42', '0.5': '3.62', '0.95': '3.82'}`.

Assumptions and limitations:

- This calculation did not receive an independently isolated scientific review.
- Gross/proportional payout, cash forfeiture and inclusive absolute bands require explicit conditional planning.
- Primary Banxico current-vintage index-derived annual bridge; historical first-release and exact bulletin rounding not verified. Calendar month-end availability was not established, so no real-time skill claim.
- HALF_UP is a conditional reporting convention, not newly verified publisher tie policy. Latent continuous laws have zero exact tie mass, so HALF_UP/HALF_EVEN/HALF_DOWN induce the identical reported law. Truncation is a separate structural stress. Reporting-rule VERIFIED inside this planning branch means the convention is fixed for the conditional calculation; original intake remains unconfirmed.

Retained fixed-answer structural sensitivities (no occurrence frequencies assigned):

<details>
<summary>Exact sensitivity results</summary>

| Scenario | Bullseye probability | Partial-only probability | Miss probability | Void probability | Expected net / 1,000 |
|---|---:|---:|---:|---:|---:|
| Q02_reporting_truncate | 0.4333059602934966 | 0.1825958861784915 | 0.3840981535280119 | 0 | 402.8077015461016250 |
| Q02_window_36 | 0.5100405187976835 | 0.1651416759281975 | 0.324817805274119 | 0 | 564.0992298685543750 |
| Q02_window_60 | 0.4650190003716652 | 0.1765354142089038 | 0.358445585419431 | 0 | 471.4844757947446500 |

</details>

### Sources

- [INEGI consumer price index](https://www.inegi.org.mx/temas/inpc/)
- [INEGI historical price table](https://www.inegi.org.mx/app/tabulados/inp2/serviciocuadros/wsDataService.svc/obtienetabuladoinp/CA55_2018A/4/1)

## Saved model results

| Saved version | Proposed answer | Bullseye | Partial only | Miss | Status |
|---|---:|---:|---:|---:|---|
| nov04_2026_v1 | 3.62 | 43.2% | 18.6% | 38.2% | saved proposal |
| nov04_2026_v2 | 3.62 | 43.2% | 18.6% | 38.2% | saved proposal |
| nov04_2026_v3 | 3.62 | 43.2% | 18.6% | 38.2% | saved proposal |

These are estimates for the saved model proposals. They were not recalculated at my final entry; displayed percentages may not sum to 100% after rounding.

Recorded information cutoffs: nov04_2026_v1: `2026-11-04T17:21:39.861101+00:00`; nov04_2026_v2: `2026-11-04T17:21:39.861101+00:00`; nov04_2026_v3: `2026-11-04T17:21:39.861101+00:00`.

The saved calculation is conditional on a valid resolution; an unconditional void probability was not estimated.

## Final entry and outcome

| Forecast | Actual | Confidence / 100 | Stake | Net coins | Outcome |
|---:|---:|---:|---:|---:|---|
| 3.62 | 3.75 | 62 | 2,230 | -2,230 | miss |

## Files

- [Model inputs](model_inputs.json)
- [Saved model outputs](model_output.json)
- [Model code](model.py)

[Round overview](../../summary.md)
