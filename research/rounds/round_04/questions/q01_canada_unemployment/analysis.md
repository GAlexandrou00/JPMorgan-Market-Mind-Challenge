# Q01: Canadian October unemployment

## Question and resolution

On Friday, November 6, Statistics Canada will publish its Labour Force Survey for October. What will be the official Canadian unemployment rate reported for October?

Resolves on the headline seasonally adjusted unemployment rate for October 2026 as first published in Statistics Canada’s Labour Force Survey release on November 6. Later revisions do not change the result.

Answer in percentage points, to 1 decimal place. Bullseye tolerance: ±0.11; partial tolerance: ±0.2, in the same units. The partial band includes bullseyes; “partial only” excludes them.

At the displayed 1,000-coin reference stake: 2,500 coins for a bullseye, 1,750 for a partial payout and 0 for a miss. The [saved definition](../../questions.json) records the full wording and accounting qualifications.

## Research and model

I used a reported unemployment mixture with stable, weaker-employment and rebound branches. A later first-print persistence check was a useful comparison, but its small dependent sample did not establish calibration. The near tie between adjacent answers remains visible.

Latest research proposal after deeper review: **6.5 percentage_points**, model `oct28_2026_v1`, proposed coins **2500**, partial-band confidence **79%**. See the detailed review below. The source inputs and allocation were prepared before lock on 28 October; delivery validation completed after lock on 29 October. These are preserved proposals, not official decisions or entries. Earlier research is preserved below.

### Official target

Enter your prediction to one decimal place, e.g., 6.8%

Bullseye within ±0.11%, partial within ±0.2%; displayed returns 2,500/1,750/0 at 1,000 reference coins. Confidence: “How confident are you that your forecast lands within ±0.2%?”

### Verified evidence

Statistics Canada’s September release shows unemployment at 6.5%, up 0.1 percentage point; employment fell 68,000. October’s reference week was October 11–17, and the next release is November 6.

### Initial assessment

The immediate anchor is 6.5%. Weaker hiring argues for a higher rate, but reduced participation can offset job losses, so an automatic upward extrapolation would be weak. I did not verify an October survey median.

### Research and model approach

Build a discrete one-decimal law from changes in employment, population and participation, then blend a matched-vintage survey median when available. Backtest comparable one-month horizons, including zero and 0.1-point changes.

### Definition trap

First-published seasonally adjusted headline rate, not an unadjusted rate or later revision. At a one-decimal answer, ±0.11 percentage point includes the neighbouring reported tenths under inclusive boundaries; two-decimal input is not permitted.

### Catalysts

Updated Canadian hiring/participation evidence and survey forecasts before the lock; the November 6 release is after the answer window.

### Remaining gaps

- October survey median and forecast distribution
- Matched-vintage historical sampling/forecast errors

### Sources

- <https://www150.statcan.gc.ca/n1/daily-quotidien/261009/dq261009a-eng.htm>
- <https://www.statcan.gc.ca/o1/en/plus/9350-weekly-review-october-5-9-2026>

### Update history

- 2026-10-23T15:50:15.630464+00:00: Initial read-only intake and first analysis. No PMF/stress-law or numeric decision created.

### Q01: Canadian October unemployment

Exact target: first-published seasonally adjusted headline Canadian unemployment rate for October 2026, Statistics Canada release 6 November 08:30 EST (13:30 UTC). Rate in percentage points, one-decimal answer/outcome. Inclusive bullseye±0.11 pp therefore includes target tenths immediately adjacent to answer; partial±0.2 pp. Displayed payout 2500/1750/0 at 1000 stake. Later revisions excluded. Normal publication assumed; no explicit delay/void probability is estimated.

Facts: Statistics Canada's9 October September release reports 6.5%, up 0.1 pp, employment-68,000 after August-42,000. Labour force participation fell 0.2 pp to 64.8%, so weak hiring does not map mechanically into higher unemployment. Private employees were little changed; public employment weakness and educational/health-sector sampling contributed. Job-finding 30.6% versus 36.5%2017–19 average supports labour-market slack. October reference week 11–17 October; information on 28 October rate action is after that week.

Fresh 19 October BoC business survey: hiring intentions soft/below historical average and most firms plan unchanged headcounts. Early-quarter sentiment improved, with later tariff developments weakening outlooks; interview vintage largely August 6–September 2 is retained. Fresh 28 October BoC statement raised policy rate 25 bp to 2.5%, said unemployment around 6.5 and some excess supply; growth outlook stronger. This offsets a one-way extrapolation of September job losses but is not direct observation of October unemployment.

