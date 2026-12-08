# Q01: UK June–August unemployment

## Question and resolution

On Tuesday, October 20, the Office for National Statistics will publish its labour market report. What will be the official UK unemployment rate reported for the three months to August?

Resolves on the headline UK unemployment rate (aged 16+, June–August) as first published in the ONS labour market release on October 20. Later revisions do not change the result.

Answer in percentage points, to 1 decimal place. Bullseye tolerance: ±.11; partial tolerance: ±.2, in the same units. The partial band includes bullseyes; “partial only” excludes them.

At the displayed 1,000-coin reference stake: 2,500 coins for a bullseye, 1,750 for a partial payout and 0 for a miss. The [saved definition](../../questions.json) records the full wording and accounting qualifications.

## Research and model

I combined seven historical headline unemployment changes with stabilization, employment-weakness and wider-error scenarios. The regimes are averaged once. Their weights and smoothing are judgments, and overlapping labour-market windows leave very little independent calibration evidence.

### Information set and limitations

Confidence, bonuses, payout scaling and gross/profit remain unconfirmed mechanics; arbitrary-stake planning is conditional. Partial-only excludes bullseye. All probabilities are model estimates; source reproducibility does not establish predictive calibration. Monitoring is not scheduled, and missing checks remain explicit gaps.

### Q01 modeling update: 14 October 2026

**Analytical recommendation: 4.9%.** This is an admissible one-decimal answer, not an official entry. I calculated a conditional scenario mixture. Central bullseye **68.5%**, partial-only **17.8%**, miss **13.7%**. These are conditional judgmental probabilities, not calibrated forecasts.

Expected **displayed** reference-stake payout: **2024.2 coins** for a1,000 coin reference; variance **729533.3 coins²**, standard deviation **854.1 coins**. This is not established net profit or gross return. No arbitrary-stake scaling or allocation is performed.

### New information review

