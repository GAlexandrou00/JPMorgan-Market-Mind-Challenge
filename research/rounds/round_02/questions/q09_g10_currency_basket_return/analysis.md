# Q09: Equal-weight G10 currency basket return

## Question and resolution

The US dollar's strength is usually summarised by an index dominated by the euro. A broader view takes all nine other G10 currencies equally. Between 5 pm New York on Friday, October 16 and 5 pm New York on Friday, October 23, by what percentage will an equal-weighted basket of the euro, yen, pound, Swiss franc, Canadian dollar, Australian dollar, New Zealand dollar, Swedish krona and Norwegian krone move against the US dollar? A positive number means the dollar weakened.

Resolves on WM/Refinitiv 5 pm New York closing spot rates on October 16 and October 23. For each currency, the percentage change in its value against the dollar is calculated; the result is the simple average of the nine, to two decimal places, positive when the dollar weakens.

Answer in percentage points, to 2 decimal places. Bullseye tolerance: ±.26; partial tolerance: ±.45, in the same units. The partial band includes bullseyes; “partial only” excludes them.

At the displayed 1,000-coin reference stake: 2,500 coins for a bullseye, 1,750 for a partial payout and 0 for a miss. The [saved definition](../../questions.json) records the full wording and accounting qualifications.

## Research and model

I reconstructed all nine currency returns from a common EUR base to preserve their shared dollar dependence. Recent and longer historical windows were combined with continuation and rebound scenarios. ECB reference rates are a proxy for the specified New York fixing; chronological comparisons did not establish a meaningful advantage over a zero-return baseline.

### Information set and limitations

Confidence, bonuses, payout scaling and gross/profit remain unconfirmed mechanics; arbitrary-stake planning is conditional. Partial-only excludes bullseye. All probabilities are model estimates; source reproducibility does not establish predictive calibration. Monitoring is not scheduled, and missing checks remain explicit gaps.

### Q09 updated model: 14 October 2026

**Analytical proposal: −0.25%.** Positive means USD weakness; this proposal means mild USD strength. Model PMF averages ordinary, broader-history, USD-continuation and rebound branches; it does not select a most-likely path.

Public ECB history is now genuinely acquired: **7,114 common daily rows, 1,323 complete Friday-to-Friday weeks**, 1999-01-15 to 2026-10-09; 84 candidate Fridays excluded because required dates were missing. Each target has its preceding Friday plus all five following weekdays. All nine contemporaneous USD values derive from a common EUR base; the simple average of component returns preserves common USD dependence. Only completed pre-target weeks train the model. ECB timing differs from WMR17NY; exact fixing was not acquired and participant terminal-access option is excluded.

New primary BLS evidence: September CPI **0.6% monthly/3.7% annual**, core **0.3%/2.6%**, released Oct 14 12:30 UTC. MUFG Oct 14 pre-release research reported core consensus 0.2%, supporting a modest stronger USD scenario. MUFG also doubts sustained inflation and all further priced hikes; Oct 13 research highlights yen intervention/normalization support and AUD relative-rate support. These are counterweights to treating the basket as DXY. CPI occurs before Oct 16 start; today’s observed dollar movement is not counted in the target. No post CPI marketcurve/option quote is claimed.

Model method: 60% empirical recent 156 weeks; 25% recent 520; 10% recent 156 scaled 1.6 shifted−0.55 pp (USD continuation); 5% same widened sample shifted+0.55 pp (reversal). These weights/shifts/scales are explicitly analyst judgment, not empirical probabilities. Half of this mixture is unchanged; half has a uniform±0.15 pp fixing/sampling kernel, a conservative unmeasured uncertainty allowance. No independent currency draws, arbitrary Gaussian sigma or calibration claim.

Main mean **−0.039%**, median **−0.04%**, SD **1.092 pp**, central 80% **−1.35 to+1.23%**, central 90% **−1.57 to+1.73%**. PMF 948 atoms, support−5.40 to+7.18%; finite support does not exhaust unseen-event risk. Explicit 5% tailreserve variant tests±2–5% reserve, not a claim that tails stop at 5%.

At−0.25%, **bullseye 19.53%, partial-only 15.29%, miss 65.18%**. Expected displayed payout at 1000 reference **755.82 coins**; payout variance **1,117,669.25 coins²**, SD1057.20. This is expected displayed return, not verified net profit. All answer-grid scoring uses integer cents and inclusive±0.26/±0.45 bands.