Historical base rate: official chart history 2018–September 2026 obtained as a current source vintage.2023–26 monthly changes n44 SD0.15961 pp; 2025–26 n20 SD0.17442 pp.2018–19 n23 SD0.14555 pp. These are revised-history changes, not first-release matched-vintage forecast errors; pandemic 2020–22 excluded from scale fit and replaced with broad-t distribution tails, not claimed irrelevant.

Market cross-check: Public.com prediction contract current capture around 17:03 implies P(rate>6.4)=64%,>6.5=45%,>6.6=27%,>6.7=10%,>6.9=3%; event volume~$9.1k, uneven threshold volume and large spread. Inconsistent zero-volume tails are not normalized into a clean market CDF. Investing's October survey-median row was blank in web retrieval and direct site 403. No verified economist median is asserted.

Predictive judgment: 70% stable/soft-hiring t7(location 6.53, scale 0.145), 20% renewed-weakness/participation-rebound t5(6.70, 0.18), 10% rebound/labour-exit t5(6.35, 0.17), physically truncated 0–100 then rounded to tenths. Locations/weights/df are judgments. Weighted location 6.546 is close to latest 6.5; scale anchors preserved independently of contest bands. Full physical support 0.0–100.0, all 1001 legal candidates examined. Best 6.5%, but 6.6 is near-tied and small center shifts can alter selection. Weak-jobs(+0.15 pp, scalesx 1.3), participation-decline(-0.15, scalesx 1.2), and wider-scalesx 1.6 stress laws retained. No claim of calibration.

Provisional central: Pbull 0.570012, Ppartial-only 0.219226, Pmiss 0.210762; partial-or-better 0.789238 -> proposed 79% integer confidence (half-up), without an established separate scoring effect. Conditional gross/proportional profit+808.68/1000. Stress profit at 6.5 remains+240 to+537/1000; stress optima 6.4–6.7. This supports high allocation relative to Q02–03, subject to portfolio downside/dependence analysis.

