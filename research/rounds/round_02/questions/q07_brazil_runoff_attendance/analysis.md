# Q07: Brazil presidential runoff attendance

## Question and resolution

Brazil's presidential election goes to a second round on Sunday, October 25. Around 155 million Brazilians are registered to vote, and voting is compulsory for most adults. How many people will cast a vote in the second round of the presidential election, as reported by the Superior Electoral Court?

Resolves on the total number of voters recorded by the TSE for the presidential second round on October 25, in millions to two decimal places.

Answer in millions of voters, to 2 decimal places. Bullseye tolerance: ±.8; partial tolerance: ±2.5, in the same units. The partial band includes bullseyes; “partial only” excludes them.

At the displayed 1,000-coin reference stake: 3,000 coins for a bullseye, 2,000 for a partial payout and 0 for a miss. The [saved definition](../../questions.json) records the full wording and accounting qualifications.

## Research and model

I reconciled the first-round voting population and modelled second-round participation with historical rate changes, inertia and a wider tail. Reporting and population-coverage scenarios remain separate. The small number of elections cannot calibrate these probabilities.

### Information set and limitations

Confidence, bonuses, payout scaling and gross/profit remain unconfirmed mechanics; arbitrary-stake planning is conditional. Partial-only excludes bullseye. All probabilities are model estimates; source reproducibility does not establish predictive calibration. Monitoring is not scheduled, and missing checks remain explicit gaps.

### Q07: numerical turnout research update, 14 October 2026

**Provisional analytical answer: 125.10 million presidential second-round attendees.** The central model gives bullseye 34.16%, partial-only 46.93%, miss 18.91% and expected **displayed** payout 1,963.30 coins at the observed 1,000 reference stake. This is an uncalibrated model-conditioned proposal. Reference payout variance is 1,096,714 coins². No net-profit or portfolio recommendation is implied.

The full distribution has mean 124.87m, median 125.09m and central 95% model interval 120.33–129.22m. Those limits describe the chosen probability law, not a validated confidence interval. At 125.10, the specified stress models span bullseye 20.98–60.11%, miss 7.32–36.91%, and displayed EV1,510.67–2,454.76. Maximin within that stress set gives 125.02m; minimax-regret gives 124.89m. Their closeness reflects the specified family, not proof of robustness to every possible model.

### New evidence and target reconciliation

