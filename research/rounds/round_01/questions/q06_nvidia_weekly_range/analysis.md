# Q06: Nvidia weekly price range

## Question and resolution

Nvidia (NVDA) heads into the week ahead of a heavy semiconductor earnings calendar. What will be the difference between Nvidia's highest and lowest traded prices during regular Nasdaq sessions from Monday, October 12 2026 to Friday, October 16 2026?

October 12–16 highest regular-session traded price minus lowest; exclude pre-market and after-hours.

Answer in US dollars, to 2 decimal places. Bullseye tolerance: ±2; partial tolerance: ±3.50, in the same units. The partial band includes bullseyes; “partial only” excludes them.

At the displayed 1,000-coin reference stake: 2,500 coins for a bullseye, 1,750 for a partial payout and 0 for a miss. The [saved definition](../../questions.json) records the full wording and accounting qualifications.

## Research and model

I used a distribution of weekly price ranges to assess NVIDIA, retaining the sensitivity to volatility. A range is different from a terminal price return; the saved scenarios and source recipe preserve that distinction.

### Model proposal

**ANALYTICAL PROPOSAL: $15.82.** This maximizes the verified reference-display objective over the inspected cent grid under the stated physical mixture. Bullseye 31.36%, partial-only 18.81%, miss 49.82%. The physical distribution median is$18.12, mean$20.96, central 80% interval$12.71–$32.20. A separate bullseye objective chooses$16.38, with 34.62% bullseye, 11.30% partial-only, 54.08% miss. This distinction is material: the payout objective rewards both winning bands, while the bullseye objective rewards only the inner band.

Cent precision satisfies the interface; it does not imply the forecast is known to a cent. Reliability is moderate for the broad range distribution and lower for the exact optimum. No stake or confidence-slider value is proposed.

### Exact target and mechanics

OFFICIAL FACT from Q06 YAML: maximum NVDA regular Nasdaq session traded high minus minimum regular-session traded low across Monday October 12 through Friday October 16, 2026, five sessions, USD, answer two decimals. Exclude pre-market and after-hours. October 9 close is not an eligible extremum; a weekend gap sets Monday's opening level but is not itself added as an eligible range segment. Overnight gaps within the target week affect the following regular-session level, which the actual OHLC aggregation naturally includes.

Bullseye error≤$2.00; partial-only$2.00<error≤$3.50; miss above$3.50. Reference 1,000-coin displayed amounts 2500/1750/0. Confidence scoring, bonus conditions, payout gross/profit meaning and other-stake scaling were not established. The saved definition does not specify first-publication versus corrected official high/low; historical extraction is current-history, not an archive of original disseminated extrema.

### Acquired evidence and resolving-source match

