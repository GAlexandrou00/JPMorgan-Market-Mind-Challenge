# Q02: Euro area Q3 real GDP YoY

## Question and resolution

On Friday, October 30, Eurostat will publish its preliminary flash estimate of third-quarter GDP for the euro area. What will be the official year-on-year growth rate reported for Q3 2026?

Resolves on the seasonally adjusted year-on-year GDP growth rate for the euro area as first published in Eurostat’s preliminary flash estimate on October 30. Later revisions do not change the result.

Answer in percentage points, to 1 decimal place. Bullseye tolerance: ±0.11; partial tolerance: ±0.2, in the same units. The partial band includes bullseyes; “partial only” excludes them.

At the displayed 1,000-coin reference stake: 2,500 coins for a bullseye, 1,750 for a partial payout and 0 for a miss. The [saved definition](../../questions.json) records the full wording and accounting qualifications.

## Research and model

I used the rolling annual GDP identity and historical persistence errors, then blended the macro distribution with normalized market-bin quotes. The market weight and within-bin construction are explicit assumptions; overlapping information prevents treating the sources as independent confirmations.

### Exact target and settlement

Input: Enter your prediction to one decimal place, e.g., 1.3% Unit: **percentage_points**. See the [question definitions](../../questions.json).

Bullseye ±0.11; partial ±0.2, inclusive under the working scoring implementation. At 1000 coins: bullseye 2500, partial 1750, miss 0 displayed coins. Scaling/gross-return planning is conditional on earlier observed settlements; Round 3 preview sliders were not changed. I assigned no value to unspecified bonuses. How confident are you that your forecast lands within ±0.2%? I did not model any separate confidence-scoring bonus.

### Facts and current evidence

The current Eurostat Q2 year-on-year level is 1.2%. ECB September projections imply headline Q3 quarter-on-quarter growth 0.3%, whereas the adjusted ex-Ireland number is 0.2%; neither is the contest YoY answer. A directly matched EA21 first-flash GDP prediction market was refreshed at 22:14 UTC on 21 October. Its largest bin is 0.8–1.1%, quoted 0.64, while 1.2–1.5% is 0.2465. These are indicative prices, not measured physical probabilities.

### Model, scenario averaging and base rate

A rolling-annual nonlinear identity combines latest YoY, prior-year Q3 q/q0.3 and the ECB headline anchor. Thirty-six historical persistence errors, excluding 2020–21, supply a proxy dispersion with revision allowance. Version 2 blends 70% of that macro law with 30% normalized market-bin midquotes; within-bin weights follow the macro conditional law. The 30% blend is judgmental, with dependence not estimated. Zero/60% market weights and uniform within-bin shapes are explicit stresses.

The numerical scenarios, outcome masses and assumptions are retained in [model_inputs.json](model_inputs.json) and [model_output.json](model_output.json). All paths are averaged; a most-likely-path selection is not used. Tail handling, support and normalization are preserved in the recipe. Scenario probabilities are not presented as measured chances that the entire model is wrong.

### Proposal and answer comparison

**Answer 1.0; confidence 51/100; proposed coins 250.** Central bullseye 33.37%; partial-only 17.77%; miss 48.86%. Outside bullseye 66.63%. Confidence maps to rounded partial-or-better 51.14%, because that is the displayed event, not proprietary ex-post accuracy.

Best central bullseye answer 1.0; return-focused answer 1.0. Final choice uses a stress-floor tie break only within 0.25 percentage point of the best bullseye candidate. The declared grid is[-2, 4, 0.1] with 61 candidates, fully scored. This is best among evaluated candidates, not a global-domain proof. Candidate scores are retained in the [model outputs](model_output.json). Outcome moments and reference payout variance are retained in analysis; approximate tail bucketing is disclosed.

Across the central and declared stress laws at this answer: bullseye 16.9–40.7%; partial-only 11.0–18.7%; miss 40.6–72.1%. Stress ranges are sensitivity bounds, not confidence intervals. Expected displayed return at 1000 is 1145.24; expected gross-assumption net 145.24. The portfolio comparison is in the [round allocation](../../allocation.json).

### Arguments against, gaps and reliability

The seven raw market prices sum to 1.0035, not exactly 1; normalization is an assumption. Thin individual books, bid/ask spreads and unobserved within-bin probabilities matter. Current revised GDP histories are not frozen first-flash errors. Version 1 answer 1.2% is preserved; version 2 selects 1.0%, not an invented consensus.

Source assessment: PRIMARY Eurostat/ECB; DIRECT exact-contract market but uncalibrated; MEDIUM proxy dispersion; material vintage gap. Observation-dated baseline only; current revised history and transported persistence errors do not establish first-flash forecast skill. Reproduction establishes numerical agreement only, not predictive calibration. 

### Catalysts and substantive update history

Eurostat first preliminary Q3 flash October 30 at 11:00 CET; later revisions excluded. October sentiment surveys and national first GDP releases can change the outlook after lock.

21 October initial packagev 1: complete first research and scenario/candidate review. 21 October 22:14 UTC new exact-contract market snapshot led to version 2 and answer change 1.2→1.0; v1 is preserved and v2 genuinely rerun.

### Sources

- [https://ec.europa.eu/eurostat/web/products-euro-indicators/w/2-07092026-ap](https://ec.europa.eu/eurostat/web/products-euro-indicators/w/2-07092026-ap)
- [https://www.ecb.europa.eu/press/projections/html/ecb.projections202609_ecbstaff~8e340fc69d.ga.html](https://www.ecb.europa.eu/press/projections/html/ecb.projections202609_ecbstaff~8e340fc69d.ga.html)
- [https://polymarket.com/event/eurozone-gdp-growth-in-q3-2026](https://polymarket.com/event/eurozone-gdp-growth-in-q3-2026)
- [https://gamma-api.polymarket.com/events?slug=eurozone-gdp-growth-in-q3-2026](https://gamma-api.polymarket.com/events?slug=eurozone-gdp-growth-in-q3-2026)

The numerical inputs are retained with each model version. Public source URLs may change.

## Saved model results

| Saved version | Proposed answer | Bullseye | Partial only | Miss | Status |
|---|---:|---:|---:|---:|---|
| oct21_2026_v1 | 1.2 | 29.2% | 17.6% | 53.2% | saved proposal |
| oct21_2026_v2 | 1.0 | 33.4% | 17.8% | 48.9% | saved proposal |

These are estimates for the saved model proposals. They were not recalculated at my final entry; displayed percentages may not sum to 100% after rounding.

## Final entry and outcome

| Forecast | Actual | Confidence / 100 | Stake | Net coins | Outcome |
|---:|---:|---:|---:|---:|---|
| 1.0 | 1.3 | 51 | 250 | -250 | miss |

## Files

- [Model inputs](model_inputs.json)
- [Saved model outputs](model_output.json)
- [Model code](model.py)

[Round overview](../../summary.md)

### Source calculations

The source recipe and input files for each version are listed in [model_inputs.json](model_inputs.json). Use the [source runner](../../../../scripts/run_source_model.py) to copy them to a fresh output directory and run the calculation. `model.py` reconstructs and scores the saved law.