The 13 October WUSF headline says more than 119 million voted. It is a lower bound with no precise attendance denominator; it must not become a119m turnout anchor. Essential current administrative table acquisition, rather than repeated old news research, resolved the main definition trap: the TSE-attributed complete first-round table gives **125,275,835 total attendees =119,300,788 valid +2,300,798 blank +3,674,249 null ballots**. The [opened Exame table](https://exame.com/eleicoes/2026/apuracao/primeiro-turno/presidente/mapa-de-apuracao/) is dated 5 October 12:51 Brasília. A second dashboard identifies the underlying TSE presidential totalization PDF. Those replicas share one source and are not independent observations. Their exact numbers were newly acquired 14 October, not newly released 14 October.

This strongly supports the 125.276m first-round attendance anchor and shows why 119.301m validvotes are the wrong target. Primary TSE ZIP extraction remains unavailable. The displayed electorate/attendance/abstention identity still leaves 384 people unexplained against the effective 158,745,463 electorate, small relative to bands but retained as a data-quality caveat. The earlier Senado rounded 33.4m absentee and Carter 79.8% turnout reports remain alternate low-weight source branches. Their discrepancy is not declared conclusively repaired.

No verified 13–14 October national attendance correction or exact-target professional turnout forecast emerged from the bounded refresh. Candidate vote-share polls are not turnout-count evidence; no partisan probability or recommendation is generated.

### Historical inputs actually obtained

| Election | First-round attendance | Second-round attendance | Common electorate | Rate change |
|---|---:|---:|---:|---:|
|2014|115,122,883|112,683,879|142,822,046|−1.708 percentage points|
|2018|117,364,560|115,933,451|147,306,275|−0.972 percentage points|
|2022|123,682,372|124,252,796|156,454,011|+0.365 percentage points|

This is a three-election descriptive empirical anchor, not a fitted forecasting sample.2014 first/electorate comes from TRE-GO's institutional account; second comes from TRE-TO national reporting. Institutional second counts differ by 521.2018 first is TSE totalization, second is the previously acquired TSE judgment excerpt; another later historical source changes the first count by 94.2022 first is an OAS electoral observer summary of TSE data; second is the previously inspected TSE complete report. These tiny vintage differences do not materially affect contest bands, but prevent claiming harmonized first-publication vintages. The source links and acquisition limitations are recorded in this note. Only three pairs means no credible calibration claim or learned ensemble weight.

### Model choices, all explicit

The main first-round branch uses 125.275835m with 90% own judgment weight, Senado-derived 125.345463m with 5%, Carter-derived 126.678879m with 5%. This discounts the unresolved broad reports against the exact complete table without treating multiple replicas as independent evidence.

Process mixture: 60% historical first-to-second **rate change**, mapped onto the 2026 electorate, with 2014/2018/2022 weights 15/25/60; 35% modest inertia centered 0.3m below the first-round count; 5% wide physical-tail branch centered 1.3m below. The recent 2022 cycle receives more weight because it is closest in time and includes recent transport/access conventions; this is judgment, not estimated predictive superiority.

The respective Laplace scales are 0.55m, 1.7m, 5m. They describe explicitly assumed model discrepancy, not inferred sigma or empirically calibrated residual errors. Extra mobility/access participation shifts−0.6/0/+0.6m use 20/60/20%; snapshot deductions 0/−0.3/−1m use 93/5/2%; small population-coverage deductions 0/−0.25m use 97/3%. Those branches average uncertainty about access, reporting and national coverage. Their probabilities and assumed independence are research assumptions, not measured causal effects or official mechanics.

Central and nine variants include equal-history, earlier-cycle decline, 2022-only change, both alternate first-count branches, lower/higher participation shifts, wider tails and an unchanged-count baseline. No model parameters were selected by minimizing historical prediction errors. No backtest accuracy or probability calibration is claimed.

### What was run and checked

The source calculation generated the predictive law and candidate metrics. The law integrates continuous Laplace mixture mass into every 0.01m bin across physical turnout 0–158.745463m, exporting rounded outcomes 0.00–158.75. Full physical tails are retained rather than renormalizing a favorable central region. Every physical bin has positive mass. **All 15,876 two-decimal candidate answers** were scored, including extreme candidates; no hidden answer window forces the optimum.

Bullseye ±0.8m is evaluated first, partial-only lies outside it and within±2.5m, miss is outside both. Inclusive boundaries are a documented local convention awaiting official boundary confirmation. The payouts 3,000/2,000/0 are displayed reference amounts; scoring computes expected displayed payout and payout variance. Central-best calculations were independently cross-checked with Decimal comparisons, probability sums and physical support validated, and the attendance identity checked. verification.json records the checks. These are implementation/data checks, not predictive validation.

### Limits and next use

The weakest assumptions are historical-regime weights, discrepancy widths and the independence of judgment branches. Different reasonable histories move individual model optima from 123.61m to 126.46m. Statistical precision to two decimals serves contest input/scoring; it does not mean turnout is known within 10,000 voters.

Age composition, transport implementation, weather and reporting coverage remain incompletely modeled. Primary TSE access and official final/election-night/correction/overseas settlement rules remain unresolved. I retained the evidence, tails and stress variants for comparison.

### Outcome and allocation review: 21 October 2026

At the reviewed model answer 125.10, the bullseye estimate was 34.16%; the lowest retained stress estimate was 20.98%. These are uncalibrated model estimates. My final entry and outcome are listed below.

## Saved model results

| Saved version | Proposed answer | Bullseye | Partial only | Miss |
|---|---:|---:|---:|---:|
| oct14_2026_v1 | 125.10 | 34.2% | 46.9% | 18.9% |

These estimates describe the saved model proposals, not calibrated success rates. Percentages are rounded for display; exact scores remain in [model_output.json](model_output.json).

## Final entry and outcome

| Forecast | Actual | Confidence / 100 | Stake | Net coins | Outcome |
|---:|---:|---:|---:|---:|---|
| 125.10 | 128.24 | 34 | 1,750 | -1,750 | miss |

## Files

- [Model inputs](model_inputs.json)
- [Saved model outputs](model_output.json)
- [Model code](model.py)

[Round overview](../../summary.md)

### Source calculations

The source recipe and input files for each version are listed in [model_inputs.json](model_inputs.json). Use the [source runner](../../../../scripts/run_source_model.py) to copy them to a fresh output directory and run the calculation. `model.py` reconstructs and scores the saved law.
