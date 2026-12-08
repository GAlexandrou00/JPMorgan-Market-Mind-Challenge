# Q04: GLD gold holdings November 6 close

## Question and resolution

SPDR Gold Shares (GLD) is the world’s largest gold fund, and every ounce it holds sits as bars in a London vault. The fund publishes its holdings daily, so it is one of the cleanest measures of whether investors are buying or selling physical gold. What will GLD report as its total gold holdings at the close on Friday, November 6, in tonnes?

Resolves on the “Total Net Asset Value Tonnes in the Trust” figure published by SPDR Gold Shares for the close of Friday, November 6, to two decimal places.

Answer in tonnes, to 2 decimal places. Bullseye tolerance: ±5.7; partial tolerance: ±10, in the same units. The partial band includes bullseyes; “partial only” excludes them.

At the displayed 1,000-coin reference stake: 2,500 coins for a bullseye, 1,750 for a partial payout and 0 for a miss. The [saved definition](../../questions.json) records the full wording and accounting qualifications.

## Research and model

I anchored gold ETF holdings on the latest available sponsor observation and rebuilt the increments for the remaining seven sessions. Empirical flow windows and outflow, rebound and heavy-tail branches preserve regime uncertainty. The horizon correction is separate from simply shifting the earlier eight-session law.

Latest research proposal after deeper review: **1040.65 tonnes**, model `oct28_2026_v3`, proposed coins **1249**, partial-band confidence **63%**. See the detailed review below. The source inputs and allocation were prepared before lock on 28 October; delivery validation completed after lock on 29 October. These are preserved proposals, not official decisions or entries. Earlier research is preserved below.

### Official target

Enter your prediction in tonnes to two decimal places, e.g., 985.40

Bullseye within ±5.7, partial within ±10; displayed returns 2,500/1,750/0 at 1,000 reference coins. Confidence: “How confident are you that your forecast lands within ±10?”

### Verified evidence

The sponsor’s primary page identifies the Trust’s gold holding in tonnes and provides an official historical archive. The extracted page returned AWAITING rather than a readable current holding; no primary latest value was verified in this intake.

### Initial assessment

Holdings are driven by share creations/redemptions, not directly by a change in gold’s dollar price. Recent flows and the starting tonnage matter more than a directional gold-price opinion.

### Research and model approach

Obtain the sponsor’s dated history, then model cumulative net tonnage changes to November 6 using an empirical flow bootstrap with persistent inflow/outflow regimes and large-redemption tails. Re-anchor at the latest pre-lock observation.

### Definition trap

Use the Trust tonnes field for the requested close, not dollar NAV, ounces, or the vault bar list. The sponsor warns that the bar list uses settlement dates while website ownership uses trade dates.

### Catalysts

ETF creations/redemptions through the lock; policy, yields and investor-flow shocks between lock and the November 6 close.

### Remaining gaps

- Verified primary current tonnes and dated history
- Exact publication/update timestamp for the November 6 holding
- No public holdings consensus identified

### Sources

- <https://www.spdrgoldshares.com/usa/gld/>
- <https://api.spdrgoldshares.com/api/v1/historical-archive?product=gld&exchange=NYSE&lang=en>

### Update history

- 2026-10-23T15:50:15.630464+00:00: Initial read-only intake and first analysis. No PMF/stress-law or numeric decision created.

### Model specification: GLD tonnes, November 6 close

**Proposed answer: 1040.62 tonnes.** Conditional gross proportional payout planning: expected displayed return 1,420.5955 per 1,000 stake; profit +420.5955. Exact central bands: bullseye 41.53994%, partial-only 21.83411%, miss 36.62595%; partial-or-better 63.37405%, confidence proposal 63 on an integer slider. No verified void rule; numeric law assumes ordinary publication.

### Definition and evidence

Official definition is question definitions, Q04: sponsor’s Total Net Asset Value Tonnes in Trust for Friday November 6 close, two decimals, ±5.7/±10, payouts 2500/1750/0 at 1000. Gold dollar NAV and settlement-date bar lists are different targets. Sponsor page states trade-date holdings and warns bar lists use settlement dates.

Primary sponsor archive was downloaded 17:01:35 UTC October 28 and refreshed 20:52:55 UTC; the fresh archive still ends October 27 at 1041.65 tonnes (HTTP Last-Modified October 28 02:14:04 UTC). This is the latest verified archive observation, not a claim that October 28 close holdings cannot exist elsewhere. It contains 5,518 numeric daily observations after excluding holidays. Latest flow: October 21 1057.62→October 22 1045.64→October 23 1041.65→October 26 1040.80→October 27 1041.65. Recent outflows matter, but last two sessions no continued large redemption.

Eight subsequent NYSE sessions remain from the anchor through November 6. Measured rolling 8 session changes: last 20 mean−2.282 tonnes, SD5.844; last 60 mean+5.640, SD8.969; last 252 mean+0.126, SD11.110; last 1260 mean+0.432, SD11.964. These overlap and are realized changes, not matched forecast errors. No holdings forecast consensus or market-implied tonnage was identified; neither gold price nor shares turnover is a holdings forecast.

