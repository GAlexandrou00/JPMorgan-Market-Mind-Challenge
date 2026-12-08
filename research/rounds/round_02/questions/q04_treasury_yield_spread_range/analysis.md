# Q04: Treasury 2s10s weekly spread range

## Question and resolution

The gap between 10-year and 2-year US Treasury yields, known as the "2s10s" spread, is the market's most watched measure of the shape of the yield curve. What will be the difference between the widest and narrowest daily 2s10s spread over the five sessions from Monday, October 19 to Friday, October 23, in basis points?

Resolves on the US Treasury's daily par yield curve rates for October 19 to 23. For each day the spread is the 10-year rate minus the 2-year rate, in basis points; the result is the highest daily spread minus the lowest, to one decimal place.

Answer in basis points, as a whole number. Bullseye tolerance: ±1.6; partial tolerance: ±5, in the same units. The partial band includes bullseyes; “partial only” excludes them.

At the displayed 1,000-coin reference stake: 3,000 coins for a bullseye, 2,000 for a partial payout and 0 for a miss. The [saved definition](../../questions.json) records the full wording and accounting qualifications.

## Research and model

I used complete weekly Treasury spread paths, conditioning on volatility known at each origin. Empirical range distributions were smoothed and combined with a shock tail. The small sample did not demonstrate strong separation between volatility regimes.

### Information set and limitations

Confidence, bonuses, payout scaling and gross/profit remain unconfirmed mechanics; arbitrary-stake planning is conditional. Partial-only excludes bullseye. All probabilities are model estimates; source reproducibility does not establish predictive calibration. Monitoring is not scheduled, and missing checks remain explicit gaps.

### Q04 statistical model update: 14 October 2026
Cutoff 18:22:30 UTC/19:22:30BST. Research proposal, not official forecast/approval.

**Research recommendation: 6 bps.** This maximizes the reference displayed-payout objective under the full main integer PMF. It replaces the 10 week discussion anchor around 7–9 because a broader 30 eligible-week sample centres lower. Mean 7.67 bps, median 6, central 80%2–14 bps; central 90%1–18 bps. Outcome variance 54.67bps².

At 6: **bullseye 25.62%, partial-only 55.36%, miss 19.03%**. Expected displayed amount at 1000 stake 1875.60 coins; payout variance 1,001,785.36coins². These are model-conditional estimates, NOT empirically calibrated probabilities and NOT expected profit. Payout accounting and scaling were not established.

### Evidence

