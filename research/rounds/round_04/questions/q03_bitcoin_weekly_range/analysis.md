# Q03: Bitcoin seven-day high-low range divided by Monday open

## Question and resolution

Bitcoin trades around the clock, weekends included, and its swings are measured in percentages rather than dollars. What will be Bitcoin’s trading range for the seven days from Monday, November 2 to Sunday, November 8, expressed as the highest price minus the lowest price as a percentage of the price at the start of the week?

Resolves on Coinbase BTC-USD daily data for November 2 to 8 (UTC days). The result is the highest of the seven daily highs minus the lowest of the seven daily lows, divided by the Monday 00:00 UTC open, as a percentage to one decimal.

Answer in percentage points, to 1 decimal place. Bullseye tolerance: ±1.1; partial tolerance: ±2, in the same units. The partial band includes bullseyes; “partial only” excludes them.

At the displayed 1,000-coin reference stake: 2,500 coins for a bullseye, 1,750 for a partial payout and 0 for a miss. The [saved definition](../../questions.json) records the full wording and accounting qualifications.

## Research and model

I used historical weekly Bitcoin ranges with volatility conditioning, an implied-volatility comparison and a jump branch. Option-implied volatility is risk-neutral and venue-specific; converting it into a physical weekly range distribution remains an assumption.

Latest research proposal after deeper review: **6.4 percentage_points**, model `oct28_2026_v2`, proposed coins **0**, partial-band confidence **51%**. See the detailed review below. The source inputs and allocation were prepared before lock on 28 October; delivery validation completed after lock on 29 October. These are preserved proposals, not official decisions or entries. Earlier research is preserved below.

### Official target

Enter your prediction as a percentage to one decimal place, e.g., 9.5

Bullseye within ±1.1%, partial within ±2%; displayed returns 2,500/1,750/0 at 1,000 reference coins. Confidence: “How confident are you that your forecast lands within ±2%?”

### Verified evidence

A fresh Coinbase daily-candle download provides 30 complete, non-overlapping Monday–Sunday UTC weeks from March 23 through October 18. Their exact target statistic has a median 7.14%, interquartile range 5.49–8.66%, and 10th–90th percentiles 5.08–11.13%. These are descriptive historical quantiles, not forecast probabilities.

### Initial assessment

A weekly high-low range is nonnegative and right-skewed. Quiet trading and a jump week both need substantial representation; predicting the price direction does not answer this question.

### Research and model approach

Use exact Coinbase weekly ranges plus a volatility-conditioned path/bootstrap mixture with jumps and weekend effects. Condition on realised/implied volatility available at lock; stress a higher-volatility regime rather than treating 30 observations as calibrated.

### Definition trap

Use the maximum daily HIGH and minimum daily LOW, not closing-price extremes. Divide by Monday’s UTC OPEN, not the low, Friday close, or an average. Preserve all seven UTC days and filter any extra API candles.

### Catalysts

Late-October policy/earnings information before lock; early-November macro and event-driven risk during the target week. Weekend trading is included.

### Remaining gaps

- Current option-implied volatility and skew
- Longer matched-regime history and jump stress
- UTC boundary and outlier trade validation

### Sources

- <https://docs.cdp.coinbase.com/api-reference/exchange-api/rest-api/products/get-product-candles>
- <https://api.exchange.coinbase.com/products/BTC-USD/candles?granularity=86400&start=2026-03-23T00:00:00Z&end=2026-10-23T00:00:00Z>

### Update history

- 2026-10-23T15:50:15.630464+00:00: Initial read-only intake and first analysis. No PMF/stress-law or numeric decision created.

### Q03: Bitcoin 2–8 November weekly range

Exact target: Coinbase BTC-USD seven complete UTC candles 2 November 00:00 UTC to 9 November 00:00 UTC, (maximum daily HIGH-minus minimum daily LOW)/Monday 00:00 OPEN*100, rounded to one decimal. High-low range is nonnegative, right-skewed and not a directional/terminal return. Bull±1.1 pp, partial±2.0 pp; displayed 2500/1750/0 at 1000 stake. Coinbase API candle schema verified from primary docs. Exact data publication time unspecified; normal availability assumed, no void branch estimated.

Historical anchor: inherited 23 October direct Coinbase snapshot provides 30 complete nonoverlapping UTC weeks 23 March–18 October. Median 7.1413%, mean 8.2244%, logmean 2.00889, log SD0.408305. Close-to-close 21 day annualized realized 28.7073%, ending 22 October.7 day 30.60%, 60 day 35.47%. Four fresh Coinbase candle requests (three ranges plus short 9 days) timed out despite escalation. Current options successfully refreshed, but realized freshness gap remains. No clean longer matched-regime sample acquired; explicitly not calibration.

Primary market evidence: Deribit book summary 17:02 UTC supplied 1 Nov ATM30.70%, 6 Nov 37.80%, 13 Nov 36.18%, 27 Nov 35.59%; DVOL37.52. Target after Fed 28 October lies beyond very short front expiry. Forward 1 Nov 08 UTC→13 Nov 08 UTC annualized variance-implied volatility 37.6784%, then judgment physical vol 65% forward+35% lagged RV=34.5385%. Historical mean range divided by 1.596 sqrt(7/365) implies 37.2110% annual vol. Current versus historical scaling therefore transparent and independent of contest bands.

