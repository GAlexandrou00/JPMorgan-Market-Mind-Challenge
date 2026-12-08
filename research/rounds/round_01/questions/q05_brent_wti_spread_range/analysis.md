# Q05: Brent–WTI spread range

## Question and resolution

What will be the difference between the widest and narrowest daily settlement spread between front-month ICE Brent and front-month NYMEX WTI over the five sessions from Monday, October 12 2026 to Friday, October 16 2026?

For October 12–16 sessions: max(Brent settlement - WTI settlement) minus min(Brent settlement - WTI settlement).

Answer in US dollars per barrel, to 2 decimal places. Bullseye tolerance: ±0.20; partial tolerance: ±0.35, in the same units. The partial band includes bullseyes; “partial only” excludes them.

At the displayed 1,000-coin reference stake: 2,500 coins for a bullseye, 1,750 for a partial payout and 0 for a miss. The [saved definition](../../questions.json) records the full wording and accounting qualifications.

## Research and model

I scored a distribution of Brent–WTI spreads using the frozen price inputs. Exact settlement-target matching was incomplete, and the narrow payout bands made this one of the weakest numerical opportunities.

### Exact target and resolution

The official Round 1 YAML defines the range of five daily settlement spreads, Brent minus WTI, on October 12, 13, 14, 15 and 16. Y = maximum(spreads) − minimum(spreads), in USD/bbl to two decimals. A reconstruction has five levels and four within-week increments. Do not include October 9 or a Friday-to-Monday increment. ICE/CME official settlements take precedence over vendor last trades, intraday highs and cash assessments.

Nearest-unexpired front month is an explicit working assumption: ICE December 2026 and NYMEX November 2026 throughout this week. ICE lists December last trading October 30; the CME WTI termination rule implies November expiry October 20. Dated October 1 ICIS reporting identifies those months. Neither rolls during the target week under this convention. CME's October 12 notice says normal settlement times; a specific ICE October 12 notice was not obtained. Resolver lock time, correction precedence and front-month convention are not fully specified. Preserve corrections and consult the resolver if it states a different convention; do not infer previous-session carryforward for a missing settlement.

### Facts available before the horizon

