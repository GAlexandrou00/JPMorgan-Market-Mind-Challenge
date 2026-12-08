# Q10: Economics Nobel laureates’ average age

## Question and resolution

The Royal Swedish Academy of Sciences announces the 2026 Sveriges Riksbank Prize in Economic Sciences on Monday, October 12 2026. The prize can be awarded to up to three laureates. What will be the average age, in completed years on announcement day, of the 2026 laureates?

Arithmetic mean of each laureate’s completed age on October 12, 2026; up to three laureates.

Answer in years, to 1 decimal place. Bullseye tolerance: ±3.7; partial tolerance: ±6.5, in the same units. The partial band includes bullseyes; “partial only” excludes them.

At the displayed 1,000-coin reference stake: 2,500 coins for a bullseye, 1,750 for a partial payout and 0 for a miss. The [saved definition](../../questions.json) records the full wording and accounting qualifications.

## Research and model

I used a discrete distribution of average laureate ages and scored the permitted answers. Averaging several ages can produce fractional outcomes even though the requested forecast has one decimal place.

### Exact target and announcement

Official YAML: calculate each 2026 laureate's completed integer age on **October 12, 2026**, then take the unweighted arithmetic mean across one, two or three laureates. Do not weight by prize share or use 2026 minus birth year without the birthday comparison. The submitted answer has one decimal; retain the actual mean as an exact integer/half/third before scoring. Authority is the Nobel organisation's published birth dates. [Official announcement calendar](https://www.nobelprize.org/prizes/about/prize-announcement-dates/) confirms October 12, 11:45CEST at the earliest (09:45 UTC); this is not December ceremony age. Economics 2026 winners have not been announced as of this research cutoff and are not included in inputs.

For DOB(b Y, b M, b D), age=2026−b Y−indicator[(10, 12)<(b M, b D)]. Birthday October 12 counts as completed; October 13 does not. Equal-person mean can differ from prize-share mean. Bullseye error<=3.7 years; partial-only 3.7<error<=6.5; miss beyond. Payout 2500/1750/0 at 1000 reference; scaling and net-profit interpretation were not established.

### Official data and correction audit

Preserved original official API responses exactly match both byte hashes in prior computed snapshot 1a6262…: laureates SHA54 aea 8… and prizes SHA6 af 7d0…. They cover 99 laureates, 57 annual awards 1969–2025. Original acquisition completed before the 12:30:13 UTC evidence timestamp; its exact retrieval second was not preserved. Fresh 18:17:24 UTC attempts returned 403, so this report does not pretend to have a successful new API download. Raw bodies, prior snapshot and source provenance are included.

95 birth dates are exact; four official API dates contain year only: Paul Romer 1955, David Card 1956, Simon Johnson 1963, James Robinson 1960. Each can take either adjacent completed age; enumerate all 16 consistent endpoint scenarios without inventing birthdays. Equal endpoint-scenario averaging is an epistemic judgment, not 16 independent historical samples or a verified birthday distribution. If a2026 winner's authoritative birth date remains incomplete, resolve using another official Nobel biography or report the resulting actual-age interval; do not invent a birthday.

The saved 2022 API date erroneously says 2011-10-10; preserved [official 2022 press release](https://www.nobelprize.org/prizes/economic-sciences/2022/press-release/) establishes 2022-10-10. A new audit also found API2018 date 2018-10-01; [official 2018 release](https://www.nobelprize.org/prizes/economic-sciences/2018/press-release/) says October 8. Corrected in the new ledger. The 2018 change leaves Nordhaus's exact age and Romer's unknown-birthday bounds unchanged. The remaining annual announcement dates are API-derived and were not individually reverified against all 57 releases. All dates are October and correctyear after corrections; boundary-sensitive completed ages remain an audit limitation. No API body or previous artifact was rewritten.

### Genuine baseline comparisons

Annual means preserve exact Fractions and treat each award year equally; pooling 99 person ages would overweight multi-winner years. Historical winner counts: 26 one-person, 20 two-person, 11 three-person awards. All 16 endpoint scenarios use the same 32 held-out years 1994–2025, minimum 25 preceding annual observations, no current-year training. Eight original expanding/trailing mean/median baselines were reproduced exactly; added expanding OLS trend, 20 year OLS trend, fixed 50% expanding/50% recent 15 shrinkage and count ablation on identical folds. These are retrospective current-API-vintage comparisons, not archived real-time publication-vintage validation.

| Method | MAE across birthday scenarios | RMSE | Bullseye folds /32 |
|---|---:|---:|---:|
| Expanding mean |5.724–5.771|7.088–7.123|12|
| Recent 20 mean |5.824–5.873|7.221–7.261|13|
| Fixed 50/50 shrinkage |5.821–5.869|7.245–7.282|13|
| Expanding trend |5.839–5.888|7.448–7.486|13|
| Recent 20 trend |6.134–6.191|8.020–8.059|15|

Expanding mean remains the simple selected center because overall MAE/RMSE favor it and the trend's extra bullseyes accompany larger errors. Selection is based on these research comparisons; no untouched validation set proves that post-comparison choice. No ensemble weight was fitted on evaluation folds. Predeclared shrinkage means the specified 50/50 rule was fixed before this added experiment, not fitted to results. Historical hit counts are diagnostic, not 2026 calibrated probabilities.

Count ablation uses only past counts and ages. For each training set, historical count probability times same-count mean sums exactly to the unconditional expanding mean; identity verified for everyfold/scenario. The 2026 count probabilities 26/57, 20/57, 11/57 and conditional means do not add new information. An oracle diagnostic using the held-out actual count is explicitly excluded from deployable predictions; even its MAE 5.915–5.964 is worse here. Jointly selected laureates are dependent, so independently drawing individual ages and dividing variance by winner count is unjustified.

### Physical predictive law

Endpoint-specific 2026 expanding centers range 66.96784–66.99415; equal-scenario center 66.98099. For every scenario and each 32 fold, take the uncentered error **actual−past-only expandingmean**, and add it to that scenario's2026 center. Do not subtract average residual: its 0.094–0.138 year bias is retained. This produces 512 scenario/error combinations but only 32 historical outcomes. Raw predicted mean 67.09670.

For 95% of physical mass, convolve this empirical law with a judgment drift kernel−2 years 15%, 0 years 70%, +2 years 15%. This broadens regime risk without pretending to estimate drift statistically. Add 5% uniform mass over valid annual completed-age mean outcomes 40–95 as an explicit outlier reserve. Existing residual-plus-drift support 50.72–82.43 is inside these bounds, so no empirical branch is clipped. Tail bounds and 5% weight are judgmental; smaller/larger plausible tail choices are material research limits.

Map each empirical translated value to its surrounding valid integer/half/third outcomes using mean-preserving linear interpolation. This creates a coherent actual-mean lattice rather than impossible arbitrary decimal-age outcomes or premature one-decimal rounding. Tail uses the same 221-value lattice. Mixing and scoring preserve exact rational masses; reported decimals are precision 40 representations. The lattice projection is an approximation to the unknown committee-selection distribution and is explicitly exposed.

Distribution quantiles: 5%=54⅓, 10%=56⅓, 50%=67⅔, 90%=77⅓, 95%=79. Lower means can arise from younger researchers or a multi-person group; higher means from later recognition or an older single laureate. Scientific-theme rotation and joint selection can change the regime. No current Nobel candidate shortlist is authoritative: [Nobel nominations](https://www.nobelprize.org/nomination/) remain confidential for 50 years. Clarivate's [September 17, 2026 Citation Laureates release](https://clarivate.com/news/clarivate-reveals-citation-laureates-2026-recognizing-transformative-scientific-breakthroughs/) is current contextual information, not demonstrated same-year age predictive skill. It receives zero numerical weight. Candidate betting markets, if acquired, would need joint winner/count probabilities and birth dates; individual-name prices alone would not identify p(mean age). No such lawful complete distribution was acquired.

### Candidate scoring and fragility

Exact 0.0–100.0 one-decimal grid, inclusive verified tolerances. Maximum displayed reference amount at 66.0 is 1309.2549; maximum PB at 69.0 is 40.3348%, but displayed amount 1238.4576. The proposal's lower answer captures more partial-only outcomes. No stake or net expected-profit claim follows.

At 65.9, displayed amount 1279.7508; 66.1, 1286.5943; 67.0, 1271.9282. Thus the exact optimum is partly a feature of discrete tolerance windows. The unsmoothed empirical expanding-mean law also chooses 66.0 for amount but 70.0 for PB; fixed-shrinkage residual law chooses 66.5 foramount and 69.3 for PB. These are real sensitivity runs, not alternative fitted ensembles. Baselinechoice, lattice interpolation, endpoint weighting and tail assumptions can matter more than an optimal decimal. They do not establish 40% bullseye calibration from 32 outcomes.

### Monitoring and revisions

Accept expanding annual mean, uncentered empirical errors, endpoint averaging, mean-preserving lattice, judgment drift/tail and stated date/vintage limitations. These choices are implemented concretely in isolated research artifacts for review; no production model or approval state is changed. Preserve earlier “unavailable runtime” research as superseded by genuine run evidence, rather than mistake it for the current status. Earlier participant approval does not cover this new method/version.

Monitor official biographies/date corrections, nomination/candidate evidence only if it provides validated age distribution information, and official October 12 announcement. At resolution preserve official winner IDs, full DOBs, completed ages and exact arithmeticmean; do not use a later ceremony age. Code/results/annual outcomes are fully reproducible in this folder. Repositories, Q08 and earlier completed packages remain unchanged.

### Answer comparison and retained stresses

At my reviewed answer, the saved bullseye estimate was 36.85%; the lowest retained stress estimate was 36. These estimates were not calibrated frequencies.

## Saved model results

| Saved version | Proposed answer | Bullseye | Partial only | Miss |
|---|---:|---:|---:|---:|
| desktop_20261007_v1 | 66.0 | 36.9% | 22.2% | 41.0% |

These estimates describe the saved model proposals, not calibrated success rates. Percentages are rounded for display; exact scores remain in [model_output.json](model_output.json).

## Final entry and outcome

| Forecast | Actual | Confidence / 100 | Stake | Net coins | Outcome |
|---:|---:|---:|---:|---:|---|
| 66 | 77 | 50 | 250 | -250 | miss |

## Files

- [Model inputs](model_inputs.json)
- [Saved model outputs](model_output.json)
- [Model code](model.py)

[Round overview](../../summary.md)

### Source calculations

The source recipe and input files for each version are listed in [model_inputs.json](model_inputs.json). Use the [source runner](../../../../scripts/run_source_model.py) to copy them to a fresh output directory and run the calculation. `model.py` reconstructs and scores the saved law.
