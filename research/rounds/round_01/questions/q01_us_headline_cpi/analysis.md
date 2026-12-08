# Q01: US headline CPI inflation

## Question and resolution

On Wednesday, October 14, the US Bureau of Labor Statistics will publish the Consumer Price Index for September. What will be the official headline US CPI year-on-year inflation rate reported for September?

Headline/all-items CPI, 12-month change, not seasonally adjusted; first publication, ignoring later revisions.

Answer in percentage points, to 1 decimal place. Bullseye tolerance: ±0.11; partial tolerance: ±0.2, in the same units. The partial band includes bullseyes; “partial only” excludes them.

At the displayed 1,000-coin reference stake: 2,500 coins for a bullseye, 1,750 for a partial payout and 0 for a miss. The [saved definition](../../questions.json) records the full wording and accounting qualifications.

## Research and model

I anchored the headline CPI forecast on the matched annual nowcast and scored a discrete distribution around it. Wider and shifted laws test the uncertainty. The available evidence did not establish a matched-horizon forecast-error calibration.

### Research development, 6–7 October 2026

The 6 October note proposed 3.6% as a point forecast without a predictive distribution. The 7 October research retained that centre and introduced the judgmental law below.

### Current view and readiness

**Proposed answer: 3.6%.** The freshly accessed Cleveland October 7 table still forecasts September headline CPI at 3.60% YoY; the approved October 6 point forecast therefore needs no change. A deliberately conservative **judgmental physical distribution** is now provided for review: **70% bullseye, 20% partial-only, 10% miss** for an answer of 3.6%. These probabilities are a fallback scenario assessment, not calibrated forecast-error frequencies. The meaningful precision is approximately five percentage points, despite exact machine-readable weights.

### Target definition

September 2026 headline/all-items CPI-U 12-month percent change, **not seasonally adjusted**, as first published by BLS on October 14, 2026 at 08:30 EDT / 12:30 UTC. Later revisions do not change the contest result. Answer precision: one decimal place. Bullseye tolerance ±0.11 percentage points; partial tolerance ±0.20, inclusive, bullseye checked first. At the observed 1,000-coin stake, displayed payouts are 2,500 / 1,750 / zero. Scaling and gross-versus-profit meaning were not established. This is not core CPI, monthly CPI or PCE.

My personal submission deadline is October 7 at 20:12:52 BST / 19:12:52 UTC. It precedes the approximate repository lock and is the operational cutoff for this research.

### Evidence

