# Q07: US October headline CPI month-on-month, first publication

## Question and resolution

On Tuesday, November 10, the US Bureau of Labor Statistics will publish the Consumer Price Index for October. What will be the official seasonally adjusted month-on-month percentage change in headline US CPI reported for October?

Resolves on the seasonally adjusted one-month percentage change in the all-items CPI-U for October 2026, as stated in the summary and Table A of the BLS CPI news release published on November 10. First publication counts; later revisions do not change the result.

Answer in percentage points, to 1 decimal place. Bullseye tolerance: ±0.05; partial tolerance: ±0.15, in the same units. The partial band includes bullseyes; “partial only” excludes them.

At the displayed 1,000-coin reference stake: 3,000 coins for a bullseye, 2,000 for a partial payout and 0 for a miss. The [saved definition](../../questions.json) records the full wording and accounting qualifications.

## Research and model

I replaced the earlier monthly-CPI mixture with a law based on matched late-month nowcast errors. Overlapping five- and ten-year windows reweight one source; they do not create independent evidence. A Student-t branch and alternative windows retain tail and regime uncertainty.

Latest research proposal after deeper review: **0.3 percentage_points**, model `oct28_2026_v2`, proposed coins **1334**, partial-band confidence **61%**. See the detailed review below. The source inputs and allocation were prepared before lock on 28 October; delivery validation completed after lock on 29 October. These are preserved proposals, not official decisions or entries. Earlier research is preserved below.

Official definition corrected 2026-10-28T16:46:45.131881+00:00. This is an intake update, not completed research or a numeric proposal.

### Current official target

Enter your prediction to one decimal place; the figure may be negative, e.g., 0.3% or -0.1%

Bullseye within ±0.05 percentage points; partial within ±0.15. Displayed payouts at reference stake 1,000: bullseye 3,000, partial 2,000, miss 0/stake lost. Badge “Earn up to 2x” is not an additional multiplier to apply to those numeric payouts. Stake 250–2,500. Question-specific bonus UNKNOWN.

**Confidence prompt:** How confident are you that your forecast lands within ±0.15%? Required 0–100, initially unset. Under a proposed probability interpretation this is P(bullseye)+P(partial-only); official confidence scoring effect was not established.

**Publication:** November 10, 2026 at 08:30 ET (EST, 13:30 UTC), first publication. The precise target is seasonally adjusted all-items CPI-U October versus September, not core CPI, annual inflation or a forecast-consensus snapshot. Negative answers are permitted; answer and publication precision are one decimal place.

**Round lock:** October 28, 2026 at 23:59 GMT, confirmed by organizer emails dated October 22 and 28. No lock.json/submission snapshot was created.

### Official background, verbatim

- The Consumer Price Index (CPI-U) measures the average change in prices paid by US households for a fixed basket of goods and services.
- The month-on-month change compares October’s index with September’s, seasonally adjusted, and is published to one decimal place.
- This is the headline (all-items) figure, not “core” CPI, which excludes food and energy, and not the year-on-year rate.
- The October report is due from the Bureau of Labor Statistics at 08:30 ET on Tuesday, November 10; no consensus forecast is expected to be published for it.

### Definition change and prior research

The organizer's October 27 email explicitly replaced the previous Q7 concerning Investing.com's November 9 noon forecast-consensus snapshot for annual October CPI. It attributes the replacement to unavailable year-on-year data following the October 2025 shutdown. That explanation is preserved as an organizer statement, not independently verified BLS research in this intake-only task.

The old consensus-snapshot model concept, annual-rate anchors and snapshot-source requirements are superseded for this question. Do not convert/relabel an old annual-rate or consensus PMF into the monthly-release law. The previous substantive note is preserved in history; the previous official definition is in the historical intake.

### Research/model work still required

- Obtain exact first-release monthly all-items CPI-U histories and availability; identify gaps/revisions around the shutdown.
- Build a physical predictive law on reported monthly tenths using supported component nowcasts, seasonal treatment and energy/shelter/other contributions; compare a simple matched-horizon error/change baseline.
- The UI states that no consensus is expected. Verify availability during research; do not invent a survey median. Preserve source/time/definition differences for any external nowcast.
- Integrate parameter/regime/measurement uncertainty once, retain negative/tail outcomes and evaluate stress laws.
- With result and answer both on tenths, ±0.05 gives exact-tenth bullseye; ±0.15 includes the adjacent tenths under the existing inclusive Decimal convention. Do not infer an answer from the UI example 0.3.
- Score legal answers with existing deterministic tools and reproduce any model before allocation. No forecast, PMF, confidence or stake has been created by this update.

### Evidence

- Current structured intake
- Updated Q7 PNG and full rendered text
- Organizer email evidence
- All-question comparison

### Update history