The unsmoothed empirical/scenario PMF selects **+0.36%**; fixing kernel variants favor−0.25%. The raw difference between−0.25 and+0.36 is only 3.3 displayedcoins; this exposes sample/grid instability rather than directional insight. In final smoothed main, +0.25 is 743.25 coins vs 755.82 at−0.25, also a small difference. Proposal should be treated as fragile. Center±0.20, volatility 0.75/1.35, neutral, recent 156, long 520, centeredzero, fixing±0.10/±0.25, larger geopolitical weight and unseen-tailreserve PMFs are saved in full.

### Genuine historical checks

300 identical Wednesday-origin folds. Every target starts two days after origin and ends the following Friday; training labels must end before origin. Complete futurestart weeks are held out. Currentvintage proxy data, not archived first availability vintages. Weekly targets do not overlap, but rolling histories/regimes remain dependent. No elaborate directional model outperformed zero meaningfully:

| Model | MAE pp | RMSE pp | CRPS pp | 80% coverage |
|---|---:|---:|---:|---:|
|expanding|0.810|1.035|0.575|81.0%|
|recent 52|0.826|1.053|0.586|77.3%|
|recent 156|0.810|1.036|0.579|77.7%|
|recent 520|0.809|1.035|0.575|77.7%|
|zero_centered 156|0.808|1.033|0.577|78.0%|
|zero_point|0.809|1.034|nan|nan%|

Window/center differences are tiny; zero-point MAE 0.809 versus recent 1560.810. Empirical distribution coverage 77–81% gives a useful proxy diagnostic, not validation of the new judgment mixture or officialfixing. Full folds and joint weekly vectors are saved, not merely reported. No production model claim.

Code parses the saved XML, filters observations after Oct 14, rebuilds historical weekly vectors, runs all 300 folds, builds rounded PMFs, searches the complete support-derived candidate grid, calculates displayed EV/variance, and checks normalized nonnegative PMFs plus three-band probability sums. No probability clipping or tail dropping occurs in candidate scoring. No dependencies beyond Python stdlib.

### Remaining limitations

- ECB reference clock not WMR17 New York; mismatch unmeasured
- Current-vintage retrospective data, historical availability unarchived
- Scenario scales/shifts/weights judgment, not backtested or calibrated
- No verified public WMR fixing history, no terminal access used
- Today CPI repricing occurs before future start; no mechanical inclusion of today return
- Historical holiday exclusions bias comparator; missingdays not filled
- Finite empirical tails: unseen-tail reserve sensitivity explicit
- Partial/bullseye inclusive rules assume existing local convention; actual boundary settlement unverified
- Gross vs profit payout unknown
- No true post-CPI option/rates snapshot acquired
- Historical 300 fold diagnostics do not validate new scenario model

No more data access questions are required to make this analytical proposal concrete. Organizer fixing correction/midfield and exact deadline remain unresolved factual assumptions. All Documents repositories, application state and competition state are untouched.

### Outcome and allocation review: 21 October 2026

At the reviewed model answer -0.25, the bullseye estimate was 19.53%; the lowest retained stress estimate was 13.52%. These are uncalibrated model estimates. My final entry and outcome are listed below.

## Saved model results

| Saved version | Proposed answer | Bullseye | Partial only | Miss |
|---|---:|---:|---:|---:|
| oct14_2026_v1 | -0.25 | 19.5% | 15.3% | 65.2% |

These estimates describe the saved model proposals, not calibrated success rates. Percentages are rounded for display; exact scores remain in [model_output.json](model_output.json).

## Final entry and outcome

| Forecast | Actual | Confidence / 100 | Stake | Net coins | Outcome |
|---:|---:|---:|---:|---:|---|
| -0.25 | .72 | 20 | 250 | -250 | miss |

## Files

- [Model inputs](model_inputs.json)
- [Saved model outputs](model_output.json)
- [Model code](model.py)

[Round overview](../../summary.md)

### Source calculations

The source recipe and input files for each version are listed in [model_inputs.json](model_inputs.json). Use the [source runner](../../../../scripts/run_source_model.py) to copy them to a fresh output directory and run the calculation. `model.py` reconstructs and scores the saved law.