The October 7 EIA report is now verified and preserved: commercial crude fell 3.186m barrels to 424.134m, while Cushing rose 0.444m to 24.745m; gasoline rose 0.382m and distillate fell 0.042m. Refinery utilization was 92.7%. National draw and Cushing build give offsetting relative-price signals. No verified consensus surprise was acquired, so no numerical surprise adjustment is imposed. These are weekending October 2 facts published before the forecast horizon, not target-session observations. Sources: [EIA table 4](https://ir.eia.gov/wpsr/table4.csv), [summary](https://ir.eia.gov/wpsr/summary.txt). Both successfully downloaded at 18:06:39 UTC; scheduled release and actual first availability must not be conflated. The dated archive URL was rejected as evidence because it showed stale September 30 release text.

[EIA October STEO](https://www.eia.gov/outlooks/steo/archives/oct26.pdf), released October 6 and finalized October 1, reports September Brent average 114 versus August 91, and expects 4.5m b/d shut-in production in Q4 with Brent averaging 105. Its information cutoff precedes the October 2 emergency-stock announcement. This supports a substantial disruption tail; it does not imply a weekly spread range or a precise futures-volatility estimate.

A dated [Reuters report](https://www.marketscreener.com/news/oil-prices-slip-as-traders-weigh-strong-mideast-exports-against-gulf-tensions-ce785dd8dd80f424) quotes October 6 0003 GMT Brent 100.28 and WTI89.33: intraday spread 10.95, not settlement. EIA cash prices October 6 are 125.44 and 96.24: spot spread 29.20. Different timestamps and price concepts prohibit claiming an exact basis measurement. The discrepancy decisively rules out treating cash and front-month futures as interchangeable. No matched official futures-history validation was achieved.

### Historical base rate and actual calculation

Primary EIA cash-price tables were lawfully downloaded, preserved and hashed. I paired 3647 same-date prices from 2012 through October 6, 2026. Restricting to complete nonoverlapping Monday–Friday weeks produces 588 five-observation ranges; 182 incomplete weeks are excluded, with no filling. All-history median 1.555 and mean 1.997; 559 pre 2026 weeks median 1.50. Most recent 26 complete weeks median 3.83, 90th percentile 12.90. Latest complete week September 28–October 2 range 22.57. These are CASH spread ranges, not exchange settlement ranges; extreme current location/maturity basis makes naive scale conversion indefensible.

A genuine retrospective comparison uses 482 identical folds, at least 104 training weeks, Thursday-before-horizon cutoffs and an assumed eight-calendar-day publication buffer. Expanding median MAE 1.158/RMSE 3.047; recent 26 median 1.052/3.035; recent 52 median 1.121/3.092; recent 104 median 1.111/3.090. Recent 52 whole-four-increment block enumeration gives exactly the same ranges and metrics as recent 52 empirical sampling. It adds no independent predictive information. Full paths preserve increment dependence; four independent increment draws were not substituted. Enumerating complete blocks is the exact bootstrap predictive law, so no arbitrary Monte Carlo seed/noise is needed.

This is a current-vintage retrospective proxy study: publication revisions and each historical availability time are not audited. Holiday exclusions differ from exchange calendars, and cash data cannot validate futures roll/correction dates. These metrics support a weak base rate only; they do not establish exact-target skill or confidence calibration.

### Predictive distribution and proposal judgment

The machine-readable distribution combines 20% uniform empirical pre 2026 weekly spot ranges, 5% empirical recent 26 ranges, 65% cent-grid triangular judgment with endpoints 0.50/6.00 and mode 2.00, and 10% uniform cent-grid 6.00–12.00 tail reserve. Retain empirical extremes without rescaling. Weights and triangular parameters are openly judgmental, not fitted or backtested. Historical cash data receive only 25% because of current mismatch; substantial remaining uncertainty is retained in tails. There is no independently acquired option-implied spread-range distribution, and outright Brent/WTI forecasts do not identify it.

Physical quantiles: 5%=0.81, 10%=1.11, 50%=2.63, 90%=6.75, 95%=9.62. Support extends to 54.46 through empirical observations; the range cannot be negative. Dominant judgment body reflects a moderate futures relative-price week; renewed Gulf disruption, storm outages, transport bottlenecks or Cushing changes support larger ranges. A quiet week, correlated outright moves and temporary de-escalation support a smaller range. A high spread level alone does not imply a high range.

Scoring uses exact Decimal errors: bullseye<=0.20, partial-only>0.20 and<=0.35, otherwise miss. The 0.00–20.00 cent answer grid maximizes the displayed reference amount 2500*PB+1750*PP: 2.04, amount 473.615 at the 1000 reference stake. That amount is not a net-profit claim or actual stake decision. Pure maximum bullseye gives 1.90, 13.37% B and 7.55% partial-only. No allocation optimizer was run.

Sensitivity exposes the proposal's precision limits: triangular mode 1.50 changes the amount-maximizing answer to 1.72; mode 3.00 changes it to 2.78. Widening upper endpoint to 8 keeps best answer 2.04 but reduces its bullseye to 10.79% and displayed amount 384.80. At answer 2.04, mode 3 gives 9.90% B and 6.29% partial. Thus narrow tolerances make a low hit rate credible, and the selected cent is a computation under assumptions, not strong evidence of precise market knowledge.

### Catalysts, acceptance and supersession

Monitor eligible settlement pairs through the lock, EIA inventory report next week (holiday timing must be verified from the release calendar), Gulf export/tanker/restoration news, storm-related US outages, Cushing inventories, Brent/WTI curve changes and any official settlement correction. Before the target week, update information and the distribution; during the target week only include already-known target levels if the rules permit a later lock. Do not mix realized target values with pre-horizon probabilities.

Practical acceptance: acknowledge nearest-unexpired mapping, the absence of exact settlement history/target calibration, the declared judgment weights/body/tail, and unspecified correction and lock rules. These are research review choices, not missing credentials or an automatic need for indefinite experiments. Exact historical ICE/CME pairs would improve the model but are not represented as acquired. No fabricated settlement, poll, future observation, backtest or approval is included. I rejected the earlier 2.80 proposal and its unsupported 10/7/83 probability split.

### Answer comparison and retained stresses

At my reviewed answer, the saved bullseye estimate was 13.23%; the lowest retained stress estimate was 9. These estimates were not calibrated frequencies.

## Saved model results

| Saved version | Proposed answer | Bullseye | Partial only | Miss |
|---|---:|---:|---:|---:|
| desktop_20261007_v1 | 2.04 | 13.2% | 8.2% | 78.6% |

These estimates describe the saved model proposals, not calibrated success rates. Percentages are rounded for display; exact scores remain in [model_output.json](model_output.json).

## Final entry and outcome

| Forecast | Actual | Confidence / 100 | Stake | Net coins | Outcome |
|---:|---:|---:|---:|---:|---|
| 2.04 | 4.96 | 25 | 250 | -250 | miss |

## Files

- [Model inputs](model_inputs.json)
- [Saved model outputs](model_output.json)
- [Model code](model.py)

[Round overview](../../summary.md)

### Source calculations

The source recipe and input files for each version are listed in [model_inputs.json](model_inputs.json). Use the [source runner](../../../../scripts/run_source_model.py) to copy them to a fresh output directory and run the calculation. `model.py` reconstructs and scores the saved law.
