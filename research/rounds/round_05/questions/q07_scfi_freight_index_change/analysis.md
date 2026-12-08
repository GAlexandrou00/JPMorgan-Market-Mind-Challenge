# Q07: SCFI composite percentage change November 6 to 13

## Question and resolution

The Shanghai Containerized Freight Index (SCFI) tracks what it costs to ship a container out of Shanghai to ports around the world, and it is published every Friday. By what percentage will the SCFI composite index change between its publication on Friday, November 6 and its publication on Friday, November 13?

Resolves on the SCFI composite index published by the Shanghai Shipping Exchange on Friday, November 13, compared with the composite published on Friday, November 6. The result is the percentage change between the two, to one decimal place.

Answer in percentage points, to 1 decimal place. Bullseye tolerance: ±1.7; partial tolerance: ±3, in the same units. The partial band includes bullseyes; “partial only” excludes them.

At the displayed 1,000-coin reference stake: 2,500 coins for a bullseye, 1,750 for a partial payout and 0 for a miss. The [saved definition](../../questions.json) records the full wording and accounting qualifications.

## Research and model

I used exact seven-day release-to-release changes in the SCFI composite. Both endpoints of the target window were still future observations. The corrected v4 law is distinct from the earlier v3 forecast and must not be combined with its probabilities.

**Latest current model: nov04_2026_v4.** Calculated answer **+0.5%**, partial-band confidence **45%**, proposed coins **0**. This exact 7-day correction supersedes the earlier v3 diagnostic below. See the current table and the appended correction history. All results remain unreviewed conditional proposals.

Earlier v3 research is retained below:

Saved conditional diagnostic, without independent scientific review: `-0.4` percentage_points; proposed confidence `44%` for the partial band including bullseyes, conditional on valid resolution; proposed coins `0`. 

The saved law and its inputs are linked below. Repeating the calculation checks its arithmetic; it does not establish source accuracy or predictive calibration.

Exact probabilities: bullseye `0.26702798694618474`, partial-only `0.17709326407759156`, miss `0.5558787489762237`. I did not estimate an unconditional void probability. Per 1000 conditional gross/net: `977.48317950124708000` / `-22.51682049875292000`. Reported-law 5th/median/95th percentiles: `{'0.05': '-8.3', '0.5': '0.3', '0.95': '11.8'}`.

Assumptions and limitations:

- This calculation did not receive an independently isolated scientific review.
- Gross/proportional payout, cash forfeiture and inclusive absolute bands require explicit conditional planning.
- SCFI COMPOSITE weekly percentage-change proxy from republisher, latest levels checked against SSE. Both 6 Nov denominator and 13 Nov numerator are future. Unconditional exact 7-day release-to-release change reference class; no current 30 Oct denominator substitution. First-release vintages unverified and sharp regime risk.
- HALF_UP is a conditional reporting convention, not newly verified publisher tie policy. Latent continuous laws have zero exact tie mass, so HALF_UP/HALF_EVEN/HALF_DOWN induce the identical reported law. Truncation is a separate structural stress. Reporting-rule VERIFIED inside this planning branch means the convention is fixed for the conditional calculation; original intake remains unconfirmed.

Retained fixed-answer structural sensitivities (no occurrence frequencies assigned):

<details>
<summary>Exact sensitivity results</summary>

| Scenario | Bullseye probability | Partial-only probability | Miss probability | Void probability | Expected net / 1,000 |
|---|---:|---:|---:|---:|---:|
| Q07_reporting_truncate | 0.2742607243486405 | 0.17607223754974556 | 0.54966703810161394 | 0 | -6.22177341634402000 |
| Q07_window_156 | 0.26702798694618474 | 0.17709326407759156 | 0.5558787489762237 | 0 | -22.51682049875292000 |
| Q07_window_52 | 0.28919798997223967 | 0.18288263200348153 | 0.5279193780242788 | 0 | 43.03958093669185250 |

</details>

### Exact-horizon correction —4 November 2026

The current model is **nov04_2026_v4**, superseding the earlier 5–9 day proxy class above. It retains 144 exact Friday-to-Friday 7 day pairs and executes 100*(later_composite/earlier_composite-1) from paired published indices with Decimal; the registered window rule selects 52. Both actual target releases remain future. Current calculated answer is **0.5%**, confidence **45%**, proposed coins **0**. Full law, two structural alternatives, source rerun and correction receipt: v4 package. The current portfolio vector is regenerated; other scientific laws reuse their unchanged versions. No approval or entry.

### Sources

- [Shanghai Shipping Exchange SCFI](https://en.sse.net.cn/currentIndex?indexName=scfi)
- [SCFI historical series used in the research](https://greenpacific.org/scfi-china-containerized-freight-index/)

## Saved model results

| Saved version | Proposed answer | Bullseye | Partial only | Miss | Status |
|---|---:|---:|---:|---:|---|
| nov04_2026_v1 | -0.4 | 26.7% | 17.7% | 55.6% | saved proposal |
| nov04_2026_v2 | -0.4 | 26.7% | 17.7% | 55.6% | saved proposal |
| nov04_2026_v3 | -0.4 | 26.7% | 17.7% | 55.6% | saved proposal |
| nov04_2026_v4 | 0.5 | 28.3% | 16.7% | 55.1% | saved proposal |

These are estimates for the saved model proposals. They were not recalculated at my final entry; displayed percentages may not sum to 100% after rounding.

Recorded information cutoffs: nov04_2026_v1: `2026-11-04T17:21:39.861101+00:00`; nov04_2026_v2: `2026-11-04T17:21:39.861101+00:00`; nov04_2026_v3: `2026-11-04T17:21:39.861101+00:00`; nov04_2026_v4: `2026-11-04T17:21:39.861101+00:00`.

The saved calculation is conditional on a valid resolution; an unconditional void probability was not estimated.

## Final entry and outcome

I did not allocate coins to this question. Its eventual outcome is not present in the retained result evidence.

## Files

- [Model inputs](model_inputs.json)
- [Saved model outputs](model_output.json)
- [Model code](model.py)

[Round overview](../../summary.md)