### Full law and parameters

Central predictive law is 45% equal-weight last 20 rolling 8 sessionchanges with N(0, 5 tonne)kernel, 35% last 252 withsamekernel, 10% N(−15, 15)outflowregime, 5% N(+15, 15)rebound, 5% Student-t4(location 0, scale 25). Add to 1041.65 and condition on nonnegative holdings. Weights, kernel and forward regime means/scales are judgments. They were chosen from flow behavior and base-rate scale, independently of contest bands. The recent 20 kernel itself is wider than its measured empirical distribution.

Outcome grid is cents 950.00–1130.00, plus complete lower/upper tail buckets representing nonnegative holdings below 949.995 and holdings at/above 1130.005. These buckets preserve exact band scores for every searched candidate 980.00–1100.00; their representative values 900/1200 do **not** establish full-law tail moments. Tail probability is not discarded. Source scans all 12,001 legal cents in 980–1100 and bounds any outside-domain gross return by 2.5 timesremaining relevant tail mass; bound is below the central optimum, establishing global optimality under this model. Package candidate_answers retains a coarse grid plus cent refinements and each stress optimum, 362 answers total.

At 1040.62, outflow-persistence stress: B25.9417/P16.7974/M57.2609%, return 942.496; rebound: B30.4327/P19.2580/M50.3093%, return 1097.832; wide-model-risk: B26.0519/P17.4815/M56.4667%, return 957.223. Stress preferred answers 1037.48/1046.24/1041.91. Thus central positive EV is sensitive to forward dispersion and persistence. Tiny cent-level optimality is arithmetic, not source precision or forecasting skill. 1040–1041 is economically close.

### Catalysts and limitations

FOMC October 28, gold/yield/ETF flow response, US election November 3, employment November 6. Dependence with BTC/auction/macroeconomic questions is plausible through rates/risk regimes. If a verified October 28 close holding arrives before lock, re-anchor, shorten to 7 sessions and regenerate empirical changes/model; do not merely shift an 8 session law. No source calibration claimed.

### Reproduction and sources

- Sponsor page: https://www.spdrgoldshares.com/usa/gld/
- Archive: https://api.spdrgoldshares.com/api/v1/historical-archive?product=gld&exchange=NYSE&lang=en

Research cutoff 20:49:08 UTC with unchanged primary archive fresh-check 20:52:55 UTC. 

### Current calculations and reproduction

The model files retain the central and sensitivity laws, assumptions and candidate scores. Scoring uses inclusive Decimal boundaries and exclusive bullseye, partial-only and miss categories. The proposed confidence is partial-or-better probability rounded half-up to a whole percentage point.

The saved numerical scores are in [model_output.json](model_output.json). These checks establish repeatability, not calibration. Tail bucket representative values are not treated as identified moments. Earlier versions remain available for comparison; the version-specific changes are described in this question’s research.

### Q04 critical review and material source refresh

**Revised proposal: 1040.65 tonnes.** Central exact probabilities: bullseye 0.410720690336942, partial-only 0.216665865312514, miss 0.372613444350544. Partial-or-better 62.73865556%, proposed integer confidence **63**. Expected displayed gross is **1405.96699014 per 1000 stake**, conditional profit +405.96699014 under the existing audited gross/proportional planning assumption.

### New primary holding available before lock

The sponsor's historical archive was checked again at 21:22:42 UTC and still ended October 27 at 1041.65 tonnes. Inspecting the page's public JavaScript revealed the actual public data endpoint used to display current holdings:

https://api.spdrgoldshares.com/api/v1/data?product=gld&exchange=NYSE&lang=en

At **21:26:58 UTC**, its response reported `data.total_tonnes.value = 1,041.653`, dated **October 28, 2026**, and `total_ounces = 33,490,175.59`, also dated October 28. I used the sponsor’s public holdings endpoint, identified through its page scripts.

The holding date is newer than the archive even though its tonnes round to the same 1041.65. The response's closing-price field still dates October 27; that is a separate field with a different advertised update schedule. The trust holdings field has an advertised 16:00–16:45 New York update window; this response was received at 17:26 New York. I use the dated October 28 holding as the latest post-close anchor. The API does not separately label the figure “final close,” so the archive/publication-vintage caveat remains explicit.

There are now **seven** subsequent NYSE sessions through November 6. All empirical increments were rebuilt for seven sessions, using the archive plus October 28's rounded holding; this is not an eight-session distribution shifted to a new anchor. The raw anchor retains the API’s three decimal places, while final outcome PMFs and candidate answers remain cents.

### Model criticism and full revised laws

The original mixture's 45% weight on the last 20 overlapping changes and chosen persistent-flow scenarios were judgments, not fitted evidence of predictive skill. Such recency weighting can follow a transient creation/redemption regime and can chase noise. Absolute-tonnage stationarity is also imperfect as the fund's size and investor demand change. Neither the sample size nor correct numerical reproduction calibrates the weights.

