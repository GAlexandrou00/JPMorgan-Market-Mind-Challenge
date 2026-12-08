# Q03: US fuel-oil CPI change

## Question and resolution

The headline CPI figure is an average of more than 200 item categories, and the energy items inside it move far more than the total. In the September CPI report published on Wednesday, October 14 2026, what will be the seasonally adjusted percentage change from August to September in the Fuel oil index?

BLS CPI Table A, Fuel oil, August–September 2026 seasonally adjusted percent change.

Answer in percentage points, to 1 decimal place. Bullseye tolerance: ±0.9; partial tolerance: ±3, in the same units. The partial band includes bullseyes; “partial only” excludes them.

At the displayed 1,000-coin reference stake: 3,000 coins for a bullseye, 2,000 for a partial payout and 0 for a miss. The [saved definition](../../questions.json) records the full wording and accounting qualifications.

## Research and model

I used a discrete scenario distribution for fuel-oil CPI and compared the payoff bands across candidate answers. Historical target mismatch and uncertain pass-through remain important limitations.

### Current view and readiness

**ANALYTICAL JUDGMENT: propose +12.5%**, entered as `12.5`. Under the explicit fallback physical distribution below, bullseye / partial-only / miss probabilities are **29% / 44% / 27%**. These are approximate research probabilities with low-to-moderate reliability; the confidence slider is not specified. Distribution mean 12.95%, median 12.4%, central 80% interval 9.2–17.5%, central 90% interval 8.0–20.2%.

I used an explicitly limited fallback because the exact 2026 seasonal-factor cells were inaccessible. The completed EIA September monthly input was available, but the fallback still combined empirical proxy errors with subjective model-risk widening.

### Exact target and official mechanics

OFFICIAL FACT from question YAML: BLS CPI Table A, Fuel oil, August–September 2026 seasonally adjusted percent change, one-decimal answer. Bullseye error≤0.9 percentage point; partial-only 0.9<error≤3.0; miss>3.0. Reference 1,000-coin display payouts 3000 /2000 /0. Bonus conditions, gross-versus-profit meaning, other-stake scaling and confidence scoring were not established. No stake is proposed.