Sources: [Statistics Canada release](https://www150.statcan.gc.ca/n1/daily-quotidien/261009/dq261009a-eng.htm), [official rate history](https://www150.statcan.gc.ca/n1/daily-quotidien/261009/cg-a002-eng.htm), [BoC28 October](https://www.bankofcanada.ca/2026/10/fad-press-release-2026-10-28/), [BoC business survey](https://www.bankofcanada.ca/2026/10/business-outlook-survey-third-quarter-of-2026/), [Public market](https://public.com/prediction-markets/canada-unemployment-rate-in-october-30lqzsq?sourceScreen=prediction_markets_event_page). Sources overlap with same underlying official release; do not count as independent observations.

### Current calculations and reproduction

The model files retain the central and sensitivity laws, assumptions and candidate scores. Scoring uses inclusive Decimal boundaries and exclusive bullseye, partial-only and miss categories. The proposed confidence is partial-or-better probability rounded half-up to a whole percentage point.

The saved numerical scores are in [model_output.json](model_output.json). These checks establish repeatability, not calibration. Tail bucket representative values are not treated as identified moments. Earlier versions remain available for comparison; the version-specific changes are described in this question’s research.

### Q01 funded-forecast challenge —28 October 2026

**Recommendation: retain 6.5% and the existing full central law.** New first-publication evidence supports its broad event probabilities; it does not warrant narrowing, adding precision or claiming calibration. Preserve current package `oct28_2026_v1`; this review supplies evidence and alternative laws without changing any numerical decision or competition state.

### What changed in the evidence

A deeper scrape obtained 24 archived primary Statistics Canada LFS releases, covering reference months October 2024–September 2026, and extracted the national headline rate from each dated release. All 24 downloads succeeded; exact URLs, timestamps, raw bodies and checksums are under `evidence/`. These are currently retrieved archived headline pages, not snapshots actually captured at the original release times. No contemporaneous full-vintage database is claimed.

Five archived first-published headlines differ from the revised series used as an initial scale anchor: October 2024 first 6.5/current 6.6, November 2024 6.8/7.0, January 2025 6.6/6.7, March 2025 6.7/6.8, November 2025 6.5/6.6. That validates the need to separate first-publication and revised histories; merely repeating revised monthly changes would miss meaningful boundary effects.

Using the preceding release's first headline as a simple one-month persistence forecast gives 23 successive errors:

| Sample | N | Monthly-error SD | Bullseye frequency | Partial-only frequency | Miss frequency |
|---|---:|---:|---:|---:|---:|
| November 2024–September 2026 |23|0.19069 pp|13/23=56.52%|5/23=21.74%|5/23=21.74%|
| February 2025–September 2026 |20|0.19050 pp|55.00%|25.00%|20.00%|
| January–September 2026 |9|0.18708 pp|55.56%|22.22%|22.22%|
| Existing current forecast at 6.5 |model|0.21210 pp underlying mixture|57.00%|21.92%|21.08%|

The current predictive mixture is already wider than the newly recovered first-print persistence-error scale. Its partial-or-better 78.92% compares with 18/23=78.26% for the crude persistence baseline. This is a useful contradiction check, not an out-of-sample skill or calibration claim. The model was frozen before this archived first-print sample was acquired, but revised vintages at intervening origins, exchangeability and parameter estimation remain unresolved. Even an illustrative iid binomial 95% interval around 18/23 spans 56.3–92.5%; serial dependence/regime shifts weaken that interpretation further. Do not retune the model to force agreement with 23 events.

### Current professional views challenge an upward extrapolation

Primary RBC9 October commentary expects unemployment to broadly edge lower through year-end, citing still-positive job-posting demand and the youth/public-sector concentration of September weakness. Primary TD9 October expects unemployment to tread water over coming months. Indeed's own 9 October analysis says modest job-posting growth suggests relatively flat hiring; September 30 postings were roughly 2% above a year earlier, far from an unambiguous accelerating labour-demand signal. These are overlapping interpretations of the same release plus limited independent job-posting information. Neither bank gives a newly verified exact October point forecast here. Their 9 October policy views preceded the subsequent inflation release and 28 October BoC hike; retain the dates rather than treating them as refreshed policy calls.

The September data were already correct: 6.5% unemployment, participation 64.8%(-0.2 pp), employment-68,000, public employees-70,000, self-employed-23,000 and private employees little changed statistically (TD notes a positive~24k point change). Arithmetic employment and participation movements offset, so extrapolating-68k directly into October unemployment would be invalid. Aging/retirement and immigration changes matter for participation; a repeat-0.2 pp participation fall is not mechanically assumed. The forecast is of the reported survey outcome, whose sampling noise is already included in historical first-print errors; adding a separate generic sampling-error layer would double count some uncertainty.

An exact October calendar row is now verified at [for-ex.news](https://for-ex.news/en/calendar/event/ca-unemployment-rate/): 6 November 13:30 UTC, October forecast 6.5%, prior 6.5%. This improves the direction/definition cross-check but is **a secondary calendar estimate with unverified aggregation and vintage**. Its history also contains a duplicate/misdated December row with no actual; it receives no central-model weight. It does not establish a Reuters/Bloomberg professional-survey median or forecast-error distribution. Another calendar still gives the wrong 13 November date; primary Statistics Canada 6 November date controls.

A fresh Public prediction-market scrape still indicates P(rate>6.4)=64%,>6.5=45%,>6.6=27%,>6.7=10%,>6.9=3%. Thin/uneven liquidity, spreads and zero-volume inconsistent tails remain; no clean market CDF was fitted. No material new market contradiction was found.

### Scenario-weight challenge and alternative laws

The existing model is 70% stable(t7, location 6.53, scale 0.145), 20% weakness/participation rebound(t5, 6.70, 0.18), 10% rebound/labour exits(t5, 6.35, 0.17), truncated physically 0–100 and rounded to reported tenths. The weighted center 6.546 and underlying SD0.21210 are judgments informed by source evidence; no measured forecast-skill weights exist.

Fifteen alternative weight combinations keep weakness 10–40%, rebound 5–30%, stable 40–85% while preserving component centers/scales and full tails. At 6.5, conditional profit ranges 610.27–907.88 coins per 1000; preferred answer is 6.5 or 6.6. Maximum regret for retaining 6.5 is 84.24/1000, under much heavier weakness 40%/rebound 5%. The central model itself favors 6.5 over 6.6 by 24.38/1000. RBC's lower-rate direction and TD's stable-rate view offer no evidence to double the weakness weight; a forced answer shift would overinterpret weak weights and tiny score differences.

Two complete sparse empirical alternative laws transfer first-print persistence errors to latest 6.5; their results are reported here. The 23-origin law yields 56.52/21.74/21.74 at 6.5 and profit 793.48/1000; the 20-origin law yields 55/25/20 and 812.50/1000. Both prefer 6.6 by 37.50–43.48/1000. These are sensitivity laws only: finite samples omit unobserved shocks and their discrete peaks are unstable. They do not replace the broader-tailed central mixture. Existing center-shift and 1.6 xscale stresses remain more consequential for downside than these empirical alternatives.

The review thus strengthens the case for retaining the answer while preserving uncertainty about its precise 57% bullseye and 79% partial-band probabilities. A one-month miss remains roughly one-in-five under both current law and this simple first-print anchor. Maximum allocation must still be assessed jointly against other funded questions' return and downside/dependence stresses; reproduction and a favorable baseline comparison do not turn this into a sure hit.

### Relevant past-round lessons

- Round 2 UK-unemployment forecast 4.9 resolved 4.7, partial despite 68.51% modeled bullseye. That single miss was compatible with 31.49% outside-bullseye probability; it does not justify arbitrarily shrinking this question's57% or choosing 6.6 solely to avoid repeating a past outcome.
- Only 11 resolved questions across earlier rounds supported roughly 4.18 expected versus 4 observed bullseyes. The sample is too small and release-selected to calibrate this Canadian forecast. Raw percentage-point errors from UK rolling-quarter unemployment are also a different target/horizon.
- Earlier review criticized partial-heavy concentration under the old bullseye objective. Current policy is expected profit first; a profitable partial outcome is not itself a sizing failure. Stress fragility and exposure still matter.
- The most concrete applied lesson is source matching: preserve first-release target versus revised histories, separate headline hiring from unemployment/participation, freeze the inputs and do not retroactively rewrite information sets. The missing pre-lock CPI in Round 3's BoE package is a process warning; this review actually acquired the relevant Canadian source set rather than claiming successful coverage from an empty check.

### Files, checks and limits

I compared 24 archived first-release observations, 23 one-step errors, revision differences, 15 weight stresses and two empirical sensitivity laws. The comparisons used inclusive Decimal bands and left the central answer and distribution unchanged.

Primary current institutional sources: [RBC](https://www.rbc.com/en/economics/canadian-analysis/data-flashes/job-losses-concentrated-among-young-canadians-in-september/), [TD](https://economics.td.com/ca-employment), [Indeed](https://hiringlab.indeed.com/en-ca/2026/10/09/september-2026-labour-force-survey-shadows-lengthen/). Examples of the archived official releases are [November 2025 first publication](https://www150.statcan.gc.ca/n1/daily-quotidien/251205/dq251205a-eng.htm) and [September 2026](https://www150.statcan.gc.ca/n1/daily-quotidien/261009/dq261009a-eng.htm).

Profit remains conditional on gross/proportional numeric payouts; bonuses and unverified confidence effects are excluded. Proposed confidence stays 79% under the partial-band probability interpretation.

Latest complete laws and scoring: model package. Independent source reruns and table reconciliation: review verification. Q05 law is conditional on vote publication; final table separates the 0.5% void branch. Confidence is the unconditional partial-band probability rounded half-up to whole percent; official scoring effect and exact UI increments were not established.

## Saved model results

| Saved version | Proposed answer | Bullseye | Partial only | Miss | Status |
|---|---:|---:|---:|---:|---|
| oct28_2026_v1 | 6.5 | 57.0% | 21.9% | 21.1% | saved proposal |

These are estimates for the saved model proposals. They were not recalculated at my final entry; displayed percentages may not sum to 100% after rounding.

Recorded information cutoffs: oct28_2026_v1: `2026-10-28T17:08:00+00:00`.

## Final entry and outcome

| Forecast | Actual | Confidence / 100 | Stake | Net coins | Outcome |
|---:|---:|---:|---:|---:|---|
| 6.5 | 6.7 | 79 | 2,500 | +1,875 | partial only |

## Files

- [Model inputs](model_inputs.json)
- [Saved model outputs](model_output.json)
- [Model code](model.py)

[Round overview](../../summary.md)

### Source calculations

The source recipe and input files for each version are listed in [model_inputs.json](model_inputs.json). Use the [source runner](../../../../scripts/run_source_model.py) to copy them to a fresh output directory and run the calculation. `model.py` reconstructs and scores the saved law.