- 2026-10-23T15:50:15.630464+00:00: Initial read-only intake and first analysis of the old question; preserved in linked history.
- 2026-10-28T16:46:45.131881+00:00: All 10 live pages rechecked; Q7 target/bands/input/resolution/background/confidence wording replaced as officially shown. Exact round deadline confirmed from two organizer emails. Numerical ledgers and website entries unchanged.

### Q07 corrected monthly headline CPI research

Target is the first-published October 2026 seasonally adjusted monthly all-items CPI-U percentage change in the BLS summary/Table A on 10 November 08:30 EST(13:30 UTC). Answer one decimal; bullseye 0.05 pp, partial 0.15 pp, numeric 3000/2000/0 at 1000. Both BLS calendar and current official intake match. Annual inflation and the superseded Investing.com consensus distribution were not reused.

Facts: Cleveland Fed October 28 nowcast is headline 0.24% m/m and core 0.21%; BLS September first print 0.6%, core 0.3%, gasoline 9.1%, shelter 0.4%. Original 2026 first-print monthly headline values Jan-Sep are 0.2, 0.3, 0.9, 0.6, 0.5,-0.4, 0.1, 0.4, 0.6. These describe an unusually volatile energy regime; they are not forecast errors. EIA October 12/19/26 regular gasoline 4.331/4.284/4.269 dollars/gallon supports some recent easing, not a full seasonal CPI forecast. The Cleveland model already incorporates gasoline/oil, so these are corroboration rather than independent weighted signals. The BLS archive explicitly confirms no October 2025 release; no year-on-year identity is used here.

Judgments: 75% normal component centered 0.24 with SD0.14; 20% upside component centered 0.40 with SD0.20; 5% downside centered 0.00 with SD0.25. Forward mean 0.26. Conditional scales and weights are researcher assumptions reflecting late-month information but omitted core/energy seasonal risks, not estimated matched-vintage errors. Normal components represent conditional errors, with mixture regimes generating a full law; no contest-band fitting. Round to reported tenths using half-tenth cell boundaries; full far tails folded outside the searched scoring domain. All support weights and recipe are frozen. Upward center, downward center, 50% wider dispersion and an unconditional nine-month empirical-kernel baseline are saved as complete alternatives.

For: current exact-target nowcast and easing gasoline favor 0.2/0.3. Against: core/shelter persistence, residual month collection/seasonal factors and energy supply disruptions can push 0.4 orhigher; downside reversals remain possible.0.3 maximizes expected numeric payout among-3..3 on 0.1 grid, but 0.2 is near-tied and preferred answer changes under plausible stresses. Partial coverage is about 62%, while exact-tenth bullseye is only 23%. No exact-target professional survey or liquid market probability was verified. The 2023 Cleveland performance study's annual-inflation RMSE is not substituted for monthly nowcast uncertainty.

Publication is normally scheduled; exceptional cancellation/delay is not assigned a fabricated probability and no official void condition is specified. Later revisions excluded. Catalysts include component pricing/remaining collection and the 10 November release; the October 28 Fed hold 3.75-4% withtwohawkish dissents supplies macro context but does not mechanically alter October collected prices or override the direct nowcast. Final daily nowcast check remains 0.24. Direct BLS downloads were 403; primary BLS web extraction succeeded and is preserved. No eligible rolling first-vintage forecast-error panel was acquired, so probabilities remain uncalibrated.

Sources: https://www.bls.gov/news.release/cpi.nr0.htm ; https://www.bls.gov/schedule/news_release/cpi.htm ; https://www.bls.gov/bls/news-release/cpi.htm ; https://www.clevelandfed.org/indicators-and-data/inflation-nowcasting ; https://www.eia.gov/petroleum/gasdiesel/ ; https://www.federalreserve.gov/newsevents/pressreleases/monetary20261028a.htm . Publication/access metadata are preserved in raw archives and web extracts.

### Current calculations and reproduction

The model files retain the central and sensitivity laws, assumptions and candidate scores. Scoring uses inclusive Decimal boundaries and exclusive bullseye, partial-only and miss categories. The proposed confidence is partial-or-better probability rounded half-up to a whole percentage point.

The saved numerical scores are in [model_output.json](model_output.json). These checks establish repeatability, not calibration. Tail bucket representative values are not treated as identified moments. Earlier versions remain available for comparison; the version-specific changes are described in this question’s research.

### Q07 deeper review: 28 October 2026

Retain **0.3% month-on-month**. Replace the earlier judgmental monthly-CPI mixture with a law based on matched late-month nowcast errors. The annual-consensus question remains superseded and is not used in either law.

The target is the first published, seasonally adjusted all-items CPI-U October monthly change, in the BLS 10 November 08:30 ET release, reported to one decimal. Inclusive bullseye ±0.05 percentage points therefore means the exact reported tenth; partial ±0.15 includes its two adjacent tenths. Numeric tier payouts are 3,000 / 2,000 / 0 at 1,000 coins. Later revisions are excluded.

