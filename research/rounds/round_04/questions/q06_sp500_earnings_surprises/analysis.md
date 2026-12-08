# Q06: FactSet Q3 positive EPS surprise percentage November 6

## Question and resolution

Each Friday during results season, FactSet publishes how many S&P 500 companies have reported and what share of them beat analysts’ earnings estimates. What percentage of S&P 500 companies that have reported third-quarter results will have beaten the consensus earnings-per-share estimate, according to FactSet’s Earnings Insight published on Friday, November 6?

Resolves on the percentage of S&P 500 companies reporting a positive EPS surprise for Q3 2026 as stated in FactSet’s Earnings Insight dated November 6, to one decimal place.

Answer in percentage points, to 1 decimal place. Bullseye tolerance: ±1.1; partial tolerance: ±2, in the same units. The partial band includes bullseyes; “partial only” excludes them.

At the displayed 1,000-coin reference stake: 2,500 coins for a bullseye, 1,750 for a partial payout and 0 for a miss. The [saved definition](../../questions.json) records the full wording and accounting qualifications.

## Research and model

I modelled the future earnings beat count with beta-binomial regimes while retaining already observed beats. Means, concentrations and weights are judgmental. Denominator uncertainty and changing sector composition remain part of the analysis.

Latest research proposal after deeper review: **81.0 percentage_points**, model `oct28_2026_v2`, proposed coins **0**, partial-band confidence **52%**. See the detailed review below. The source inputs and allocation were prepared before lock on 28 October; delivery validation completed after lock on 29 October. These are preserved proposals, not official decisions or entries. Earlier research is preserved below.

### Official target

Enter your prediction as a percentage to one decimal place, e.g., 78.4

Bullseye within ±1.1%, partial within ±2%; displayed returns 2,500/1,750/0 at 1,000 reference coins. Confidence: “How confident are you that your forecast lands within ±2%?”

### Verified evidence

FactSet’s latest report successfully read was October 16:9% of companies had reported, and 84% beat EPS estimates, compared with five- and ten-year full-season averages of 78% and 77%. The October 23 article URL returned 404 during this capture, so today’s update is not verified.

### Initial assessment

The early 84% tally is a small and sector-selected sample. It should shrink toward a broader seasonal base rate, with remaining-company composition retained; it is not a defensible final forecast by itself.

### Research and model approach

Model wins among companies already reported plus future reporters, using sector-aware beta-binomial or hierarchical beat rates and an explicit uncertain denominator for the November 6 cutoff. Include common shocks/estimate revisions.

### Definition trap

Positive EPS surprise share, not revenue beats, surprise magnitude or earnings growth. Use the dated November 6 report’s printed figure; do not assume a reconstructed fraction replaces its publication rounding.

### Catalysts

The October 23 and October 30 tallies and the large earnings wave; only information published before the lock can enter the frozen forecast.

### Remaining gaps

- October 23 report not accessible at capture
- Historical same-week beat-rate changes
- November 6 reporter count and rounding convention

### Sources

- <https://insight.factset.com/sp-500-earnings-season-update-october-16-2026>
- <https://insight.factset.com/sp-500-earnings-season-update-october-23-2026>

### Update history

- 2026-10-23T15:50:15.630464+00:00: Initial read-only intake and first analysis. No PMF/stress-law or numeric decision created.

### Model specification: FactSet positive EPS surprises, dated November 6 report

**Proposed answer: 81.0%.** Exact central B33.77606%, partial-only 18.39679%, miss 47.82715%; no explicit void rule. Partial-or-better 52.17285%, proposed confidence 52 rounded nearest integer. Expected conditional gross 1166.3454 per 1000 stake, profit+166.3454 under audited gross/proportional planning assumption; central edge is weak relative to uncertainty.

### Definition and evidence

Official question definitions, Q06: share of S&P500 companies which have reported Q3 2026 results beating consensus EPS, according to FactSet Earnings Insight dated Friday November 6. It is not surprise magnitude, revenue beats, earnings growth or full-season final beat share. Input one decimal, ±1.1/±2, payouts 2500/1750/0 per 1000. Printed FactSet percentages inspected are whole integers; model uses the printed outcome expressed .0. A separate tenth-publication stress covers possible interpretation/report-format difference.

Latest successfully acquired primary FactSet article and 36 page PDF dated October 23 now available: 24% reported, 83% positive EPS, 5 year average 78%, 10 year 77%, 179 companies expected the next week. Earnings surprise magnitude 2.1% is below historical average; this is context, not direct evidence of beat fraction. Early 84% October 16 came from only 9% reported, so shrinking early share is justified. October 23 sources were fetched 17:02 UTC; no daily consolidated FactSet update was acquired between October 23 and lock. Reporting companies already announced October 26–28 can change the latent current tally; law visibly retains composition/common shock uncertainty. Do not represent 83% as October 28 measurement.