Latest v2 after Fed: primary Deribit snapshot 20:52:59.635 UTC: 1 Nov 28.64%, 6 Nov 37.55%, 13 Nov 36.06%, 27 Nov 35.62%; DVOL37.50. Forward 1–13 Nov rises modestly to 37.9325%, physical blend 34.7036%. Front premium falls following Fed decision while the target-window forward is virtually unchanged. New positive law v2 is saved separately; v1 preserved. I used the separately checked Fed action as context for this model.

Predictive judgment: 65% lognormal with historical logshape 0.408305 and location shifted bylog(physicalvol/historic 37.211); 25% using fullforward IV scale, 10% jump law median 14%, log SD0.55. Unbounded positive tails retained through 200.0 plus exact-miss 1000 tail for searched 0..50; exact domain 0..100. Fitted historical weekly shape and explicit jump branch capture more uncertainty than an option terminal-return interval.1.596 sigma mapping is Brownian approximation and is model risk. Mixture weights and implied-to-physical blend are judgment, not estimated volatility risk premium. Options are risk-neutral and Deribit venue differs from Coinbase.

Catalysts: US midterm election 3 November, US payroll release 6 November and ordinary crypto/liquidity/weekend shocks during target week. October 30 expiry can affect the initial regime. No direction forecast made. Quiet lawx 0.78 vol/jump 5%; event lawx 1.35 vol, shape 1.1, jump 20%; broad shape 1.35, jump 15%. Every alternative is a full predictive law, not a probability of model failure.

v1 best 6.3% Pbull 0.306359, Ppartial-only 0.203641, Pmiss 0.490001, hit 0.509999 -> proposed 51%, conditional profit+122.27/1000. Event stress at 6.3 loses 358.28/1000, optimal 8.2; broad-shape loses 122.65/1000. Small expected advantage is fragile and should receive little allocation versus robust high-return questions. Latest v2 best 6.4%: Pbull 0.3043865433, Ppartial-only 0.2038326563, Pmiss 0.4917808004, hit 0.5082191996 -> proposed 51%; conditional profit+117.6735069/1000. Event stress-353.22/1000 at 6.4 (best 8.2), quiet+213.07(best 5.1), broad-shape-130.00(best 5.7). The 0.1 point answer shift occurs across a flat objective and is not a strong economic signal. The saved version scores are listed below.

Sources: [Coinbase candle method](https://docs.cdp.coinbase.com/api-reference/exchange-api/rest-api/products/get-product-candles), [inherited exact Coinbase URL](https://api.exchange.coinbase.com/products/BTC-USD/candles?granularity=86400&start=2026-03-23T00:00:00Z&end=2026-10-23T00:00:00Z), [Deribit primary option book](https://www.deribit.com/api/v2/public/get_book_summary_by_currency?currency=BTC&kind=option), [Deribit primary volatility API](https://www.deribit.com/api/v2/public/get_volatility_index_data). APIs preserve exact timestamps in downloaded bodies and manifests; book mark IV can differ from tradable bid/ask and is a proxy.

### Current calculations and reproduction

The model files retain the central and sensitivity laws, assumptions and candidate scores. Scoring uses inclusive Decimal boundaries and exclusive bullseye, partial-only and miss categories. The proposed confidence is partial-or-better probability rounded half-up to a whole percentage point.

The saved numerical scores are in [model_output.json](model_output.json). These checks establish repeatability, not calibration. Tail bucket representative values are not treated as identified moments. Earlier versions remain available for comparison; the version-specific changes are described in this question’s research.

### Deeper funded-question review: 28 October 2026

The deeper evidence work focused on the five funded questions. This question retains the earlier frozen law and answer. The updated optional-participation allocation still proposes zero coins. Its earlier substantive research and full laws remain in force; no new target-specific evidence refresh is claimed in this follow-up.

## Saved model results

| Saved version | Proposed answer | Bullseye | Partial only | Miss | Status |
|---|---:|---:|---:|---:|---|
| oct28_2026_v1 | 6.3 | 30.6% | 20.4% | 49.0% | saved proposal |
| oct28_2026_v2 | 6.4 | 30.4% | 20.4% | 49.2% | saved proposal |

These are estimates for the saved model proposals. They were not recalculated at my final entry; displayed percentages may not sum to 100% after rounding.

Recorded information cutoffs: oct28_2026_v1: `2026-10-28T17:08:00+00:00`; oct28_2026_v2: `2026-10-28T20:53:00+00:00`.

## Final entry and outcome

I did not allocate coins to this question. Its eventual outcome is not present in the retained result evidence.

## Files

- [Model inputs](model_inputs.json)
- [Saved model outputs](model_output.json)
- [Model code](model.py)

[Round overview](../../summary.md)

### Source calculations

The source recipe and input files for each version are listed in [model_inputs.json](model_inputs.json). Use the [source runner](../../../../scripts/run_source_model.py) to copy them to a fresh output directory and run the calculation. `model.py` reconstructs and scores the saved law.