The revised central law retains those weights rather than tuning them to the new retrospective results. It uses seven-session empirical changes, leaves the 5-tonne smoothing kernels unchanged, scales original eight-session nonempirical drift means by 7/8 and scales by sqrt(7/8). This horizon scaling is an explicit approximation, not a measured flow law. A separate full stress law retains the former nonempirical means/scales. Two additional baseline laws use 95% recent-year empirical changes plus the original 5% t4 tail, and a 47.5% recent-year / 47.5% five-year empirical mixture plus that tail.

At the revised answer:

| Predictive law | Bullseye | Partial-only | Miss | Gross per 1000 |
|---|---:|---:|---:|---:|
| Central | 41.07% | 21.67% | 37.26% | 1405.97 |
| Recent-year empirical baseline plus tail | 37.92% | 22.51% | 39.58% | 1341.78 |
| Half recent-year / half five-year plus tail | 38.51% | 22.87% | 38.61% | 1363.13 |
| Persistent outflow | 26.64% | 17.37% | 55.99% | 970.00 |
| Wide model risk | 27.07% | 17.99% | 54.93% | 991.67 |
| Retain original eight-session regime scales | 40.64% | 21.39% | 37.97% | 1390.30 |

The historical baselines support a positive central edge, but persistent-outflow and wide-law alternatives can erase it. This argues for exposing the allocation's dependence on the law, not declaring the current probability reliable to two decimal places. The answer changed only three cents; that numerical distinction is immaterial relative to model uncertainty.

### Retrospective rolling-origin challenge

The seven-session calculation uses Wednesday origins with seven later numeric NYSE sessions, matching the refreshed anchor weekday/horizon. At each origin, only historical changes ending on or before that origin enter the law. The fixed present-day heuristic and baseline rules are applied without fitting their weights. The candidate grid is -60 to +60 tonnes in quarter-tonne steps, sufficient for a coarse methodological comparison rather than final cent-level scoring.

| Evaluation window | Origins | Central actual bullseye / partial-or-better | Central average predicted probabilities | Central gross / last-value baseline gross |
|---|---:|---:|---:|---:|
| 1 year | 52 | 42.31% / 65.38% | 35.38% / 56.21% | 1.4615 / 1.5192 |
| 2 years | 102 | 34.31% / 55.88% | 35.89% / 57.07% | 1.2353 / 1.3725 |
| 5 years | 258 | 46.12% / 68.99% | 39.74% / 61.50% | 1.5533 / 1.5107 |

The five-year model advantage reverses in the most recent one- and two-year windows; the model is not a demonstrated stable winner over simply predicting unchanged holdings. Average absolute error is also close: five-year 8.59 tonnes central versus 8.65 unchanged; two-year 10.52 versus 10.32. The every-second-Wednesday subset has 129 five-year observations and reduces overlapping target intervals; it gives central bullseye 45.74%, hit 66.67%, gross 1.5097 versus unchanged 1.4341. These diagnostics do not support a mechanical tightening or probability uplift.

Limitations: the model design was selected for this review, the current sponsor archive can contain corrections, and dates are historical availability proxies rather than archived release vintages. Adjacent weekly seven-session horizons overlap; even alternate-week observations retain economic serial dependence. Results are retrospective diagnostics, **not verified out-of-sample calibration**. The earlier eight-session Tuesday diagnostic is preserved separately as the information set before the new anchor.

### Reproduction and preservation

The information cutoff for the revised source anchor is **2026-10-28 21:26:58 UTC**.

Latest complete laws and scoring: model package. Independent source reruns and table reconciliation: review verification. Q05 law is conditional on vote publication; final table separates the 0.5% void branch. Confidence is the unconditional partial-band probability rounded half-up to whole percent; official scoring effect and exact UI increments were not established.

## Saved model results

| Saved version | Proposed answer | Bullseye | Partial only | Miss | Status |
|---|---:|---:|---:|---:|---|
| oct28_2026_v1 | 1040.62 | 41.5% | 21.8% | 36.6% | saved proposal |
| oct28_2026_v2 | 1040.62 | 41.5% | 21.8% | 36.6% | saved proposal |
| oct28_2026_v3 | 1040.65 | 41.1% | 21.7% | 37.3% | saved proposal |

These are estimates for the saved model proposals. They were not recalculated at my final entry; displayed percentages may not sum to 100% after rounding.

Recorded information cutoffs: oct28_2026_v1: `2026-10-28T20:54:11.731579+00:00`; oct28_2026_v2: `2026-10-28T20:49:08+00:00`; oct28_2026_v3: `2026-10-28T21:26:58+00:00`.

## Final entry and outcome

| Forecast | Actual | Confidence / 100 | Stake | Net coins | Outcome |
|---:|---:|---:|---:|---:|---|
| 1040.65 | 1041.37 | 63 | 1,250 | +1,875 | bullseye |

## Files

- [Model inputs](model_inputs.json)
- [Saved model outputs](model_output.json)
- [Model code](model.py)

[Round overview](../../summary.md)

### Source calculations

The source recipe and input files for each version are listed in [model_inputs.json](model_inputs.json). Use the [source runner](../../../../scripts/run_source_model.py) to copy them to a fresh output directory and run the calculation. `model.py` reconstructs and scores the saved law.
