# Q02: Australian September goods trade balance

## Question and resolution

On Thursday, November 5, the Australian Bureau of Statistics will publish international trade figures for September. What will be the official goods trade balance reported for September, in Australian dollars?

Resolves on the seasonally adjusted balance on goods for September 2026 as first published in the ABS International Trade in Goods release on November 5, in A$ billions to one decimal. Later revisions do not change the result.

Answer in aud billions, to 1 decimal place. Bullseye tolerance: ±0.9; partial tolerance: ±1.5, in the same units. The partial band includes bullseyes; “partial only” excludes them.

At the displayed 1,000-coin reference stake: 2,500 coins for a bullseye, 1,750 for a partial payout and 0 for a miss. The [saved definition](../../questions.json) records the full wording and accounting qualifications.

## Research and model

I modelled exports and imports together, including covariance and scenarios for persistent or reversing lumpy imports. The commodity exposure and reversion fractions are judgments. Broad trade volatility left no attractive central expected-profit case.

Latest research proposal after deeper review: **2.3 aud_billions**, model `oct28_2026_v2`, proposed coins **0**, partial-band confidence **44%**. See the detailed review below. The source inputs and allocation were prepared before lock on 28 October; delivery validation completed after lock on 29 October. These are preserved proposals, not official decisions or entries. Earlier research is preserved below.

### Official target

Enter your prediction in A$ billions to one decimal place; a surplus is positive, e.g., 5.8

Bullseye within ±0.9, partial within ±1.5; displayed returns 2,500/1,750/0 at 1,000 reference coins. Confidence: “How confident are you that your forecast lands within ±1.5?”

### Verified evidence

The ABS August release reports a seasonally adjusted goods surplus of A$495 million (A$0.495 bn), down from A$1.351 bn in July. Goods imports rose faster than exports. ABS schedules the September release for November 5 at 11:30 AEDT.

### Initial assessment

This is a much smaller starting surplus than the UI example of 5.8. Commodity exports, gold shipments and lumpy equipment imports can move the figure in either direction; the example must never serve as a prior.

### Research and model approach

Forecast exports and imports jointly, retaining covariance, and compare that result with a matched-vintage economist survey. Work in A$millions internally, subtract, then round the final A$bn result once.

### Definition trap

Goods only, seasonally adjusted, first release; exclude services. A deficit is negative. The August figure is a level anchor, not an estimate of September.

### Catalysts

Shipment and commodity-price evidence and survey updates before lock. The official September outcome arrives November 5.

### Remaining gaps

- September survey median/range
- September export and import leading indicators

### Sources

- <https://www.abs.gov.au/statistics/economy/international-trade/international-trade-goods/latest-release>
- <https://www.abs.gov.au/statistics/economy/international-trade/international-trade-goods>

### Update history

- 2026-10-23T15:50:15.630464+00:00: Initial read-only intake and first analysis. No PMF/stress-law or numeric decision created.

### Q02: Australian September goods trade balance

Exact target: first-published seasonally adjusted balance on goods September 2026, ABS5 November 11:30AEDT(00:30 UTC), A$billions to one decimal; positive surplus/negative deficit. Goods only; services excluded. Bullseye±0.9 bn, partial±1.5 bn; displayed 2500/1750/0 at 1000 stake. Later revisions excluded. Future release page 404 is expected unpublished status, not missing already-published outcome.

Fresh facts: August goods exports 47.433 bn/imports 46.938 bn, balance+0.495 bn; July+1.351 bn. August exports rose 1.707 bn and imports 2.563 bn. ADP equipment imports jumped 1.907 bn(+79.3%); gold imports 1.504 bn(+91.1%). Vehicle consumption imports fell 0.927 bn. These lumpy items support possible import reversal, but they can persist. RBA1 October September commodity index rose 1.0% in AUD; this is relevant ex-ante price evidence, not export quantities or a complete trade nowcast. Gold/shipment timing and capital equipment uncertainty remain substantial.