[13 October DWP parliamentary answer](https://questions-statements.parliament.uk/written-questions/detail/2026-09-15/901465) repeats employment+243,000 and unemployment+83,000 over the year from the earlier information set. It is a new publication containing old information; zero numerical update.

[14 October Defra rural compendium](https://www.gov.uk/government/statistics/quarterly-rural-economic-bulletin) updates rural England labour topics, a geographical/reference-period mismatch. No exact new June–August UK16+ headline was acquired; no numerical weight.

[Forex Factory's October 20 calendar](https://www.forexfactory.com/calendar?day=oct20.2026), refreshed snapshot printed 14 October 17:58BST, still has a blank unemployment forecast cell and previous 4.9. The latest-release 5.0 forecast shown by other pages belongs to September, not October. **No fresh eligible exact survey median was verified.** Earlier evidence and the eight dated ONS bulletin headlines were reused from the 13 October dossier. Search hits for older news were excluded from fresh evidence; no all-history news rescan was undertaken.

### Model and conditional assumption tree

The retained history contains seven first-headline changes: 0, −0.3, +0.1, −0.1, 0, 0, 0 pp. Keep their actual signs, including the −0.3 case. Their median is zero and last published headline 4.9. A declared widening kernel puts 20% at−0.1, 60% at 0 and 20% at+0.1 pp. It is a model-risk allowance, not measured additional survey noise.

Three **joint** regimes are averaged, summing to 100%:

- **50% stabilization/offsetting participation:** smoothed historical changes about 4.9; conditional centre offset−0.1 with 15% or 0 with 85%.
- **35% employment weakness reaching unemployment:** same law, conditional offset 0 with 15%, +0.1 with 65%, +0.2 with 20%.
- **15% wider sampling/seasonal/unobserved shift:** symmetric discrete geometric law centred 4.9, q0.60, normalized over the true physical 0–100% one-decimal grid.

These conditional paths explicitly average downward, unchanged, moderate-upward and stronger-upward possibilities. They do not multiply supposedly independent probabilities of payroll weakness, claimantcount, recruitment and participation. Empirical kernel convolution is an explicitly stated mathematical simplification. Regime weights and within-regime shift weights are analyst judgments, not maximum-likelihood estimates. The 15% wider component is **not** a measured probability the entire PMF iswrong.

Why these choices: overlapping rolling windows and repeated 4.9 readings justify substantial persistence; payroll/candidate weakness justify a modest upward branch; marginal target-period hiring improvement and participation movements preserve stable/lower branches. Tiny dependent historical sample and LFS quality risks require visible wider support. No Normal sigma is invented from ONS sampling variability. Finite support includes all physically possible one-decimalrates, retaining even tiny tailmass rather than asserting a narrow bounded forecast.

### Candidate answers

| Answer% | Bullseye | Partial-only | Miss | Expected displayedcoins |
|---:|---:|---:|---:|---:|
| 4.7 | 30.4% | 31.8% | 37.8% | 1316.6 |
| 4.8 | 53.7% | 28.5% | 17.8% | 1841.9 |
| 4.9 | 68.5% | 17.8% | 13.7% | 2024.2 |
| 5.0 | 61.9% | 19.6% | 18.6% | 1889.3 |
| 5.1 | 35.4% | 30.0% | 34.6% | 1410.7 |
| 5.2 | 13.6% | 22.8% | 63.6% | 739.4 |

Every physically admissible 0.0–100.0 one-decimal candidate was evaluated and saved, not just these six. Integer-tenths arithmetic exactly implements absolutepp distance≤0.11 bullseye, >0.11 and≤0.2 partial-only, including boundaries. Answers such as 4.91 are excluded. Mean **4.8928%** is a distribution statistic, not a valid entry. Mode/median 4.9; conditional 5th–95 thpercentile 4.6–5.1. Reported quantiles are under this law, not calibrated coverage.

### Alternative laws and stress tests

Six complete PMFs are retained: central conditional tree; stabilization majority 65/20/15; weakening majority 20/65/15; widerrisk 35/30/35 withq = 0.80; stronger+.2 weakening 50% branch; participation downside−.1 stablebranch 60%. Alternative weights are model-sensitivity stresses, not mutually exclusive event probabilities added to the central posterior.

For answer 4.9, across these laws:

- Bullseye **53.4–73.4%**.
- Partial-only **14.0–27.1%**.
- Miss **10.0–25.6%**.
- Expected display **1735.2–2079.6 coins**.

These marginal envelopes cannot be combined into a single probability vector: their extrema may come from differentlaws. They are not statistical confidence intervals. 4.9 maximizes central expected display and is also maximin expected display and minimaxregret across the declaredmodels. Strongerupward stress prefers 5.0; participation downside prefers 4.8. Thus answer selection has moderate robustness within this set, while precise probability reliability remains low-to-moderate. Theworstcase 4.9 regret is 171.7 referencecoins; report it as conditional model comparison, not realizedloss.

### What was actually run and limitations

The source calculation produced the saved numerical output. Checks passed: finite, nonnegative probabilities, all PMFs sum to one, all score categories partition one, valid answer precision. Six laws×1,001 answer grid comparisons are actual calculations. No calibrated rolling-origin performance or independent backtest is claimed. The first-headline archive is only 8 records/7 overlapping transitions, currently retrieved dated HTML rather than contemporaneous snapshots, and lacks reconstructed latest prior-period vintages. Exact poll history remains incomplete.

All assumptions are ours under the newly authorized research scope; no clarifying question is required to proceed. Improving exactsurvey/vintagehistory would replace this fallback law, not magically validate it. Material new current median, correction or actual lock information would trigger research revision before submission. No automatic monitoring iscreated.

### Outcome and allocation review: 21 October 2026

Observed stake: 2500 coins. Site status: partial_only; actual: 4.7; net gain: 1875. Reviewed answer: 4.9 (CURRENT_ERROR_PLUS_ACTUAL_RECONSTRUCTION_MATCHES_PRIOR_RECORD). Frozen-law bullseye probability at that answer: 68.51%; lowest saved/recovered stress: 53.39%. These are uncalibrated pre-lock model estimates; this is an outcome observation, not a revised forecast.

## Saved model results

| Saved version | Proposed answer | Bullseye | Partial only | Miss | Status |
|---|---:|---:|---:|---:|---|
| oct14_2026_v1 | 4.9 | 68.5% | 17.8% | 13.7% | saved proposal |

These are estimates for the saved model proposals. They were not recalculated at my final entry; displayed percentages may not sum to 100% after rounding.

Recorded information cutoffs: oct14_2026_v1: `2026-10-14T18:24:39.928389+00:00`.

## Final entry and outcome

| Forecast | Actual | Confidence / 100 | Stake | Net coins | Outcome |
|---:|---:|---:|---:|---:|---|
| 4.9 | 4.7 | 69 | 2,500 | +1,875 | partial only |

## Files

- [Model inputs](model_inputs.json)
- [Saved model outputs](model_output.json)
- [Model code](model.py)

[Round overview](../../summary.md)

### Source calculations

The source recipe and input files for each version are listed in [model_inputs.json](model_inputs.json). Use the [source runner](../../../../scripts/run_source_model.py) to copy them to a fresh output directory and run the calculation. `model.py` reconstructs and scores the saved law.