The saved definition does not specify a first-publication rule. **ASSUMPTION:** resolve on the printed one-decimal October 14 Table A figure named by the wording. A different competition vintage requires renewed review; a different convention would require an explicit definition change. The [BLS calendar](https://www.bls.gov/schedule/2026/10_sched.htm), inspected 17:56 UTC, independently schedules September CPI October 14 at 08:30 Eastern (12:30 UTC, 13:30BST). This is source evidence, not an official-definition rewrite. Expected lock is October 8 00:00BST (October 7 23:00 UTC), unconfirmed. Discovery occurred before that expected time; actual interface eligibility remains a human check.

### Fresh information and acquisition outcome

OBSERVED EVIDENCE: [EIA monthly NY Harbor No.2 heating-oil spot prices](https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?f=M&n=PET&s=EER_EPD2F_PF4_Y35NY_DPG), retrieved during 17:55 UTC October 7, shows July 3.803, August 4.119, **September 4.786 dollars/gallon**, release date 10/7/2026, next release 10/15/2026. Record this as a completed official monthly value. It replaces the saved incomplete 20-observation mean 4.78485; change to either bridge center is below 0.03 pp. The [daily endpoint](https://www.eia.gov/dnav/pet/hist/EER_EPD2F_PF4_Y35NY_DPGD.htm) inspected in the same window still carries 9/30 release and no Sep 30 daily value. Preserve this endpoint/cache inconsistency: do not fabricate a Sep 30 daily observation or its publication time. Monthly completion is established by the updated monthly table, not by a reconstructed daily average. Exact intraday EIA publication time is unknown; 17:55 UTC is my discovery window.

[BLS retail average fuel oil#2 through FRED](https://fred.stlouisfed.org/data/APU000072511), inspected 17:56 UTC: August 2026 5.145 dollars/gallon; source BLS, monthly NSA, last update September 11 07:35CDT. FRED reproduces BLS observations but does not establish archived predictor vintages. Its methodological warning is material: average prices measure levels; CPI indexes are preferred for changes. Wholesale NY Harbor and retailnational coverage differ.

[2026 BLS seasonal-factor page](https://www.bls.gov/cpi/tables/seasonal-adjustment/) was inspected 17:55 UTC; last modified February 13, 2026. Its linked [workbook](https://www.bls.gov/cpi/tables/seasonal-adjustment/seasonal-factors-2026.xlsx) exists but web parsing fails and two public-download attempts returned 403. **August/September SEHE01 cells, cell addresses and workbook hash are unknown.** There is no downloaded workbook. The earlier chat's2025 current SA/NSA ratio is not verified 2026 factor evidence and is not applied.

### Correction to saved historical evidence

The saved work's printed September targets are genuine release observations, but its claim that all are seasonally adjusted is false. Primary archive inspection finds fuel-oil rows footnoted “Not seasonally adjusted” in 2015, 2016, 2017, 2021, 2022 and 2023. The 2024/2025 rows have no such footnote. The 2018 archive failed this pass; its 0.3 remains saved evidence, not fresh verification. Thus the ten 2016–2025 folds are **heterogeneous printed-target proxy diagnostics**, not homogeneous first-release SA or vintage-clean backtests. Current historical EIA/BLS retail predictors also lack archived availability metadata. This correction reduces confidence and prohibits claims of demonstrated exact-target model superiority.

Fresh archive links: [2015](https://www.bls.gov/news.release/archives/cpi_10152015.htm), [2016](https://www.bls.gov/news.release/archives/cpi_10182016.htm), [2017](https://www.bls.gov/news.release/archives/cpi_10132017.htm), [2019](https://www.bls.gov/news.release/archives/cpi_10102019.htm), [2020](https://www.bls.gov/news.release/archives/cpi_10132020.htm), [2021](https://www.bls.gov/news.release/archives/cpi_10132021.htm), [2022](https://www.bls.gov/news.release/archives/cpi_10132022.htm), [2023](https://www.bls.gov/news.release/archives/cpi_10122023.htm), [2024](https://www.bls.gov/news.release/archives/cpi_10102024.htm), [2025](https://www.bls.gov/news.release/archives/cpi_10242025.htm). Access 17:57–18:00 UTC. Correct 2025 archive date is October 24; saved citation to 2021 does not establish 2025.

### Base rate and model comparison

Saved September printed outcomes 2015–2025: −2.4, 2.4, 8.2, 0.3, 0.6, −5.3, 3.9, −2.7, 8.5, −6.0, 0.6%. The unconditioned history has a center near 1%, inadequate for a month with wholesale+16.19%. It describes broad September variability, with adjustment-regime limitations, not the conditional current forecast.

A genuine isolated rerun uses the saved per-fold EIA/retail inputs; every input, prediction and actual-minus-prediction error is in the source recipe’s `calculation-results.json` output. Ten identical 2016–2025 folds; 2015 initializes expanding mean. No fitted coefficients or transformations. Metrics: MAE /RMSE /bias(prediction minus actual), pp:

| Method | MAE | RMSE | Bias |
|---|---:|---:|---:|
| Zero |3.85|4.82|−1.05|
| Prior-year expanding September mean |4.67|5.41|−0.16|
| Immediate proportional wholesale |4.63|6.19|−0.08|
| Fixed-dollar margin |2.19|2.98|−0.18|
| Equal current/prior-month proportional lag |2.26|3.36|−0.50|

These reproduce saved comparisons without relabeling them vintage-safe. Excluding 2024 reverses the narrow fixed-versus-lag ranking. Alternative current-month 25%/75% lag weights have MAE2.85/3.02 on these same 10 folds; inspected weights cannot establish independent selection skill.

Fixed-dollar current center =100×(4.786−4.119)/5.145 =12.9640%. Lag center =50×[(4.119/3.803−1)+(4.786/4.119−1)] =12.2512%. Direct wholesale percentage 16.19% is rejected as the central bridge because it assumes full immediate proportional retail transmission.

[EIA October 6 Winter Fuels Outlook](https://www.eia.gov/outlooks/steo/report/perspectives/2026/10-winterfuels/article.php), inspected 17:56 UTC, states wholesale changes generally reach retail fully over four-to-six weeks. This supports a lag channel but neither validates 50/50 weights nor measures September CPI. Both bridge models share wholesale data; their agreement is not independent confirmation. No published exact-target consensus or traded exact-target contract has been identified. Spot prices are observed physical proxy inputs, not market-implied probabilities; no risk-neutral conversion is performed.

### Predictive distribution: executable fallback

ASSUMPTION /ANALYTICAL JUDGMENT: put equal 50% weight on fixed-dollar and lag 50 model. For each model add each of its 10 raw actual-minus-prediction errors to its 2026 center, each year 1/10 weight. Preserve bias and 2024 tail; do not center residuals, select a winning model or average the two errors as independent measurements. This creates 20 weighted atoms. Residuals incorporate historical retail/basis/sampling and whichever adjustment was used in the printed historical release.

MODEL-RISK JUDGMENT: convolve every atom with offset−2, 0, +2 pp at 20%, 60%, 20% weights. This creates 60 atoms, rounded half-up to one decimal under the printed-resolution assumption. This widening is subjective and **not empirical calibration**. It addresses missing exact 2026 seasonal factors, changing adjustment status, vintage limitations and model selection. It adds variance 1.6pp² while preserving center. Independence of this overlay is a simplifying scenario assumption; seasonality/basis risks may be dependent. It is not a hard tail bound. The retained residual tail allows about 20% before-widening miss risk rather than forcing all mass near the center.

Seasonal uncertainty has a concrete empirical scale: 2024 archive NSA indexes 349.383→334.792 imply−4.1765% while printed SA is−6.0%, correction−1.8235 pp.2025 NSA347.565→348.399 implies+0.23995%, printed SA+0.6%, correction+0.36005 pp. Historical corrections therefore changed sign. A pragmatic ±2 pp widening covers these two observed scales at ordinary outcomes, but **does not prove a2026 factor bound**. Stress-shift the entire distribution−2 pp/+1 pp separately; do not add the earlier+0.5 claim as verified. Applying a new explicit factor to residual-calibrated predictions requires removing/redefining historical adjustment contributions to avoid double counting.

MODEL OUTPUT: mean 12.95%; median 12.4%; q10/q90=9.2/17.5%; q05/q95=8.0/20.2%. Predictive distribution and 60 weights are machine-readable in proposal.json. Tiny samples and subjective widening mean quantiles are approximate scenario coverage, not validated frequentist coverage.

### Candidate-answer analysis

All bands use Decimal inclusive boundaries after print rounding. For 12.5: bullseye 11.6–13.4%, partial-or-better 9.5–15.5%. Output 29% bullseye, 44% partial-only, 27% miss. Reference probability-weighted display amount 1750 coins; unknown semantics prohibit calling this expected net return.

| Answer | Bullseye | Partial-only | Miss | Reference display |
|---|---:|---:|---:|---:|
|12.0|28%|44%|28%|1720|
|12.4|29%|41%|30%|1690|
|12.5|29%|44%|27%|1750|
|12.6|30%|43%|27%|1760|
|12.7|27%|46%|27%|1730|
|13.0|27%|42%|31%|1650|

12.6 is nominally best among the inspected 11.0–14.5 grid, but a10 coin difference from 12.5 is immaterial relative to model uncertainty. Proposal 12.5 favors a stable rounded center; no claim of a globally optimal contest answer or portfolio optimizer. No bonus benefit is modeled.

At 12.5, sensitivity(no extra widening)35/45/20%; widening±3 pp 25/41/34%; fixed-only 26/46/28%; lag-only 32/42/26%; omit 2024 32.2/48.9/18.9%; shift−2 pp 19/38/43%; shift+1 pp 27/45/28%. The 19–35% bullseye and 19–43% miss spread demonstrates limited reliability. Keep 2024 in the main distribution: deleting an adverse influential observation understates upper-tail model error.

### Arguments and invalidation

Higher: September wholesale 16.19% rise, late August increases still passing through, margins compressed or retail pricing faster than average. Lower: four-to-six-week transmission, fixed-dollar rather than percentage pass-through, CPI collection before September price peak, national retail coverage and seasonal correction. The completed monthly value changes little; larger remaining uncertainty is retail/index mapping, not the missing daily close. September reference period is complete; new October spot prices should not be inserted as September data.

### Monitoring and update history

New Oct 7 monthly 4.786 replaces 4.78485, with <0.03 pp centre effect. Fresh archive audit reveals NSA footnotes, prompting explicit reclassification and broadening. 

Before lock: acquire accessible official SEHE01 factor cells if possible, confirm interface lock and printed/first-release resolution convention. Rerun only if a genuinely new eligible input or methodology change arises; renew research review for material differences. Primary sources are EIA monthly/daily, BLS factor tables and calendar. Post-lock: October 14BLS release is resolution evidence, not an opportunity to change the submission. Preserve initial Table A and any later revisions separately. When outcome resolves, assess proposal errors versus actually submitted forecast, coverage and adjustment-regime failure; do not infer calibrated skill from one question.

### Answer comparison and retained stresses

At my reviewed answer, the saved bullseye estimate was 29.00%; the lowest retained stress estimate was 19. These estimates were not calibrated frequencies.

## Saved model results

| Saved version | Proposed answer | Bullseye | Partial only | Miss |
|---|---:|---:|---:|---:|
| desktop_20261007_v1 | 12.5 | 29.0% | 44.0% | 27.0% |

These estimates describe the saved model proposals, not calibrated success rates. Percentages are rounded for display; exact scores remain in [model_output.json](model_output.json).

## Final entry and outcome

| Forecast | Actual | Confidence / 100 | Stake | Net coins | Outcome |
|---:|---:|---:|---:|---:|---|
| 12.5 | 15.3 | 40 | 250 | +250 | partial only |

## Files

- [Model inputs](model_inputs.json)
- [Saved model outputs](model_output.json)
- [Model code](model.py)

[Round overview](../../summary.md)

### Source calculations

The source recipe and input files for each version are listed in [model_inputs.json](model_inputs.json). Use the [source runner](../../../../scripts/run_source_model.py) to copy them to a fresh output directory and run the calculation. `model.py` reconstructs and scores the saved law.