[BLS release 14 October 08:30ET](https://www.bls.gov/news.release/archives/cpi_10142026.htm): September headline 0.6% MoM/3.7% YoY; core 0.3% MoM/2.6% YoY. [Schwab 14 October 09:11ET](https://www.schwab.com/learn/story/stock-market-update-open) reports core above 0.2% consensus, 2 Yyield 4.89%, 10Y5.30%, and a sharp rise in meeting-hike pricing. Dealer quotes are intraday and are not synchronized official Treasury par observations. The broad implication is renewed policy uncertainty, not mechanically a larger next-week range.

[Official Treasury table](https://home.treasury.gov/resource-center/data-chart-center/interest-rates/TextView?type=daily_treasury_yield_curve&field_tdr_date_value=2026) now adds 13 October: 2Y4.79%, 10Y5.21%, spread 42 bps. October 14 official par close is not yet published at cutoff. Today's CPI repricing therefore enters **regime judgment**, not an invented official daily bar. The arithmetic spread from quoted 4.89/5.30 is 41 bps, but differing quote times make it unsuitable to insert into exact-history training.

Only 13–14 October news was refreshed. Historical yield data were acquired for modeling, not old-news re-search. The previous exact-target calendar findings remain: target 19–23 October excludes CPI14 October, FOMC27–28 October, GDP/PCE29 October; housing 20 October is inside. This supports an **ordinary scheduled-release week with elevated inherited rate uncertainty**, rather than a major CPI/FOMC event week.

### Data and research model

Saved 196 Treasury paired 2Y/10Y daily observations 2 January–13 October 2026. Date coverage checked for large gaps. Complete Monday–Friday targets only. Require 21 preceding observations at the previous Tuesday origin to calculate 20 spread-change sd. This yields 30 weekly origin/target records February–October; current-calendar holidays and warmup exclusions are not imputed.

Current 20-session spread-change sd 3.72 bps versus the median historical origin threshold 2.88 bps (exact in JSON), showing an elevated antecedent regime. Low volatility branch 14 weeks; higher-volatility branch 16 weeks. Both branch medians 5.5 bps: **antecedent volatility has not demonstrated strong separation**. Splitting does not prove conditioning improves forecasts.

Each conditional empirical integer PMF is smoothed with an explicit triangular±2 bps kernel, weights 1, 2, 3, 2, 1 divided by 9. This is a judgmental sparse-sample regularizer, not data-estimated uncertainty or Gaussian output. Preserve zero outcomes despite input minimum 1.

I chose **45% ordinary/lower-volatility branch, 50% elevated antecedent regime, 5% unexpected shock**. These are judgment weights grounded in ordinary target calendar, current elevated spread volatility and hot core CPI; they are not an estimated historical probability of scheduled events or fabricated Bayesian posterior. Higher antecedent volatility need not produce a higher central range, as actual conditional samples demonstrate. Average all branches rather than forcing a single scenario.

Shock conditional PMF: integer 21+ with geometric decay exp(−1/12) per bp. This broad tail is explicitly judgmental, not fitted from 30 weeks. Serialize 21–1000 bps with negligible omitted geometric mass about 3e−36, renormalized; 1000 is a computational approximation, not a physical cap. Include outcomes above 100 though admissible answers stop 100. Main P(Y>100)=0.00636%.

The source calculation produces full PMFs, every 1–100 candidate's exclusive bands/displayed EV/payout variance, outcome quantiles, conditional branches and seven stress variants. No random seed/Monte Carlo error or independent increment assumption is involved. It reuses actual weekly whole path ranges.

### Stress results at the recommended 6 bps

| Variant | Bullseye | Partial-only | Miss | Displayed EV coins |
|---|---:|---:|---:|---:|
|Main 45/50/5|25.62%|55.36%|19.03%|1875.60|
|Ordinary dominant 80/18/2|22.89%|62.97%|14.14%|1946.15|
|Elevated dominant 35/55/10|25.07%|51.11%|23.82%|1774.31|
|Ranges×1.25|21.44%|52.43%|26.13%|1691.77|
|Ranges×0.8|26.38%|60.93%|12.69%|2010.02|
|Shocktail 15%|21.37%|52.10%|26.53%|1683.13|
|Unsmooth empirical|25.18%|57.23%|17.59%|1900.00|
|Recent 10 only+5% tail|24.28%|43.28%|32.44%|1593.89|

Across variants, best answer 5–7 bps. At fixed 6 bullseye 21.4–26.4%, partial 43.3–63.0%, miss 12.7–32.4%. Different objectives matter: 6 maximizes displayed-payout expectation; it need not maximize bullseye alone. Recent 10 sample gives best 7 and shows the widest miss risk among listed variants; therefore history-window choice is material. Main EV differences between nearby 5/6/7 are small versus judgment/model uncertainty. Do not present 6 as precisely known.

### Limitations and concrete refresh

One-year, current-vintage data, 30 eligible weeks, no original historical receipt/correction archive. No predictive backtest or demonstrated calibration; weights, kernel and tail remain judgmental. No current joint options spread volatility signal acquired. Integer outcomes assume Treasury's published 1 bp precision; resolver extra-decimal boundary policy unknown. Full 1–100 answer grid is analytical, not allocation optimizer.

If eligible before lock, acquire today's Treasury official 2Y/10Y after normal 18:00ET publication, replacing intraday context with an exact bar, and recompute current volatility. At cutoff it was only 14:22ET, so claiming today's close would leak future information. Confirm lock before later updates. Winning-payout semantics were not established.

### Outcome and allocation review: 21 October 2026

At the reviewed model answer 6, the bullseye estimate was 25.62%; the lowest retained stress estimate was 21.37%. These are uncalibrated model estimates. My final entry and outcome are listed below.

## Saved model results

| Saved version | Proposed answer | Bullseye | Partial only | Miss |
|---|---:|---:|---:|---:|
| oct14_2026_v1 | 6 | 25.6% | 55.4% | 19.0% |

These estimates describe the saved model proposals, not calibrated success rates. Percentages are rounded for display; exact scores remain in [model_output.json](model_output.json).

## Final entry and outcome

| Forecast | Actual | Confidence / 100 | Stake | Net coins | Outcome |
|---:|---:|---:|---:|---:|---|
| 6 | 7 | 26 | 1,750 | +3,500 | bullseye |

## Files

- [Model inputs](model_inputs.json)
- [Saved model outputs](model_output.json)
- [Model code](model.py)

[Round overview](../../summary.md)

### Source calculations

The source recipe and input files for each version are listed in [model_inputs.json](model_inputs.json). Use the [source runner](../../../../scripts/run_source_model.py) to copy them to a fresh output directory and run the calculation. `model.py` reconstructs and scores the saved law.
