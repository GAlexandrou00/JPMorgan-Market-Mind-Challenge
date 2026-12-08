# Q04: TSMC 3 nm revenue share

## Question and resolution

Taiwan Semiconductor Manufacturing Co. reports third-quarter results on Thursday, October 15 2026, and breaks its wafer revenue down by process node. What percentage of TSMC's Q3 2026 wafer revenue will come from 3-nanometer technology?

3-nanometre percentage of wafer revenue in Q3 2026 results.

Answer in percentage points, as a whole number. Bullseye tolerance: ±0.62; partial tolerance: ±2, in the same units. The partial band includes bullseyes; “partial only” excludes them.

At the displayed 1,000-coin reference stake: 3,000 coins for a bullseye, 2,000 for a partial payout and 0 for a miss. The [saved definition](../../questions.json) records the full wording and accounting qualifications.

## Research and model

I modelled the reported 3 nm revenue share on its integer percentage grid. The retained central and stress distributions expose uncertainty around the technology mix rather than treating the point estimate as certain.

### Model proposal and limitations

**Primary proposal: 31%.** Under the explicitly declared structural scenario mixture, physical mean is 31.07%, median/mode 31%, and proposed contest probabilities are **15.2% bullseye / 51.7% partial-only / 33.1% miss**. Communicate these as approximately **15 / 52 / 33%**: exact decimals reflect mixture arithmetic, not evidentiary precision.

Primary-source facts are strong; exact-share uncertainty is low-confidence judgment. The answer is supported by the declared method and finite structural stress comparisons, rather than by inheriting the prior answer. It is fragile to reasonable method changes: an N3-heavy mixture selects 32%, an N2-heavy mixture selects 30%, and pure historical residual comparators are too sparse and erratic to settle the choice.

The personal deadline is now supplied: **October 7 at 20:12:52 BST / 19:12:52 UTC**. September sales are unambiguously after that deadline; the old requirement to verify the competition's approximate midnight lock no longer blocks this research information set. Report-precedence ambiguity remains a resolution risk, not a reason to leave every analytical choice undecided.

### Target definition

Reported **3 nm percentage of total wafer revenue in TSMC Q3 2026 results**, scheduled October 15. Whole-number forecast input, percentage-point units. Resolution authority: TSMC quarterly results/management report. YAML does not identify same-day document precedence or first-publication-only handling; preserve those unknowns. The financial-calendar conference time is not automatically the exact first-publication time.

Bullseye ±0.62; partial ±2, inclusive, bullseye first. If TSMC continues integer reporting, bullseye is an exact integer match, partial-only means one or two points away. At the observed reference stake 1,000 coins: displayed payouts 3,000 / 2,000 / zero. Scaling and gross/profit meaning remain unconfirmed. Confidence slider and stake are not proposed.

### Refreshed facts and source fitness