1. [Cleveland Fed current table](https://www.clevelandfed.org/our-research/indicators-and-data/inflation-nowcasting): updated October 7, September headline annual **3.60**, monthly SA **0.53**, core monthly SA **0.20**, core annual **2.39**. Annual CPI uses NSA data, confirmed in the FAQ. This is the direct-target anchor. Exact publication time is unavailable; regular updates are around 10:00 ET. Its September point agrees with the October 5 and October 6 saved values. The model uses energy prices and lagged inflation; gasoline evidence below overlaps it.
2. [BLS August first release](https://www.bls.gov/news.release/cpi.htm): current page remains August, CPI-U annual **3.4%**, NSA index **334.980**. Gasoline relative importance **3.770%**, core **79.114%**. These support the bridge and sensitivity channels. The release also confirms September publication timing. No September outcome was accessed.
3. [BLS September 2025 archive](https://www.bls.gov/news.release/archives/cpi_10242025.htm): CPI-U NSA **324.800** is the direct annual denominator. The relevant archived release is October 24, 2025.
4. [EIA weekly retail gasoline](https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?f=W&n=PET&s=EMM_EPM0_PTE_NUS_DPG): publication date October 6; August weekly observations **4.211, 4.141, 4.182, 4.218, 4.207** dollars/gallon; September **4.295, 4.455, 4.610, 4.603**. Real calculation yields August average 4.1918 and September 4.49075, a **7.13% increase**. This reproduces the previously unreplicable saved gasoline proxy. These simple weekly averages are not BLS gasoline inflation and not time-weighted calendar-month means.
5. [Nowflation provisional JSON](https://nowflation.com/forecasts/2026-09.json): ensemble 3.597, in-house 3.46, Cleveland 3.60, claimed Street 3.70; quotes dated October 6, claimed Street first captured September 15. It is mutable/provisional. Claimed 36-print MAEs are not independently auditable from retrieved rows and correspond to evening-before-release forecasts rather than this seven-day horizon. Do not use them as empirical uncertainty or demonstrated ensemble skill. [The associated page](https://nowflation.com/cpi/september-2026) and JSON have differing receipt timestamps and monthly Kalshi values; this is a further reason to discount it. It informs plausible lower/higher scenarios, without numerical ensemble weight.

The observations were retrieved on October 7 before the 17:56 UTC information cutoff. Retrieval time and source publication time are distinct.

### Market-implied expectations

[Polymarket event](https://polymarket.com/event/september-inflation-us-annual) displayed about **44% for 3.6**, **26% for 3.7**, **15% for 3.5**, and **7.4% for 3.8**, $98,473 volume. Thus the displayed central three outcomes total roughly 85%; that is a market-price diagnostic, not my physical probability. Different sections round or disagree on quotes; Yes offer prices differ from headline last prices. Full settlement rule text and quote timestamps were not retrieved, and the page labels the event “Past” although its end date is October 14. Total volume is not depth. These defects preclude treating the price vector as an audited distribution. The site's generated macro narrative is excluded as evidence.

My 70% central-band physical judgment is deliberately below that approximately 85% price concentration. No risk-neutral-to-physical numerical conversion or assumption of independent market information is made. Nowflation's claimed Kalshi mean of 3.633 is unverified secondary reporting and receives no numerical weight.

### Baselines, base rate and model value

Annual-rate persistence is **3.4%**, the previous headline reading. It misses the observed September gasoline rise and current direct nowcast; use as a comparator, not a prior distribution. A matched professional survey median is still missing. Philadelphia SPF Q4/Q4 is a different horizon and excluded from numerical construction.

[Cleveland's 2023 assessment](https://www.clevelandfed.org/publications/economic-commentary/ec-202306-real-time-assessment-inflation-nowcasting-cleveland-fed) supports its competitive historical performance and warns about larger pandemic-period errors. Its publication-level comparisons are neither my own backtest nor an exact-horizon error sample. No usable matched annual NSA first-release residual archive was retrieved; direct shell retrieval failed due to unavailable network DNS. This is an honest negative result. A new complicated inflation model would not earn its complexity before this deadline.

### Calculations

[source calculation](source_models/desktop_20261007_v1/calculate.py) was run at 17:55:52 UTC using read-only existing Decimal distribution and scoring utilities. The source recipe generates `calculation-results.json` with the scenario weights and candidate comparison. It is real arithmetic, not a predictive backtest.

Annual bridge: `Y = 100*(September2026_NSA / 324.800 - 1)`. A 3.6% exact annual rate implies index **336.4928**, or NSA monthly growth **0.4516%** from August 334.980. Rates 3.4 / 3.5 / 3.7 / 3.8 imply roughly 0.258 / 0.355 / 0.549 / 0.646% NSA monthly growth. These are exact-rate scenarios, not rounding-bin limits. Do not insert 0.53% SA directly into the NSA bridge.

For a sense of scale, a ±0.1 percentage-point core monthly surprise at a 79% weight changes aggregate monthly inflation about ±0.08 points; a ±2-point gasoline measurement/pass-through discrepancy at a 3.77% weight changes it about ±0.075 points. Their approximate annual-rate effects are of similar magnitude, since the already-observed preceding eleven months are fixed. These are local sensitivity calculations, not measured surprise standard deviations or independent shocks. They motivate multiple neighboring decimal outcomes and meaningful outer tails.

### Distribution assumptions

The center is 100% Cleveland's direct annual point, with **zero discretionary center adjustment**. A symmetric coarse error scenario is added; symmetry expresses absence of a reliable directional correction, not a discovered symmetric residual population. The working distribution of reported one-decimal outcomes is:

| Outcome % | 3.0 | 3.2 | 3.3 | 3.4 | 3.5 | 3.6 | 3.7 | 3.8 | 3.9 | 4.0 | 4.2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Weight % | 1 | 2 | 2 | 10 | 20 | 30 | 20 | 10 | 2 | 2 | 1 |

Central 70%, adjacent ±0.2 outcomes 20%, broader surprise scenarios 10%. Extreme points represent remote-tail scenarios, not literal claims that unlisted decimal values or outcomes outside 3.0–4.2 are impossible. For contest scoring at 3.6 all extreme-tail locations are misses, so moving that remote mass farther out leaves its event probabilities unchanged. For means/quantiles this finite representation is only approximate. Mean and median 3.6, approximate interquartile interval 3.5–3.7. No Normal law or invented residual sigma is imposed.

**Against higher outcomes:** Cleveland core 0.20% monthly; the in-house external point is lower, but weakly validated. EIA September proxy rise may overstate CPI pass-through. Some volatile services may reverse August strength. **Against lower outcomes:** energy is materially higher than August, the direct annual nowcast is stable at 3.60 and provisional external/market diagnostics concentrate around 3.6–3.7. Shelter, food or goods surprises can push either way. Core/services errors are the main residual risk, rather than October oil prices mechanically changing September's already sampled prices.

Probability reliability is low-to-moderate: this is a defensible explicit fallback for a deadline, not demonstrated calibration. Approximate **bullseye sensitivity 50–85%**, with wide profile 50/25/25 and narrow profile 85/10/5. These sensitivity ranges are not confidence intervals.

Center sensitivity is distinct from spread sensitivity: shifting the entire base distribution ±0.1 pp reduces the fixed 3.6 answer's probabilities to **60% bullseye, 22% partial-only, 18% miss** and moves the preferred answer to 3.5 or 3.7 respectively. These actual calculated variants are in the output. The unchanged direct Cleveland annual row supports retaining 3.6; there is no basis to describe its recommendation as invariant to new center evidence.

### Contest answer comparison

| Answer | Bullseye | Partial-only | Miss | Probability-weighted displayed payout at 1,000 |
|---|---:|---:|---:|---:|
| 3.4 | 32% | 32% | 36% | 1,360 |
| 3.5 | 60% | 22% | 18% | 1,885 |
| **3.6** | **70%** | **20%** | **10%** | **2,100** |
| 3.7 | 60% | 22% | 18% | 1,885 |
| 3.8 | 32% | 32% | 36% | 1,360 |

3.6 also leads this candidate set under wide and narrow distributions. The displayed-payout calculation is not net profit or arbitrary-stake EV. At 3.6, bullseye covers reported 3.5/3.6/3.7; partial-only 3.4/3.8. Continuous exact boundaries are 3.49–3.71 bullseye and 3.4–3.8 total hit. Decimal arithmetic was used.

Alternative objectives agree here: the mean/median, largest bullseye probability and largest probability-weighted displayed payout in the evaluated candidate set all select 3.6. No payoff-objective divergence is being hidden. This result relies on the explicitly centered physical scenario profile; asymmetric new evidence could change the comparison.

### Catalysts

Before the personal deadline, reconcile any genuine later Cleveland September-row update or a sourced matched survey; review if direct YoY shifts ≥0.05 pp, its one-decimal recommendation changes, or independent survey differs ≥0.10 pp. A new survey must have provider, horizon, collection/publication time and archived value. No later release is eligible as a pre-lock input. October 14 CPI is the resolution event; subsequent gasoline releases or October-price moves are mostly relevant to next month's CPI.

### Update history

- October 6 approved: 3.6 point-only recommendation, probabilities unknown, blank official state.
- October 7 completion: fresh direct nowcast leaves point unchanged; official index and energy proxy reverified; actual gasoline calculation now reproducible. Adds proposed judgment distribution and robust answer comparison, without claiming a newfound empirical residual sample. Diagnoses technical acceptance failure directly and proposes fixture isolation. No approved numerical state changed.

### Answer comparison and retained stresses

At my reviewed answer, the saved bullseye estimate was 70.00%; the lowest retained stress estimate was 47. These estimates were not calibrated frequencies.

## Saved model results

| Saved version | Proposed answer | Bullseye | Partial only | Miss | Status |
|---|---:|---:|---:|---:|---|
| desktop_20261007_v1 | 3.6 | 70.0% | 20.0% | 10.0% | saved proposal |

These are estimates for the saved model proposals. They were not recalculated at my final entry; displayed percentages may not sum to 100% after rounding.

Recorded information cutoffs: desktop_20261007_v1: `2026-10-07T17:56:00Z`.

## Final entry and outcome

| Forecast | Actual | Confidence / 100 | Stake | Net coins | Outcome |
|---:|---:|---:|---:|---:|---|
| 3.6 | 3.7 | 70 | 2,500 | +3,750 | bullseye |

## Files

- [Model inputs](model_inputs.json)
- [Saved model outputs](model_output.json)
- [Model code](model.py)

[Round overview](../../summary.md)

### Source calculations

The source recipe and input files for each version are listed in [model_inputs.json](model_inputs.json). Use the [source runner](../../../../scripts/run_source_model.py) to copy them to a fresh output directory and run the calculation. `model.py` reconstructs and scores the saved law.
