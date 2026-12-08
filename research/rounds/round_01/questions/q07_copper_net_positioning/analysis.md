# Q07: Copper net positioning

## Question and resolution

Every Friday the Commodity Futures Trading Commission publishes its Commitments of Traders report, showing how speculative traders are positioned in each major futures contract. What will be the net non-commercial position in COMEX copper futures, long contracts minus short contracts, in the Legacy futures-only report for positions as of Tuesday, October 13 2026, published Friday, October 16 2026?

COMEX copper non-commercial long minus short contracts; positions as of October 13, published October 16.

Answer in contracts, as a whole number. Bullseye tolerance: ±3100; partial tolerance: ±10000, in the same units. The partial band includes bullseyes; “partial only” excludes them.

At the displayed 1,000-coin reference stake: 3,000 coins for a bullseye, 2,000 for a partial payout and 0 for a miss. The [saved definition](../../questions.json) records the full wording and accounting qualifications.

## Research and model

I used the frozen copper positioning history to model the contract count. The package retains the raw annual data archives and the source reproduction, with source-availability bounds kept separate from exact publication times.

### Exact resolution and information cutoff

Authority: [CFTC Legacy futures-only](https://www.cftc.gov/dea/futures/deacmxsf.htm), COMEX COPPER-#1 code 085692; noncommercial long minus short, excluding spreading. Positions as of 13 October 2026, scheduled publication 16 October. Contracts are 25,000 lb but the answer is a signed number of contracts, not pounds. Latest published observation at the personal deadline is 29 September, released 2 October: long 123,305 minus short 37,894=85,411; open interest 301,201; spreading 66,934 excluded. Publication 9 October for 6 October positions occurs after the personal deadline 7 October 20:12:52BST. The horizon is two position-report intervals: 29 September→6 October→13 October. Do not substitute managed money, disaggregated or combined options reports. First-publication-versus-correction convention remains unspecified in the saved definition; retain original and revised reports when resolved.

### Newly retrieved evidence and preserved history

Downloaded seven actual CFTC annual Legacy futures-only archives 2020–2026; 352 copper rows from 7 January 2020 through 29 September 2026, with long, short, net, OI in copper-history.csv. Raw ZIPs, SHA256 hashes, URLs and collection window 18:11–18:13 UTC are preserved. Canonical URL pattern [2026 archive](https://www.cftc.gov/files/dea/history/deacot2026.zip). Source-provenance.json identifies every year. Current report independently corroborates latest net 85,411. Annual data are the vintage available today; historical revisions may differ from original Friday releases. No post-cutoff observations entered any calculation. Some holiday observations shift Monday rather than Tuesday; models explicitly forecast two consecutive report observations, not fourteen exact calendar days.

The prior saved ten-week extract and tentative 89,000 idea remain in the immutable archive. Its 8 overlapping two-week changes had positive average drift, but this small window did not justify adopting 89,000. The completed broader comparison replaces that tentative model claim, while preserving its evidence.

### Actual baseline comparison

104 identical rolling origins with two-observation targets; each model fit uses only observations available at its origin. Direct AR uses pairs whose target is already observed at that origin. Drift windows contain 26/52/104 completed two-report changes. AR windows contain 52/104 completed pairs. No random train/test split, no future target leakage. Calculations executed; folds saved individually in rolling-folds.json.

|Model|MAE contracts|RMSE contracts|Latest 52-origin MAE|Current point|
|---|---:|---:|---:|---:|
|persistence|6460|7962|7185|85411|
|drift 26|6484|8066|7254|89191|
|drift 52|6777|8210|7324|87587|
|drift 104|6487|7992|7176|86369|
|ar 52|6884|8319|7737|83043|
|ar 104|6430|8159|7476|85363|

AR104 lowers full-sample MAE by only 31 contracts (0.47%), while increasing RMSE and recent-window MAE. Drift 104's9 contract recent MAE advantage is negligible and its full-sample errors are worse. Persistence earns selection by simplicity and stability. This is a genuine retrospective evaluation with current-vintage inputs, not a reconstructed real-time vintage backtest. Overlapping horizon errors reduce independent information. Price and OI predictors were not added: no same-origin demonstration of incremental predictive value was completed; fabricating such an experiment would weaken the proposal.

### Predictive uncertainty and decision sensitivity

Primary p(Y): equal empirical mass on 104 latest two-report changes, added to 85,411. Decimal serialization adjusts only last weight for exact sum 1. Support 66,275–104,388, empirical mean 86,368.8 and median 86,457.5. The baseline point 85,411 is distinct from these empirical location summaries. No Normal sigma is reverse engineered from bands. The choice of 104 rather than 52 or 208 changes is an explicit practical judgment; 104 balances recency and stability, without claiming a proven optimal window.

For primary answer 85,411, inclusive bullseye interval 82,311–88,511 and inclusive total partial interval 75,411–95,411; partial-only excludes bullseye.

|Change sample|Bullseye|Partial-only|Miss|
|---|---:|---:|---:|
|52|0.250|0.462|0.288|
|104|0.337|0.423|0.240|
|208|0.260|0.380|0.361|
|350|0.234|0.423|0.343|
|104_even|0.365|0.423|0.212|
|104_odd|0.308|0.423|0.269|
|high_regime|0.275|0.510|0.216|

High-regime sensitivity conditions historical origins on net≥60,000 and has 51 observations; it is a diagnostic, not a fitted additional predictor. Nonoverlapping even/odd origins show sampling variability. Long-history miss risk approaches 34–36%, materially above the primary 24%. Unseen tails remain possible. Illustrative subjective 5% replacement mass at±35,000 changes raises miss probability to 27.84%; 10% raises it to 31.63%. These stress weights are judgments, not empirical calibration results.

### Contest objective and proposal choice

Reference stake 1000, displayed payouts 3000 bullseye/2000 partial/0 miss. Weighted displayed payout for 85,411 is 1855.77. Candidate scoring uses exact inclusive Decimal bands; candidate ranking uses rational integer counts to avoid rounding-induced ties. The pure primary-distribution payout maximum nearest persistence is **85,472**, with bullseye 35/104, partial 45/104, miss 24/104, displayed weighted payout 1875. Its improvement 19.23 (about 1%) depends on one historical residual crossing the partial boundary after a61 contract adjustment. I propose 85,411 because this boundary-specific gain is weak evidence of a meaningful optimal answer. A maximin comparison across 52/104/208/350-window distributions gives 86,163; this alternative and all candidate scores are preserved. No claim of globally robust optimality beyond these declared windows.

Payout scaling and gross/net semantics are unknown; these figures are a comparison of displayed rewards at the stated reference stake, not monetary EV or a recommended stake. Answer 85,411 stays primary under declared persistence method. Human review can choose 85,472 for a literal displayed-payout objective without changing the physical distribution.

### Evidence for and against

For stable/high net: recent ten-week observations mostly 67,000–92,000; 29 September 85,411; recent 26-change drift forecast 89,191; high-regime sample has about 78% probability within±10,000 around persistence. Against: recent weeks show sharp reversals (15 September 75,134; 22 September 90,522; 29 September 85,411), recent 52-fold MAE 7,185, broader history materially raises miss risk. Current net is a position stock, not an implied market forecast. No transparent traded market or published consensus for this exact COT stock was found; do not label drift or spot copper price as market-implied COT expectations.

Catalysts before observation: copper price and macroeconomic developments can prompt liquidation or new longs; these are directional possibilities without quantified predictor weights. Next COT release 9 October is after the personal cutoff and is excluded; 13 October measurement and 16 October release resolve the question. Report delays/corrections require monitoring against the named authority. No participant input is needed for the research method.

### Limitations

The calculation uses the reported target, a complete predictive distribution and retained historical inputs. Its limitations are current-vintage revisions, regime instability, finite empirical support, overlapping observations, and unresolved payout and correction conventions.

### Answer comparison and retained stresses

Latest answer changed 85411→85472 in the October 7 final comparison using the same 104-observation predictive law. This was payout-window tuning, not a new observed CFTC outcome.

At my reviewed answer, the saved bullseye estimate was 33.65%; the lowest retained stress estimate was 23. These estimates were not calibrated frequencies.

## Saved model results

| Saved version | Proposed answer | Bullseye | Partial only | Miss |
|---|---:|---:|---:|---:|
| desktop_20261007_v1 | 85411 | 33.7% | 42.3% | 24.0% |

These estimates describe the saved model proposals, not calibrated success rates. Percentages are rounded for display; exact scores remain in [model_output.json](model_output.json).

## Final entry and outcome

| Forecast | Actual | Confidence / 100 | Stake | Net coins | Outcome |
|---:|---:|---:|---:|---:|---|
| 85472 | 68520 | 55 | 1,750 | -1,750 | miss |

## Files

- [Model inputs](model_inputs.json)
- [Saved model outputs](model_output.json)
- [Model code](model.py)

[Round overview](../../summary.md)

### Source calculations

The source recipe and input files for each version are listed in [model_inputs.json](model_inputs.json). Use the [source runner](../../../../scripts/run_source_model.py) to copy them to a fresh output directory and run the calculation. `model.py` reconstructs and scores the saved law.
