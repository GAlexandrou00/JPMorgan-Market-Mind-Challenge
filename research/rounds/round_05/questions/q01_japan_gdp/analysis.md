# Q01: Japan Q3 annualised real GDP growth

## Question and resolution

On Monday, November 16, Japan’s Cabinet Office will publish its preliminary estimate of GDP for the third quarter. What will be the official annualised quarter-on-quarter growth rate reported for July to September?

Resolves on the seasonally adjusted, annualised real GDP growth rate for July–September 2026 as first published in the Cabinet Office’s preliminary estimate on November 16. Later revisions do not change the result.

Answer in percentage points, to 1 decimal place. Bullseye tolerance: ±0.57; partial tolerance: ±1, in the same units. The partial band includes bullseyes; “partial only” excludes them.

At the displayed 1,000-coin reference stake: 2,500 coins for a bullseye, 1,750 for a partial payout and 0 for a miss. The [saved definition](../../questions.json) records the full wording and accounting qualifications.

## Research and model

I anchored annualised GDP growth on the exact-quarter preview and used a Student-t law. Its scale was informed by a tiny set of releases, not matched forecast errors. Two clean residuals were insufficient to estimate bias or tails.

Saved conditional diagnostic, without independent scientific review: `0.1` percentage_points; proposed confidence `49%` for the partial band including bullseyes, conditional on valid resolution; proposed coins `0`. 

The saved law and its inputs are linked below. Repeating the calculation checks its arithmetic; it does not establish source accuracy or predictive calibration.

Exact probabilities: bullseye `0.2741137168074389`, partial-only `0.2153941921707591`, miss `0.510492091021802`. I did not estimate an unconditional void probability. Per 1000 conditional gross/net: `1062.2241283174256750` / `62.2241283174256750`. Reported-law 5th/median/95th percentiles: `{'0.05': '-2.9', '0.5': '0.1', '0.95': '3.1'}`.

Assumptions and limitations:

- This calculation did not receive an independently isolated scientific review.
- Gross/proportional payout, cash forfeiture and inclusive absolute bands require explicit conditional planning.
- JCER October Q3 annualized anchor 0.08. Judgment scale 1.4826 equals robust scale of three collected first GDP releases[-1.8, 2.1, 1.1]; NOT forecast-error calibration. df = 5 recipe convention. Two clean matched residuals[.62,.30] are insufficient to estimate bias/tails.
- HALF_UP is a conditional reporting convention, not newly verified publisher tie policy. Latent continuous laws have zero exact tie mass, so HALF_UP/HALF_EVEN/HALF_DOWN induce the identical reported law. Truncation is a separate structural stress. Reporting-rule VERIFIED inside this planning branch means the convention is fixed for the conditional calculation; original intake remains unconfirmed.

Retained fixed-answer structural sensitivities (no occurrence frequencies assigned):

<details>
<summary>Exact sensitivity results</summary>

| Scenario | Bullseye probability | Partial-only probability | Miss probability | Void probability | Expected net / 1,000 |
|---|---:|---:|---:|---:|---:|
| Q01_reporting_truncate | 0.29753657331391636 | 0.21093985971885814 | 0.4915235669672255 | 0 | 112.98618779279264500 |
| Q01_scale_0.5 | 0.5083549562923777 | 0.2756985848286924 | 0.2159464588789299 | 0 | 753.3599141811559500 |
| Q01_scale_2 | 0.13985789725884284 | 0.12243362101373851 | 0.73770848172741865 | 0 | -436.09642007885050750 |

</details>

### Sources

- [JCER October GDP survey](https://www.jcer.or.jp/jcer_download_log.php?f=eyJwb3N0X2lkIjozMzE1NCwiZmlsZV9wb3N0X2lkIjoiMTQyMDQxIn0=&post_id=33154&file_post_id=142041)
- [Cabinet Office GDP releases](https://www.esri.cao.go.jp/en/sna/data/sokuhou/files/2026/toukei_2026.html)

## Saved model results

| Saved version | Proposed answer | Bullseye | Partial only | Miss | Status |
|---|---:|---:|---:|---:|---|
| nov04_2026_v1 | 0.1 | 27.4% | 21.5% | 51.0% | saved proposal |
| nov04_2026_v2 | 0.1 | 27.4% | 21.5% | 51.0% | saved proposal |
| nov04_2026_v3 | 0.1 | 27.4% | 21.5% | 51.0% | saved proposal |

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