Base rate: ABS source supplies paired exports/imports and balance rows August 2022–August 2026. Last 24 monthly levels yield 23 paired changes and net-change SD2.98468 bn; 36 levels 35 changes 2.60799; 48 levels 47 changes 2.52797.2026 already includes balances-2.819 to+5.184 bn. Current trade regime is much lower-surplus than 2022; do not use full-history mean or site's illustrative 5.8 as anchor. Paired covariance matrix of recent changes [[5.12415,-0.88927],[-0.88927, 2.00565]]bn² gives net variance 8.90834bn². Retains covariance rather than independently combining export/import SDs.

Predictive judgment: expected exports 47.433+80%*1%*47.433=47.81246 bn; imports 46.938-50%*(1.907+1.504)+25%*0.927=45.46425 bn; base balance 2.348214 bn.80% resource-exposure, 50% reversion and 25% vehicle rebound are judgment, explicitly unfitted.65% base regime, 20% persistent-import center 0.9, 15% strong-reversal center 3.8. Each t5 law uses scale 2.31196 so its SD matches 2.98468 bn. Overall mean~2.276 bn and slightly larger SD due between-regime uncertainty. This deliberately retains empirical volatility and may overstate optimal-nowcast residual noise; no matched-vintage economist forecast-error data acquired.

Candidate search-30.0..30.0 by 0.1(601 answers). Law covers±150.0 plus exact-miss tail buckets±1000; scoring exact on declared domain±100. Tail representative values must not be used for exact moments; underlying continuous mean/SD separately supplied. Model stresses imports persistent center-1.5 bn/scalesx 1.15, stronger surplus+1.8/x1.15, broad shipmentsx 1.45. Best central 2.3 bn; Pbull 0.282156, Ppartial-only 0.158822, Pmiss 0.559022, hit 0.440978 -> proposed 44%. Gross/proportional profit-16.67/1000, stress-238 to-276/1000 at 2.3. Answer optimization cannot fix broad outcome uncertainty. No stake suggested if optional participation and alternative positive-EV opportunities suffice; the whole-bankroll comparison must account for cash forfeiture. No survey median verified (direct 403); gap can materially affect answer/allocation.

Sources: [ABS August release+complete HTML chart histories](https://www.abs.gov.au/statistics/economy/international-trade/international-trade-goods/aug-2026), [RBA September commodity price index](https://www.rba.gov.au/statistics/frequency/commodity-prices/2026/icp-0926.html). Both primary; record first-release target versus revised history mismatch. No standalone market-implied trade balance distribution obtained.

### Current calculations and reproduction

The model files retain the central and sensitivity laws, assumptions and candidate scores. Scoring uses inclusive Decimal boundaries and exclusive bullseye, partial-only and miss categories. The proposed confidence is partial-or-better probability rounded half-up to a whole percentage point.

The saved numerical scores are in [model_output.json](model_output.json). These checks establish repeatability, not calibration. Tail bucket representative values are not treated as identified moments. Earlier versions remain available for comparison; the version-specific changes are described in this question’s research.

### Deeper funded-question review: 28 October 2026

The deeper evidence work focused on the five funded questions. This question retains the earlier frozen law and answer. The updated optional-participation allocation still proposes zero coins. Its earlier substantive research and full laws remain in force; no new target-specific evidence refresh is claimed in this follow-up.

## Saved model results

| Saved version | Proposed answer | Bullseye | Partial only | Miss | Status |
|---|---:|---:|---:|---:|---|
| oct28_2026_v1 | 2.3 | 28.2% | 15.9% | 55.9% | saved proposal |
| oct28_2026_v2 | 2.3 | 28.2% | 15.9% | 55.9% | saved proposal |

These are estimates for the saved model proposals. They were not recalculated at my final entry; displayed percentages may not sum to 100% after rounding.

Recorded information cutoffs: oct28_2026_v1: `2026-10-28T17:08:00+00:00`; oct28_2026_v2: `2026-10-28T17:08:00+00:00`.

## Final entry and outcome

I did not allocate coins to this question. Its eventual outcome is not present in the retained result evidence.

## Files

- [Model inputs](model_inputs.json)
- [Saved model outputs](model_output.json)
- [Model code](model.py)

[Round overview](../../summary.md)

### Source calculations

The source recipe and input files for each version are listed in [model_inputs.json](model_inputs.json). Use the [source runner](../../../../scripts/run_source_model.py) to copy them to a fresh output directory and run the calculation. `model.py` reconstructs and scores the saved law.
