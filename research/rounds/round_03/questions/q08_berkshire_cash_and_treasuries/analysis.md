# Q08: Berkshire cash and Treasury bills all segments

## Question and resolution

Berkshire Hathaway, the conglomerate built by Warren Buffett, holds one of the largest cash reserves of any company in the world and reports it every quarter. What will Berkshire report as its total cash, cash equivalents and US Treasury bills at September 30, 2026, in $ billions, in its third-quarter report expected in the first week of November?

Resolves on the sum of cash and cash equivalents and short-term investments in US Treasury bills across all segments, as shown on the consolidated balance sheet at September 30, 2026 in Berkshire Hathaway’s third-quarter report, when it is published.

Answer in US$ billions, to 1 decimal place. Bullseye tolerance: ±2; partial tolerance: ±15, in the same units. The partial band includes bullseyes; “partial only” excludes them.

At the displayed 1,000-coin reference stake: 3,500 coins for a bullseye, 2,250 for a partial payout and 0 for a miss. The [saved definition](../../questions.json) records the full wording and accounting qualifications.

## Research and model

I used a seeded cash-flow bridge with acquisition spending, operating cash, capital expenditure, buybacks, financing and equity purchases. The ranges and dependence assumptions are judgments; wider accounting and flow scenarios remain in the package.

### Exact target and settlement

Input: Enter your prediction in $ billions to one decimal place, e.g., 352.4 Unit: **usd_billions**. See the [question definitions](../../questions.json).

Bullseye ±2; partial ±15, inclusive under the working scoring implementation. At 1000 coins: bullseye 3500, partial 2250, miss 0 displayed coins. Scaling/gross-return planning is conditional on earlier observed settlements; Round 3 preview sliders were not changed. I assigned no value to unspecified bonuses. How confident are you that your forecast lands within ±15? I did not model any separate confidence-scoring bonus.

### Facts and current evidence

Berkshire’s June 30 consolidated balance sheet supplies all-segment cash 35.096+324.905+5.513=$365.514 bn. Headline insurance-only cash/Treasuries adjusted for unsettled payables is a different number. The$6.8 bn Taylor Morrison acquisition closed in July and belongs in the Q3 cash bridge. A reported July$3.3 bn repurchase is secondary evidence, with a reversal stress.

### Model, scenario averaging and base rate

A seeded 45,000-draw cash bridge starts from 365.514, subtracts the known acquisition, then varies operating cash 8–14, capex 4–7, buybacks 3.3–9, financing−3..2 and net-equity purchases: 25%−5..5, 55%5..20, 20%20..35, all in$bn. These ranges/weights and within-branch independence are judgments, not measured historical cash forecast errors. Full wider-buyback/equity-flow/accounting alternatives are retained.

The numerical scenarios, outcome masses and assumptions are retained in [model_inputs.json](model_inputs.json) and [model_output.json](model_output.json). All paths are averaged; a most-likely-path selection is not used. Tail handling, support and normalization are preserved in the recipe. Scenario probabilities are not presented as measured chances that the entire model is wrong.

### Proposal and answer comparison

**Answer 345.3; confidence 83/100; proposed coins 250.** Central bullseye 14.94%; partial-only 68.21%; miss 16.85%. Outside bullseye 85.06%. Confidence maps to rounded partial-or-better 83.15%, because that is the displayed event, not proprietary ex-post accuracy.

Best central bullseye answer 344.8; return-focused answer 347.0. Final choice uses a stress-floor tie break only within 0.25 percentage point of the best bullseye candidate. The declared grid is[270,410, 0.1] with 1401 candidates, fully scored. This is best among evaluated candidates, not a global-domain proof. Candidate scores are retained in the [model outputs](model_output.json). Outcome moments and reference payout variance are retained in analysis; approximate tail bucketing is disclosed.

Across the central and declared stress laws at this answer: bullseye 7.6–14.9%; partial-only 48.1–68.2%; miss 16.9–43.0%. Stress ranges are sensitivity bounds, not confidence intervals. Expected displayed return at 1000 is 2057.57; expected gross-assumption net 1057.57. The portfolio comparison is in the [round allocation](../../allocation.json).

### Arguments against, gaps and reliability

The±$2 bn bullseye is narrow relative to undisclosed purchases and repurchases; the central 14.9% bullseye contrasts with 83.1% partial-or-better. That is exactly the kind of partial-heavy opportunity that should not receive a large stake under my objective. Quarterly net income is not operating cash flow.

Source assessment: PRIMARY exact baseline/acquisition; SECONDARY July buybacks; LOW calibrated prospective cash-flow range evidence. Judgmental cash-flow scenarios; no calibration or complete current holdings roll-forward. July buyback 3.3 is secondary reporting, explicitly reversed in stress. No stock-market gains treated as cash inflow. Reproduction establishes numerical agreement only, not predictive calibration. 

### Catalysts and substantive update history

Q3 report for September 30, expected October 31 or November 7; exact release date remains unconfirmed. Use the consolidated balance-sheet line sum, not a news headline.

21 October initial packagev 1: complete first research and scenario/candidate review. Final 21 October sweep: no acquired evidence justified a numerical version change; relevant inaccessible or stale sources remain coverage limitations, not a successful all-clear.

### Sources

- [https://www.berkshirehathaway.com/qtrly/2ndqtr26.pdf](https://www.berkshirehathaway.com/qtrly/2ndqtr26.pdf)
- [https://www.sec.gov/Archives/edgar/data/1067983/000119312526341032/brka-20260630.htm](https://www.sec.gov/Archives/edgar/data/1067983/000119312526341032/brka-20260630.htm)
- [https://www.kiplinger.com/investing/stocks/stocks-berkshire-hathaway-bought-sold-q2-2026](https://www.kiplinger.com/investing/stocks/stocks-berkshire-hathaway-bought-sold-q2-2026)

The numerical inputs are retained with each model version. Public source URLs may change.

## Saved model results

| Saved version | Proposed answer | Bullseye | Partial only | Miss | Status |
|---|---:|---:|---:|---:|---|
| oct21_2026_v1 | 345.3 | 14.9% | 68.2% | 16.9% | saved proposal |

These are estimates for the saved model proposals. They were not recalculated at my final entry; displayed percentages may not sum to 100% after rounding.

## Final entry and outcome

| Forecast | Actual | Confidence / 100 | Stake | Net coins | Outcome |
|---:|---:|---:|---:|---:|---|
| 345.3 | 377.4 | 83 | 250 | -250 | miss |

## Files

- [Model inputs](model_inputs.json)
- [Saved model outputs](model_output.json)
- [Model code](model.py)

[Round overview](../../summary.md)

### Source calculations

The source recipe and input files for each version are listed in [model_inputs.json](model_inputs.json). Use the [source runner](../../../../scripts/run_source_model.py) to copy them to a fresh output directory and run the calculation. `model.py` reconstructs and scores the saved law.