[Q2 earnings release](https://investor.tsmc.com/english/encrypt/files/encrypt_file/reports/2026-07/a80d7933be643644081584087731f73b22ea5a2c/2Q26%20EarningsRelease.pdf), dated July 16, confirms **N3 30%, N2 3%, N5 33%, N7 11%** of wafer revenue. It guides Q3 consolidated revenue **US$44.6–45.8 bn**, assumed FX NT$32/USD, and describes a steep N2 ramp. [Management report](https://investor.tsmc.com/english/encrypt/files/encrypt_file/reports/2026-07/6f49632674bd2d0fd48cb65aaf89ec6ab510b559/2Q26%20ManagementReport.pdf) agrees on nodes and gives Q2 consolidated revenue **NT$1,270.38 bn**. This direct issuer evidence establishes the starting point and competing N2 channel; it is not a Q3 N3 point forecast.

[Monthly revenue](https://investor.tsmc.com/english/monthly-revenue/2026) still shows July **NT$467.580 bn**, August **514.806 bn**, September blank. [Financial calendar](https://investor.tsmc.com/english/financial-calendar) schedules September sales **October 8, 13:30 Asia/Taipei / 05:30 UTC / 06:30 BST** and the earnings conference October 15, 14:00 Taipei. September data are excluded, irrespective of any approximate later lock. July and August are consolidated figures and do not reveal the node denominator.

[2025 20-F](https://investor.tsmc.com/sites/ir/sec-filings/2025_20F%20Report.pdf), filed April 16, 2026, reports wafer fabrication approximately **86%** of net revenue. The refreshed detailed annual figures are **NT$3,272,553.5m wafer / NT$3,809,054.3m consolidated**, ratio **85.915%**. These differ from the saved dossier's NT$3.255 trn/3.784 trn claims; those exact old amounts are superseded for calculation. The approximately 86% distinction remains valid. An annual ratio is not Q2/Q3's quarterly ratio; never silently substitute it as known.

[Original Economic Daily reporting](https://udn.com/news/story/7240/9738249), dated September 7 at 02:48 (site-local timezone not explicitly returned), was traced from [Trend Force News](https://www.trendforce.com/news/2026/09/07/news-tsmcs-3nm-reportedly-to-overtake-5nm-as-top-revenue-node-in-2h26-output-value-could-top-nt400b/). It attributes to unnamed institutional analysts Q3 N3 output value above NT$400 bn and contribution above 30%. This is original journalism, still a proxy with unidentified analyst methods and unclear output-value/recognized-revenue correspondence. Trend Force's repetition is not an independent signal or a research-team forecast. It supports an upside scenario but is not promoted to a hard 32% estimate. Saved transcript URLs failed on fresh access; capacity-conversion claims from them remain older/contextual evidence, not a freshly verified numerical constraint.

All accessible pages/documents were retrieved October 7 in this pass before 18:04 UTC. Exact individual access times were not returned by the browser, and individual publication times were not established. No post-cutoff monthly sales or Q3 results were used. No direct exact-target market contract or validated professional distribution was identified. TSMC's share price cannot identify this accounting ratio; market-implied probabilities are unavailable.

### Historical baseline

Preserved and refreshed issuer-reported N3 history: **6, 15, 9, 15, 20, 26, 22, 24, 23, 28, 25, 30%**, Q3 2023 through Q2 2026. Fresh primary management tables verify the earlier quarters through prior-quarter/year comparators; Q3 2025 earnings release verifies 23%. First-release historical status follows saved provenance; current PDF access does not independently establish that every archived version was uncorrected.

[source calculation](source_models/desktop_20261007_v1/calculate.py) genuinely reproduces seven availability-ordered historical origins **Q4 2024–Q2 2026**. No future share enters a prediction. Persistence is previous share; rolling is previous share plus average of the preceding four changes. This is retrospective baseline reconstruction, not an archived contemporary analyst backtest or validated final mixture.

| Baseline | Origins | MAE pp | RMSE pp | Prediction-minus-actual bias | Q3 forecast |
|---|---:|---:|---:|---:|---:|
| Persistence | 7 | 3.714 | 4.071 | −1.429 | 30.0 |
| Four-change rolling | 7 | 3.679 | 4.006 | +0.536 | 31.5 |

The approximately 0.036-point MAE difference is not meaningful evidence of superiority. Errors are large and seven observations include lifecycle/seasonality regimes unlike the sole current N2 transition. The prior all-11 persistence statistic and matched-seven result answer different sample questions; preserve their distinction. A regression or fitted ensemble would overstate what this sample can support. Crude Q3 analogues (+6, +5, −1) have three observations and low relevance now.

### Wafer identity and residual denominator uncertainty

Exact identity: `S3 = 30*(1+g_N3)/(1+g_wafer)`. Also `1+g_wafer = (1+g_consolidated)*(r3/r2)`, where `r` is wafer/consolidated revenue. Guidance corresponds mechanically to **NT$1,427.2–1,465.6 bn consolidated**, about **12.34–15.37%** above Q2 in NT dollars. The forecast FX makes this translation indicative rather than a known realized total. July/August sum 982.386 bn, so guidance implies September 444.814–483.214 bn; this is a guidance residual, **not observed September sales**.

For fixed N3 growth, faster **non-wafer packaging growth reduces wafer/consolidated ratio**, lowering wafer-denominator growth and raising N3 share relative to a naive consolidated-denominator proxy. The old phrase “N2-heavy / packaging-heavy denominator” obscured opposite channels. N2 affects wafer mix; packaging belongs outside wafer revenue. I use “N2/wafer-denominator-heavy” for scenario A.

The saved integer supports were not fully consistent with saved numerator-growth ranges. At denominator growth 11–16%, scenario A's 26–32 support actually requires N3 absolute growth **−3.8% to +23.7%**, not the earlier 4–18%. Scenario B's 28–35 support at 10–15% denominator requires **+2.7% to +34.2%**, not 8–25%. C's 30–37 at 9–14% requires **+9.0% to +40.6%**. D's 24–37 at 5–22% requires **−16.0% to +50.5%**. These corrected tail ranges supersede the contradictory prose; no integer mass is presented as compatible with a narrower hard range.

The artifact explicitly enumerates **each integer outcome × three conditional denominator nodes × two conditional N2 nodes**, weighting denominator low/middle/high **25/50/25%** and the two N2 nodes equally. A uses denominator 11/13.5/16% and N2 share 9/12%; B10/12.5/15% and N2 share 7/10%; C9/11.5/14% and N2 share 5/8%; D5/13/22% and N2 share 3/13%. N2 nodes are assumptions, not company forecasts. The remaining share is `100−N3−N2`; each node derives N3, N2 and remaining-node absolute growth from Q2's30/3/67 starting shares and verifies that absolute wafer revenues sum to the chosen denominator. All 222 joint nodes reconcile. This is a coherent joint **judgment distribution and reverse identity diagnostic**, not independent evidence that those numerator growth probabilities are correct. N2 may grow without N3 shrinking; the denominator identity alone does not identify substitution or customer revenue.

Fixed-numerator stress from a 13% denominator anchor to 10%/16%, with nearest-integer analytical reporting, moves the preferred answer **32%/30%**. Thus consolidated guidance uncertainty and wafer-ratio residual genuinely matter; they are not hidden in a precise center.

### Scenario model

Primary method retains the latest saved broad scenario mixture after correcting its identity interpretation: A N2/wafer-denominator-heavy **25%**, B balanced **40%**, C strong N3/HPC **25%**, D broader error/recognition tails **10%**. These are analytical judgment weights, not historical frequencies or fitted likelihoods. B's largest weight reflects balancing the 30 persistence starting point with rolling 31.5; A/C equal weight expresses unresolved N2-versus-N3 dominance. D preserves material failure scenarios. The weak NT$400 bn report motivates C but does not justify increasing C on its own.

| Reported N3 share | 24 | 25 | 26 | 27 | 28 | 29 | 30 | 31 | 32 | 33 | 34 | 35 | 36 | 37 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Probability % | 1 | 1 | 2 | 4 | 7.7 | 11.2 | 13.2 | 15.2 | 15 | 12.3 | 9 | 4.9 | 2.5 | 1 |

Mean **31.07**, median/mode **31**, SD diagnostic **2.55 pp**. The SD is computed from assumed weights, not an estimated error sigma. Finite tails summarize remote outcomes; values outside support are not physically impossible and may be absorbed into tail mass for contest analysis. Exact integer probability is low. I do **not** claim the narrower mixture SD is calibrated to the roughly four-point baseline RMSE: it reflects subjective conditioning on current guidance and mix, and may be too optimistic.

**Higher-share case:** continuing N3 demand and equipment conversion/expansion, AI/HPC revenue, lower wafer-denominator growth from non-wafer expansion, and the proxy output-value estimate. **Lower-share case:** steep N2 ramp in issuer guidance, N5/other wafer growth, N3 capacity or recognition timing limits, strong wafer denominator, and the persistence baseline. Strong consolidated growth does not by itself pick either sign.

### Exact scoring, sensitivity and alternative objectives

| Answer | Bullseye | Partial-only | Miss | Expected displayed payout at 1,000 |
|---|---:|---:|---:|---:|
| 29 | 11.2% | 42.1% | 46.7% | 1,178 |
| 30 | 13.2% | 49.1% | 37.7% | 1,378 |
| **31** | **15.2%** | **51.7%** | **33.1%** | **1,490** |
| 32 | 15.0% | 49.7% | 35.3% | 1,444 |
| 33 | 12.3% | 44.1% | 43.6% | 1,251 |

Primary 31 leads base expected displayed payout, hit probability, exact-hit probability and absolute-error median. Squared-error answer rounded from mean is also 31. It has only a **46-coin reference-stake displayed-payout advantage** over 32; do not call that distinction high confidence.

Scenario-weight tests retain B=40, D=10 and move probability from A to C. A **3.59375-percentage-point** transfer flips expected-displayed-payout preference to 32. Only **1.25 points** of transfer flips largest bullseye probability. At a 2.5-point transfer, **bullseye objective prefers 32 while displayed-payout objective still prefers 31**. This explicitly shows objective divergence. At A/B/C/D=15/40/35/10, 32 probabilities are **16.4/53.1/30.5%**. At 35/40/15/10, 30 leads display EV. Doubling tail weight gives 31 **13.95/48.10/37.95%**. Full distributions/candidates are machine-readable.

Uncentered residual comparison preserves actual-minus-historical-origin-baseline errors, without recentring: persistence future samples **36, 26, 32, 29, 35, 27, 35**; rolling raw **34, 24.75, 30.25, 28.25, 35.75, 28, 35.75**. Nearest-integer reporting is an analytical convention for the rolling samples. Their step-payoff optima are 34 and 28 respectively—evidence of sparse-sample instability, not reliable recommendations. At 31 they put only **28.6% and 14.3% total-hit probability**. A stress mixture of 75% structural and 25% equal-comparator residual distributions selects 30 over 31 by only ~5.3 displayed coins; at 31 probabilities are approximately **11.4/44.1/44.5%**. The structural forecast is therefore not empirical-error calibrated and wider miss risk is material.

Finite robust comparison across four structural weights, two denominator shifts and the 25%-empirical stress gives **31** under both maximin display payoff and minimax regret (worst expected display ~1,225, maximum regret 112). This helps select 31 as the practical primary answer under the declared structural information set. If each full seven-observation residual distribution is instead treated as equally credible adversarial truth, maximin selects 29 and minimax regret 30. That expanded set is dominated by unstable seven-point spikes; it is disclosed and not adopted. There is no universal robust answer independent of uncertainty-set judgment.

### Monitoring and implementation

Pre-personal-deadline materiality: issuer correction of Q2 mix/guidance, sourced exact Q3 N3 estimate, or identified wafer/consolidated ratio evidence that changes numerator/denominator assumptions. Trigger review if identity implies ≥1 pp center change, or scenario-weight evidence could move A→C by ~4 points. 

After personal submission, September sales (October 8) can be tracked as a post-lock diagnostic; it must not leak into this version. October 15 capture earnings release and management table, URLs, retrieval time and any discrepant values. If reports differ, retain both and flag the competition's precedence uncertainty instead of silently adopting a first-release rule absent from the saved definition.

### Preserved update history

Earlier research proposed 32 with narrower tails; a later matched-seven comparison and broad A/B/C/D mixture returned 31. I checked the revenue identity, denominator and weight sensitivity. This completion retains those prior conclusions visibly, independently reproduces metrics, corrects conflicting growth supports/annual totals, quantifies fragility and declares the selection method. The point remains 31 for the reasons above; new confidence is more qualified, not falsely strengthened by arithmetic.

### Answer comparison and retained stresses

At my reviewed answer, the saved bullseye estimate was 15.20%; the lowest retained stress estimate was 11. These estimates were not calibrated frequencies.

## Saved model results

| Saved version | Proposed answer | Bullseye | Partial only | Miss | Status |
|---|---:|---:|---:|---:|---|
| desktop_20261007_v1 | 31 | 15.2% | 51.7% | 33.1% | saved proposal |

These are estimates for the saved model proposals. They were not recalculated at my final entry; displayed percentages may not sum to 100% after rounding.

Recorded information cutoffs: desktop_20261007_v1: `2026-10-07T18:04:00Z`.

## Final entry and outcome

| Forecast | Actual | Confidence / 100 | Stake | Net coins | Outcome |
|---:|---:|---:|---:|---:|---|
| 31 | 33 | 55 | 1,000 | +1,000 | partial only |

## Files

- [Model inputs](model_inputs.json)
- [Saved model outputs](model_output.json)
- [Model code](model.py)

[Round overview](../../summary.md)

### Source calculations

The source recipe and input files for each version are listed in [model_inputs.json](model_inputs.json). Use the [source runner](../../../../scripts/run_source_model.py) to copy them to a fresh output directory and run the calculation. `model.py` reconstructs and scores the saved law.
