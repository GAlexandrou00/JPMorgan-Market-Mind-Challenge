# Q10: Sony July–September 2026 PS5 unit shipments

## Question and resolution

Sony reports how many Play Station 5 consoles it shipped each quarter, one of the few hardware numbers in gaming that is published every three months. How many PS5 units, across all models including the PS5 Pro, will Sony report shipping in July to September 2026, in its fiscal second-quarter results on Thursday, November 5?

Resolves on the PS5 hardware unit sales figure for July–September 2026 as stated in Sony Group’s fiscal 2026 second-quarter results materials, published on November 5, in millions of units to one decimal place.

Answer in million units, to 1 decimal place. Bullseye tolerance: ±0.29; partial tolerance: ±0.5, in the same units. The partial band includes bullseyes; “partial only” excludes them.

At the displayed 1,000-coin reference stake: 2,500 coins for a bullseye, 1,750 for a partial payout and 0 for a miss. The [saved definition](../../questions.json) records the full wording and accounting qualifications.

## Research and model

I examined a sparse seasonal bridge and retained multiplicative and same-quarter alternatives. The recommendation was later withdrawn. My observed final entry and its partial payout remain separate from that withdrawn analytical recommendation.

**Current entry recommendation withdrawn:** the earlier 99% confidence and 2500-coin sizing lack support across the retained seasonal models. The previous calculations remain below for audit. See the correction.

Saved conditional diagnostic, without independent scientific review: `2.9` million_units; proposed confidence `99%` for the partial band including bullseyes, conditional on valid resolution; proposed coins `2500`. 

The saved law and its inputs are linked below. Repeating the calculation checks its arithmetic; it does not establish source accuracy or predictive calibration.

Exact probabilities: bullseye `0.4521213057147583`, partial-only `0.5332485976466251`, miss `0.0146300966386166`. I did not estimate an unconditional void probability. Per 1000 conditional gross/net: `2063.4883101684896750` / `1063.4883101684896750`. Reported-law 5th/median/95th percentiles: `{'0.05': '2.4', '0.5': '3.0', '0.95': '3.3'}`.

Assumptions and limitations:

- This calculation did not receive an independently isolated scientific review.
- Gross/proportional payout, cash forfeiture and inclusive absolute bands require explicit conditional planning.
- Five Q2-minus-Q1 seasonal changes; corrected current-vintage FY25 Q2=4.0 versus first 3.9. Additive seasonal model is sparse provisional, not calibrated. Multiplicative seasonality and same-quarter-level alternatives retained.
- HALF_UP is a conditional reporting convention, not newly verified publisher tie policy. Latent continuous laws have zero exact tie mass, so HALF_UP/HALF_EVEN/HALF_DOWN induce the identical reported law. Truncation is a separate structural stress. Reporting-rule VERIFIED inside this planning branch means the convention is fixed for the conditional calculation; original intake remains unconfirmed.

Retained fixed-answer structural sensitivities (no occurrence frequencies assigned):

<details>
<summary>Exact sensitivity results</summary>

| Scenario | Bullseye probability | Partial-only probability | Miss probability | Void probability | Expected net / 1,000 |
|---|---:|---:|---:|---:|---:|
| Q10_ratio_seasonality | 0.029354421229119618 | 0.543241436185694782 | 0.4274041425851856 | 0 | 24.058566397764913500 |
| Q10_reporting_truncate | 0.49854151106611305 | 0.47216733334159215 | 0.0292911555922948 | 0 | 1072.64661101306888750 |
| Q10_same_quarter_level | 0.08967085635125795 | 0.23342693937347805 | 0.676902204275264 | 0 | -367.32571521826853750 |

</details>

Update 2026-11-04T21:48:34.827115+00:00: withdrawn as an entry recommendation after I challenged the assumptions. No new numerical model, confidence, stake, approval or competition entry was created.

### Sources

- [Sony FY2026 Q1 financial supplement](https://www.sony.com/en/SonyInfo/IR/library/presen/er/pdf/26q1_supplement.pdf)
- [Sony Interactive Entertainment sales data](https://sonyinteractive.com/en/our-company/business-data-sales/)

## Saved model results

| Saved version | Proposed answer | Bullseye | Partial only | Miss | Status |
|---|---:|---:|---:|---:|---|
| nov04_2026_v1 | 2.9 | 45.2% | 53.3% | 1.5% | withdrawn |
| nov04_2026_v2 | 2.9 | 45.2% | 53.3% | 1.5% | withdrawn |
| nov04_2026_v3 | 2.9 | 45.2% | 53.3% | 1.5% | withdrawn |

These are estimates for the saved model proposals. They were not recalculated at my final entry; displayed percentages may not sum to 100% after rounding.

Recorded information cutoffs: nov04_2026_v1: `2026-11-04T17:21:39.861101+00:00`; nov04_2026_v2: `2026-11-04T17:21:39.861101+00:00`; nov04_2026_v3: `2026-11-04T17:21:39.861101+00:00`.

The saved calculation is conditional on a valid resolution; an unconditional void probability was not estimated.

## Final entry and outcome

| Forecast | Actual | Confidence / 100 | Stake | Net coins | Outcome |
|---:|---:|---:|---:|---:|---|
| 2.9 | 2.6 | 99 | 2,500 | +1,875 | partial only |

The partial payout on my final entry does not validate the withdrawn recommendation.

## Files

- [Model inputs](model_inputs.json)
- [Saved model outputs](model_output.json)
- [Model code](model.py)

[Round overview](../../summary.md)