The browser-facing [Nasdaq history page](https://www.nasdaq.com/market-activity/stocks/nvda/historical) still reports unavailable tables. However, its [public historical API](https://api.nasdaq.com/api/quote/NVDA/historical?assetclass=stocks&fromdate=2021-10-07&todate=2026-10-06&limit=1500) returned **1,254 completed daily OHLC records**, October 7, 2021 through October 6, 2026. Retrieved 17–18 minutes after 18:00 UTC; raw response preserved as [nasdaq-history.json](source_models/desktop_20261007_v1/nasdaq-history.json) with SHA256`05a5b6ce1c8d2140d97132335146e6d64fe0c17472dbce46cf06d792c00e1a11`. The endpoint labels symbol NVDA and headers Date/Close/Last/Open/High/Low/Volume, with `asOf:null`. Source match is much stronger than a vendor-only fallback, but nullas Of and missing correction history prohibit claiming original-release historical vintages.

A separate [Yahoo chart response](https://query2.finance.yahoo.com/v8/finance/chart/NVDA?range=5y&interval=1d&events=splits&includePrePost=false), downloaded around 18:12 UTC, supplies 1,255 bars, including today's incomplete session. All 1,254 completed records cross-match Nasdaq: maximum absolute difference in high/low/close is about$0.00501, consistent with field precision and minor processing. Twelve detailed samples include June 7/10, 2024 split boundary. Yahoo is corroboration, not an independent statistical signal or the main source.

OBSERVED EVIDENCE: Nasdaq October 6 close$239.24, high$243.37, low$238.93. The current Yahoo quote was$237.01 at 2026-10-07T18:11:55Z; its October 7 dailybar is incomplete. The model uses **October 6 completed close and completed-bar volatility**, not a fabricated October 7 close. Using today's known quote solely as a dollar-scale sensitivity changes scale by−0.93%; this is small compared with volatility-model differences. No after-hours or today's incomplete extrema enter training.

### Split and session contract

[NVIDIA's issuer announcement](https://investor.nvidia.com/news/press-release-details/2024/NVIDIA-Announces-Financial-Results-for-First-Quarter-Fiscal-2025/) confirms ten-for-one split and split-adjusted trading June 10, 2024. Both Nasdaq and Yahoo histories already express June 7OHLC around$120 and June 10 around$121; e.g.Nasdaq June 7 close 120.888, June 10 close 121.79. Thus the pre-split history is already multiplicatively adjusted; **do not divide byten again**. Model sample starts after July 2021 four-for-one split. The same price units occur across OHLC, and percent range/log returns are invariant to a consistent multiplicative adjustment. Historical adjusted close is not used; dividends are not reinvested into the traded-price target.

Using later-known uniform split factors does not numerically leak into dimensionless percentages, but source corrections still can. No raw pre-adjustment archive or correction version is claimed. The source is Nasdaq's daily historical product; separate trade-level eligibility validation is unperformed. Current four-session official sample agrees with vendor regular-hours request within half-cent; all-record comparison provides broader numerical corroboration without asserting every historical trade was independently checked.

### Exact historical origin design

I deliberately anchor at **Tuesday completed close**, matching the latest complete bar available now. For each Tuesday origin, target the following calendar Monday–Friday: three intervening complete sessions Wednesday/Thursday/Friday. Require all five designated target dates; exclude holiday-shortened or missing weeks. Historical target is `max(highs)-min(lows)`, divided by origin close. Origin close never supplies an eligible extremum. Last 20 log close-to-close returns, all ending at origin, determine daily realized volatility.

There are 198 eligible historical origin/target pairs; 50 Tuesday candidates are excluded for incomplete target weeks after the 60-bar warmup, including the unfinished future target. Evaluation begins after 52 already-resolved target weeks, leaving 146 identical folds, April 4, 2023–September 22, 2026. At every fold, training target Friday must precede origin Tuesday. Targets are non-overlapping calendar weeks; regime persistence and shared training history still cause dependence. Every-fourth-origin sensitivity 37 folds further reduces temporal dependence.

ASSUMPTION: completed history was available after each close and before the later Tuesday cutoff. Actual archived receipt times are unavailable. This is a disciplined retrospective evaluation with fitted inputs restricted by observation dates, **not fully availability/vintage-safe**. Expected actual lock is Wednesday evening, so this current Tuesday-origin forecast uses a one-session-older information set and slightly longer lead than the expected submission. That is explicitly retained instead of using future Wednesday close. A pre-lock refresh would require a Wednesday-origin version, new source timestamp and renewed review for material changes; actual lock remains unconfirmed.

### Models and evaluation

All distributions predict fractional five-session range and convert using the current$239.24 price. Current 20-session daily volatility 1.5314%, approximately 24.31% annualized using√252. Annualization is descriptive, not a diffusion-range forecast.

1. **Unconditional baseline:** expanding empirical distribution of previously resolved weekly fractional ranges.
2. **Matched empirical:** nearest 40 training origins by absolute log ratio of 20-dayvolatility; fixed neighbor count, no tuning on evaluation scores. Empirical fractional ranges remain unchanged.
3. **Normalized empirical:** historical fractional range divided by its cutoff 20-dayvolatility, rescaled by current volatility. No fitted regression or assumed Normal law.

The model definitions and 40 neighbors were specified as this isolated experiment before running it; they were not selected by a hyperparameter search. Historical labels cannot be in training before their target Friday. Metrics use percentage points of price-normalized range, making heterogeneous historical price levels comparable. Bias is prediction minus actual; point predictor is empirical median. CRPS is a proper empirical distribution score.

| Model | Folds | MAE(pp) | RMSE(pp) | Bias(pp) | CRPS(pp) | Central 80% coverage |
|---|---:|---:|---:|---:|---:|---:|
|Unconditional|146|3.40|4.32|+0.98|2.38|73.3%|
|Matched 40|146|3.07|4.10|+0.28|2.16|75.3%|
|Normalized|146|3.18|4.58|−0.09|2.30|74.7%|

Matched improves all-sample MAE/CRPS modestly versus unconditional; the improvement is not a calibrated guarantee. Last 52 folds MAE 2.79/2.27/2.36 and CRPS 1.97/1.58/1.62, with coverage 73.1/82.7/78.8%. Every-fourth-fold MAE3.36/2.85/2.56, so normalized wins that subset. This disagreement cautions against choosing the best retrospective score as a certain winner. All raw folds, training counts, targets and predictions are real calculations in the source recipe’s `calculation-results.json` output. No Brownian model is needed because empirical OHLC targets already preserve the session extrema and gaps.

### Physical ensemble and uncertainty

ANALYTICAL JUDGMENT: equal 50% unconditional/50% matched mixture. Unconditional retains broad regime/event tails; matched responds to the current relatively low 20-dayvolatility. Weights are explicit robustness judgment, not fitted to 146 foldscores or claimed independently validated. Both components use the same underlying prices and are dependent evidence. A mixture does not multiply their likelihoods. Normalized is sensitivity rather than a main component because its currentmedian$12.11 is much lower and all-fold RMSEis worse, despite good recent results.

Current component medians: unconditional$22.15, matched$16.57, normalized$12.11. This dispersion is genuine model risk. Main distribution has 238 atoms: 198 unconditional with conditional uniform weights and 40 matched with conditional uniform weights; repeated historical observations are retained with their mixture weights. It is finite, physical, empirical and non-Gaussian. Mean$20.96; median$18.12; q05/q95$11.72/$36.67; q10/q90$12.71/$32.20. Historical tail extrapolation beyond observed atoms is not identified; extreme geopolitical/company surprises could lie outside support.

No explicit event premium is added to the main distribution: CPI and TSMC earnings could increase target-week range, but no independently tested event premium exists. Whole-distribution 1.1×/1.2×stress shows the effect transparently. Event-conditioning on realized historical surprises would introduce leakage; only known schedules could be used in a future experiment.

### Contest candidates and sensitivity

Exact Decimal inclusive bands, after simulated dollar ranges rounded tocent. At$15.82 bullseye$13.82–$17.82; partial-or-better$12.32–$19.32. Expected displayed reference amount 1113.32 coins. Unknown payout semantics mean this is not EV net profit. Cent-grid inspected$0.00–$100.00; no outcome outside grid is discarded from probabilities. Grid bounds cover all supported meaningful candidate band placements; no portfolio optimizer exists.

|Candidate|Bullseye|Partial-only|Miss|Reference display|
|---|---:|---:|---:|---:|
|$15.50|29.36%|20.32%|50.33%|1089.43|
|$15.82 payout objective|31.36%|18.81%|49.82%|1113.32|
|$16.00|31.62%|16.81%|51.58%|1084.50|
|$16.38 bullseye objective|34.62%|11.30%|54.08%|1063.29|
|$18.12 distribution median|26.35%|11.81%|61.84%|865.37|

At proposed$15.82, unconditional-only 22.73/12.63/64.65%; matched-only 40/25/35%; normalized-only 21.72/18.18/60.10%. Scale 0.9×31.87/12.06/56.07%; 1.1×23.33/16.81/59.86%; 1.2×21.82/7.03/71.15%. These scenarios demonstrate a materially uncertain contest position even when the centralregion is sensible. Legacy 30.75/20.25/49 probabilities remain retired; numerical resemblance is not evidence they were validated.

### Arguments, markets and catalysts

Higher range: CPI on October 14 and TSMC earnings on October 15 can create semiconductor repricing; the high current share price converts modest percentage ranges into many dollars; unconditional historical tails remain wide. Lower range: completed 20-day realized volatility is near the low end of the five-year origin population; matched and normalized models predict narrower ranges. Terminal option moves cannot justify inflating the path range automatically.

Options remain excluded. Saved sources had incompatible IV/expected moves, stale last trades and unverified timestamps. No synchronized bid/ask chain snapshot was acquired. Options reflect risk-neutral terminal variance, which would require market risk-premium and session-aware path assumptions before informing physical high-minus-low probability. Their absence does not block empirical range research.

[TSMC financial calendar](https://investor.tsmc.com/english/financial-calendar), inspected 18:12–18:14 UTC, lists September monthly sales on October 8 at 13:30 Taipei (05:30 UTC) and Q3 earnings on October 15 at 14:00 Taipei (06:00 UTC). Monthly sales are future information now and would be post-lock under the expected 23:00 UTC October 7 lock; actual eligibility must be checked. Earnings are a target-week catalyst, not an observed result. CPI on October 14 is likewise future. No future outcomes or October 7 closing prices entered this run.

### Monitoring and revisions

Saved Q06 work had no executed bulk-OHLC backtest and withdrew its legacy histogram. This completion changes the evidence: lawful public Nasdaq and Yahoo downloads now permit real aggregation and a146-fold comparison. Retired claims stay retired; these new experiments are not retroactively attributed to the earlier unavailable-data work.

Before lock, refresh eligible completed bars and inspect material volatility or price changes using actual discovery time. Map origins to the latest completed weekday and actual lead; do not silently append Wednesday's partial bar. Confirm the interface deadline and correction vintage. After lock, preserve official daily highs/lows for October 12–16 and any corrections separately. Calibration must compare actual submitted candidate probabilities with the outcome, not treat this unapproved proposal as a submission. Score the distribution separately and identify regime misses.

### Answer comparison and retained stresses

At my reviewed answer, the saved bullseye estimate was 31.36%; the lowest retained stress estimate was 21. These estimates were not calibrated frequencies.

## Saved model results

| Saved version | Proposed answer | Bullseye | Partial only | Miss |
|---|---:|---:|---:|---:|
| desktop_20261007_v1 | 15.82 | 31.4% | 18.8% | 49.8% |

These estimates describe the saved model proposals, not calibrated success rates. Percentages are rounded for display; exact scores remain in [model_output.json](model_output.json).

## Final entry and outcome

| Forecast | Actual | Confidence / 100 | Stake | Net coins | Outcome |
|---:|---:|---:|---:|---:|---|
| 15.82 | 16.01 | 40 | 250 | +375 | bullseye |

## Files

- [Model inputs](model_inputs.json)
- [Saved model outputs](model_output.json)
- [Model code](model.py)

[Round overview](../../summary.md)

### Source calculations

The source recipe and input files for each version are listed in [model_inputs.json](model_inputs.json). Use the [source runner](../../../../scripts/run_source_model.py) to copy them to a fresh output directory and run the calculation. `model.py` reconstructs and scores the saved law.
