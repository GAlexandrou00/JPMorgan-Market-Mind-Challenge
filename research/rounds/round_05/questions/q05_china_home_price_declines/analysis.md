# Q05: Count of Chinese cities with October new-home price declines

## Question and resolution

China’s National Bureau of Statistics tracks new home prices in 70 large and medium-sized cities every month. Of those 70 cities, how many will record a month-on-month fall in new home prices in October?

Resolves on the National Bureau of Statistics’ release of October 2026 sales price indices for 70 large and medium-sized cities, published November 16. The result is the number of cities whose month-on-month index for newly built commercial residential buildings is below 100.0; a reading of exactly 100.0 does not count as a fall.

Answer in cities, as a whole number. Bullseye tolerance: ±1; partial tolerance: ±6, in the same units. The partial band includes bullseyes; “partial only” excludes them.

At the displayed 1,000-coin reference stake: 3,000 coins for a bullseye, 2,000 for a partial payout and 0 for a miss. The [saved definition](../../questions.json) records the full wording and accounting qualifications.

## Research and model

I modelled the city count with a sparse Dirichlet baseline over 71 possible count values. The total prior concentration is one, giving 1/71 per category. Four observations do not justify treating 70 cities as independent trials or claiming calibration.

Saved conditional diagnostic, without independent scientific review: `48` cities; proposed confidence `84%` for the partial band including bullseyes, conditional on valid resolution; proposed coins `2500`. 

The saved law and its inputs are linked below. Repeating the calculation checks its arithmetic; it does not establish source accuracy or predictive calibration.

Exact probabilities: bullseye `0.8084507042253521126760563371`, partial-only `0.02816901408450704225352112681`, miss `0.1633802816901408450704225355`. I did not estimate an unconditional void probability. Per 1000 conditional gross/net: `2481.690140845070422535211265` / `1481.690140845070422535211265`. Reported-law 5th/median/95th percentiles: `{'0.05': '17', '0.5': '49', '0.95': '53'}`.

Assumptions and limitations:

- This calculation did not receive an independently isolated scientific review.
- Gross/proportional payout, cash forfeiture and inclusive absolute bands require explicit conditional planning.
- Only four 2026 months under current base. Dirichlet alpha 1 uniform prior is predeclared baseline; serial city correlation is not modeled as 70 independent trials. No calibration claim; prior sensitivity mandatory.
- alpha 0=1 is TOTAL Dirichlet concentration, not 1 percategory; alpha_j=1/71. Four observations give total posterior concentration 5. This sparse exchangeable-label prior does not model count geometry or serial persistence.
- HALF_UP is a conditional reporting convention, not newly verified publisher tie policy. Latent continuous laws have zero exact tie mass, so HALF_UP/HALF_EVEN/HALF_DOWN induce the identical reported law. Truncation is a separate structural stress. Reporting-rule VERIFIED inside this planning branch means the convention is fixed for the conditional calculation; original intake remains unconfirmed.

Retained fixed-answer structural sensitivities (no occurrence frequencies assigned):

<details>
<summary>Exact sensitivity results</summary>

| Scenario | Bullseye probability | Partial-only probability | Miss probability | Void probability | Expected net / 1,000 |
|---|---:|---:|---:|---:|---:|
| Q05_uniform_prior_only | 0.04225352112676056338028169011 | 0.1408450704225352112676056337 | 0.8169014084507042253521126743 | 0 | -591.5492957746478873239436623 |

</details>

### Sources

- [NBS September house-price release](https://www.stats.gov.cn/sj/zxfb/202610/t20261019_1965609.html)
- [NBS August house-price release](https://www.stats.gov.cn/sj/zxfb/202609/t20260915_1965304.html)

## Saved model results

| Saved version | Proposed answer | Bullseye | Partial only | Miss | Status |
|---|---:|---:|---:|---:|---|
| nov04_2026_v1 | 48 | 80.8% | 2.8% | 16.3% | saved proposal |
| nov04_2026_v2 | 48 | 80.8% | 2.8% | 16.3% | saved proposal |
| nov04_2026_v3 | 48 | 80.8% | 2.8% | 16.3% | saved proposal |

These are estimates for the saved model proposals. They were not recalculated at my final entry; displayed percentages may not sum to 100% after rounding.

Recorded information cutoffs: nov04_2026_v1: `2026-11-04T17:21:39.861101+00:00`; nov04_2026_v2: `2026-11-04T17:21:39.861101+00:00`; nov04_2026_v3: `2026-11-04T17:21:39.861101+00:00`.

The saved calculation is conditional on a valid resolution; an unconditional void probability was not estimated.

## Final entry and outcome

| Forecast | Actual | Confidence / 100 | Stake | Net coins | Outcome |
|---:|---:|---:|---:|---:|---|
| 48 | 49 | 84 | 2,500 | +5,000 | bullseye |

## Files

- [Model inputs](model_inputs.json)
- [Saved model outputs](model_output.json)
- [Model code](model.py)

[Round overview](../../summary.md)