Primary same-season history pairs: October 20→November 3, 2023:17% reported/73% beats→81% reported/82% beats; October 25→November 8, 2024:37%/75%→91%/75%; October 24→November 7, 2025:29%/87%→91%/82%. Two-week beat-changes+9, 0, −5 percentage points demonstrate large composition risk. Calendar-matched November 1, 2024 was 70% reported/75% beats; November 8 was second Friday. A separate 350 reporter full-law stress covers lower coverage. Calendar/starting coverage differ, only 3 years, and these are changes rather than vintage forecast errors. No calibration claim. No market-implied beat-share expectation acquired.

### Full law and parameter basis

Known published rounding proxies: reported/positive pairs 118/98,119/99,120/100,121/100,122/101, equally weighted; these approximate the 24%/83% rounded metrics, not asserted exact company counts. Final denominator 400/430/455 with weights 20/35/45%, informed by 179 reporters next week and historical November 81–91% coverage. Site background roughly three quarters is not an exact denominator; actual history supports above 75% but uncertainty remains.

Future beat count conditional on known pair/denominator is beta-binomial. Future common beat probability central mixture: 65% Beta(128, 32), 20% Beta(90, 30), 15% Beta(102, 18), mean 80/75/85%, concentrations 160/120/120. This shrinks early 83% toward broader 78% base while retaining weak/strong sector regimes. Means, concentrations and weights are judgments; only current share/history are measured. Already known beats remain fixed conditional on pair, all future beat counts including tails retained. Final fraction rounded nearest whole percentage as printed in inspected reports; allowed answer grid 0.0–100.0 step 0.1 is exhaustively searched(1001 answers). Selected 81.0 gives gross 1166.35; 82.0 gives 1135.68; 80.0 gives 1113.50.

At 81.0: weak remaining stress B23.2022/P13.4896/M63.3082%, gross 816.123; strong remaining stress B24.7491/P15.6270/M59.6238%, gross 892.201; wide common sector risk B19.6028/P11.9865/M68.4107%, gross 699.834. Publication-to-tenth stress B25.4291/P18.8349/M55.7360%, gross 965.337. Broad/shifted laws erase central positive EV; use modest allocation unless portfolio objective forces elsewhere. The integer printing boost to bullseye is a source-format fact plus explicit stress, not a distribution narrowing for payout.

### Sources, catalysts and reproduction

October 30 report arrives after lock, then November 2–6 earnings wave; most current mega-cap reports supply information on magnitude/count before target but after locked forecast. Source publication November 6 time unspecified, first-versus corrected PDF rule not specified.

- https://insight.factset.com/sp-500-earnings-season-update-october-23-2026
- https://advantage.factset.com/hubfs/Website/Resources%20Section/Research%20Desk/Earnings%20Insight/EarningsInsight_102326.pdf
- Historical same URL pattern with october-20-2023, november-3-2023, october-25-2024, november-8-2024, october-24-2025, november-7-2025.

The source recipe is listed below. The information cutoff was 20:49:08UTC October 28.

### Current calculations and reproduction

The model files retain the central and sensitivity laws, assumptions and candidate scores. Scoring uses inclusive Decimal boundaries and exclusive bullseye, partial-only and miss categories. The proposed confidence is partial-or-better probability rounded half-up to a whole percentage point.

The saved numerical scores are in [model_output.json](model_output.json). These checks establish repeatability, not calibration. Tail bucket representative values are not treated as identified moments. Earlier versions remain available for comparison; the version-specific changes are described in this question’s research.

### Deeper funded-question review: 28 October 2026

The deeper evidence work focused on the five funded questions. This question retains the earlier frozen law and answer. The updated optional-participation allocation still proposes zero coins. Its earlier substantive research and full laws remain in force; no new target-specific evidence refresh is claimed in this follow-up.

## Saved model results

| Saved version | Proposed answer | Bullseye | Partial only | Miss | Status |
|---|---:|---:|---:|---:|---|
| oct28_2026_v1 | 81.0 | 33.8% | 18.4% | 47.8% | saved proposal |
| oct28_2026_v2 | 81.0 | 33.8% | 18.4% | 47.8% | saved proposal |

These are estimates for the saved model proposals. They were not recalculated at my final entry; displayed percentages may not sum to 100% after rounding.

Recorded information cutoffs: oct28_2026_v1: `2026-10-28T20:54:14.884056+00:00`; oct28_2026_v2: `2026-10-28T20:49:08+00:00`.

## Final entry and outcome

I did not allocate coins to this question. Its eventual outcome is not present in the retained result evidence.

## Files

- [Model inputs](model_inputs.json)
- [Saved model outputs](model_output.json)
- [Model code](model.py)

[Round overview](../../summary.md)

### Source calculations

The source recipe and input files for each version are listed in [model_inputs.json](model_inputs.json). Use the [source runner](../../../../scripts/run_source_model.py) to copy them to a fresh output directory and run the calculation. `model.py` reconstructs and scores the saved law.