The official Cleveland Fed page exposes a monthly historical chart feed. Its latest October 28 headline nowcast is 0.242106165709167% m/m, with core 0.211437433436468%. The chart contains 156 usable month pairs from August 2013 through September 2026: the final nowcast on or before day 28 in each target month and the chart's first-release actual. October and November 2025 are excluded because of the shutdown and imputation. The website explicitly describes its actual dots as first available releases. Nine rounded 2026 dots match separately retrieved BLS original releases. This is not an independent audit of every historical vintage or the original publication of every archived nowcast.

Unrounded error standard deviation is 0.1513 pp across 156 months, 0.1943 since 2020, 0.1604 since 2022, and 0.1119 since 2024. The nine 2026 errors have SD 0.1710, including a -0.4008 pp June surprise. The short calm window is insufficient reason to narrow the law.

The new central predictive law uses 70% of the latest 60 available monthly errors, 20% of the latest 120, and a 10% Student-t(4) error branch with scale 0.25 pp. The overlapping windows reweight one source rather than create independent evidence. Each empirical branch uses normal smoothing with bandwidth max(0.05 pp, 1.06 × sample SD × n^-0.2). The 5/10-year windows, weights and tail allowance are judgmental robustness choices, fixed before candidate scoring. Add this error law to the exact current nowcast, then integrate reported-tenth cells. Six complete alternatives retain shorter windows, 50% greater dispersion, ±0.10 pp bias, full history and the previous monthly-CPI law.

Exact existing-tool scoring favors 0.3 over 0.2: gross expected returns 1,453.1658 versus 1,423.2352 per 1,000, conditional on the documented payout audit. At 0.3, bullseye is 24.2563%, partial-only 36.2739%, miss 39.4698%; proposed partial-band confidence rounds half-up to 61%. This is a better-supported error model, not proof of improved predictive skill. Its expected payout is slightly lower than the previous law's 1,461.068 through the same scoring rule.

The fixed recipe was also assessed at 120 chronological origins after at least 36 prior errors, enforcing that each training actual's publication date preceded the origin's forecast date. Mean predicted bullseye/hit were 29.59%/69.56%, versus observed 32.50%/75.83%. Average realized numeric gross return was 1.8417 per coin versus 1.7917 for rounding the raw nowcast. The nine 2026 origins are especially small and favorable. These exploratory retrospective comparisons use the retrieved source archive, lack an untouched model-selection holdout and do not establish calibration. No fitted success-rate multiplier, weight adjustment or probability tightening follows from them.

Remaining risks include component shocks outside the nowcast model, historical-source revisions, different error regimes and unverified future publication disruption. A zero explicit void probability is a planning assumption, not proof of impossibility. Tail buckets retain all probability and exact candidate classifications within the declared -3.0 to 3.0 answer domain; their representative labels do not identify moments. All seven complete laws are frozen and externally reproduced before delivery.

Primary source: https://www.clevelandfed.org/indicators-and-data/inflation-nowcasting . Acquisition URL, timestamp and hash are in acquisition.json; raw chart, matched pairs, source recipe and all chronological diagnostics are retained alongside this note.

Latest complete laws and scoring: model package. Independent source reruns and table reconciliation: review verification. Q05 law is conditional on vote publication; final table separates the 0.5% void branch. Confidence is the unconditional partial-band probability rounded half-up to whole percent; official scoring effect and exact UI increments were not established.

## Saved model results

| Saved version | Proposed answer | Bullseye | Partial only | Miss | Status |
|---|---:|---:|---:|---:|---|
| oct28_2026_v1 | 0.3 | 23.0% | 38.5% | 38.5% | saved proposal |
| oct28_2026_v2 | 0.3 | 24.3% | 36.3% | 39.5% | saved proposal |

These are estimates for the saved model proposals. They were not recalculated at my final entry; displayed percentages may not sum to 100% after rounding.

Recorded information cutoffs: oct28_2026_v1: `2026-10-28T20:50:36.699586+00:00`; oct28_2026_v2: `2026-10-28T21:28:36.922310+00:00`.

## Final entry and outcome

| Forecast | Actual | Confidence / 100 | Stake | Net coins | Outcome |
|---:|---:|---:|---:|---:|---|
| 0.3 | .4 | 61 | 1,330 | +1,330 | partial only |

## Files

- [Model inputs](model_inputs.json)
- [Saved model outputs](model_output.json)
- [Model code](model.py)

[Round overview](../../summary.md)

### Source calculations

The source recipe and input files for each version are listed in [model_inputs.json](model_inputs.json). Use the [source runner](../../../../scripts/run_source_model.py) to copy them to a fresh output directory and run the calculation. `model.py` reconstructs and scores the saved law.
