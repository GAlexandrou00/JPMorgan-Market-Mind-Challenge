# Q02: China Q3 real GDP YoY

## Question and resolution

On Monday, October 19, China's National Bureau of Statistics will publish third-quarter GDP. What will be the official year-on-year growth rate reported for Q3 2026?

Resolves on the real year-on-year GDP growth rate for Q3 2026 as first published by the National Bureau of Statistics on October 19. Later revisions do not change the result.

Answer in percentage points, to 1 decimal place. Bullseye tolerance: ±.11; partial tolerance: ±.2, in the same units. The partial band includes bullseyes; “partial only” excludes them.

At the displayed 1,000-coin reference stake: 2,500 coins for a bullseye, 1,750 for a partial payout and 0 for a miss. The [saved definition](../../questions.json) records the full wording and accounting qualifications.

## Research and model

I used four conditional GDP regimes for weak domestic demand, export-led stabilization, stronger output and a broader reporting error. Discrete geometric kernels preserve reported tenths and tails. Customs evidence motivated a modest update; the scenario probabilities were not fitted historical frequencies.

### Information set and limitations

Confidence, bonuses, payout scaling and gross/profit remain unconfirmed mechanics; arbitrary-stake planning is conditional. Partial-only excludes bullseye. All probabilities are model estimates; source reproducibility does not establish predictive calibration. Monitoring is not scheduled, and missing checks remain explicit gaps.

### Q02 modeling update: 14 October 2026

Information cutoff: 18:24:29 UTC / 19:24:29 BST. The source calculation is retained alongside the [saved model outputs](model_output.json). Analytical recommendation **4.4%**, required one decimal. 

### New information versus October 13 dossier

**Genuinely new:** October 14 September trade far exceeded expectations. USD exports +36.3% versus Reuters +25.5% forecast; imports +31% versus +24.5%. Official SCIO customs summary reports yuan exports +29.6%, imports +24.6%, Q3 total trade +22.3%. This raises the strong-production branch, while simultaneous imports and price effects limit real GDP translation. [Reuters reporting](https://finance.yahoo.com/economy/articles/chinas-exports-surge-36-3-024110661.html), [official SCIO customs summary](https://english.scio.gov.cn/pressroom/2026-10/14/content_118732891.html).

**Genuinely new counterweight:** September CPI +0.9%; PPI +5.0%, led by production materials +6.5% while consumer production-goods prices −0.1%. This reinforces the nominal-price versus real-volume distinction. [NBS CPI](https://www.stats.gov.cn/sj/zxfbhjd/202610/t20261014_1965477.html), [NBS PPI](https://www.stats.gov.cn/sj/zxfbhjd/202610/t20261014_1965476.html).

October 14 PBoC report, officially republished: first-nine-month TSF flow 27.46 tn, 2.63 tn less than prior year; household loans fell 1.03 tn. Financing stock grew 7.1%; lending rebound headlines alone do not establish recovery in household demand. [PBoC text on Xinhua](https://www.xinhuanet.com/fortune/20261014/239da814f60346378cb485c57f91298c/c.html).

**Newly discovered, not necessarily new information:** an issuer-authored PKU HSBC thinktank column published October 13 puts standalone Q3 real YoY GDP at 4.5% and annual 2026 at 4.7%. Matching producer metadata shows the 4.5 forecast existed earlier; treat this as republication of a forecast rather than a post-customs update or independent second vote. It remains an exact-target professional comparator, with no verified historical error record. [October 13 issuer column](https://finance.sina.com.cn/zl/china/2026-10-13/zl-iniuzuyn0432730.shtml). Retained Nikkei October 6 survey mean 4.4 remains older prior; no fresh exact Reuters median acquired 13–14.

**Market refresh:** primary event displays 4.3–4.6 bracket 71%, buyquote/FAQ73%, $68,132 cumulative volume; AI summary updated Oct 14 17:02 UTC. Persistent “Past Oct 20” heading and quote/rules limitations mean these are observed indications, not calibrated physical probabilities. AI prose's claimed consensus is not an independent survey. [Polymarket event](https://polymarket.com/event/china-gdp-growth-yy-in-q3-2026-20260716161116873).

Fresh-news search window was 13–14 October; old search matches excluded from newnews. Historical facts and prior dossier reused. No unmatched old Reuterspoll or stale TE5.2 was imported as current consensus.

### Predictive distribution and owned assumptions

I choose an explicit conditional scenario mixture, rather than defer every numerical assumption. The four regimes are alternative states averaged once, not independent signals multiplied together:

| Conditional regime | Weight | Center | Geometric decay q |
|---|---:|---:|---:|
| Weak domestic real value added |25%|4.2%|0.55|
| Export-led stabilization |55%|4.5%|0.50|
| Strong late-quarter real output |15%|4.8%|0.55|
| Broad reporting/bridge error |5%|4.4%|0.80|

Within each regime, one-decimal outcome probability is proportional to q^absolute-grid-distance, with its exact two-sided-geometric normalization. q determines uncertainty and is **analyst judgment**, not a fitted residual parameter. Conditional standard deviations are about 0.23, 0.20, 0.23 and 0.63 percentage points. Weights express production-versus-demand/reporting uncertainty; no claim of empirical calibration or causal GDP elasticity.

A transparent pre-refresh sensitivity law has weights 30/55/10/5, centers 4.2/4.4/4.7/4.4. The current update shifts balanced/strong centers +0.1 and strong weight +5 pp, funded by weak domestic −5 pp. Strong nominal customs surprise motivates that modest shift, while price evidence/imports prevent a large uplift. This prior is an explicit reconstruction for sensitivity, not a previously approved PMF.

Base resulting mean 4.465%, median 4.5%, variance 0.0990pp², SD0.315 pp; model 5th–95 thpercentiles 4.0–4.9%. Endpoints 0/10 represent all more-extreme lower/upper tails, totalbase mass 0.0001616%. They preserve scoring for candidate 3.5–5.5; moment approximations at these tiny tails are disclosed. No Gaussian or narrow fixedrange claims.

### Real candidate calculations

| Answer |Bullseye|Partial only|Miss|Expected displayed coins at 1000|
|---:|---:|---:|---:|---:|
|4.2|24.75%|15.35%|59.90%|887.43|
|4.3|31.58%|26.20%|42.22%|1248.00|
|**4.4**|**42.27%**|**21.53%**|**36.21%**|**1433.39**|
|4.5|44.53%|16.87%|38.60%|1408.42|
|4.6|39.84%|19.39%|40.77%|1335.39|

4.4 beats 4.5 by only 24.97 displayedcoins at 1000, despite 4.5's higherbullseye. It captures morepartial outcomes, illustrating why the answer is not simply roundedmean or maxbullseye. This advantage is modest and model-dependent. 4.4 payout variance 1,246,291.59coin², SD1116.37 coins. These are displayed payout moments, not net profit/accounting or staking recommendations.

Six full alternative PMFs were run: pre-refresh reference, weaker domestic weights, higher real export translation, allcenters±0.1, broader conditional kernels/tailreserve. Each is normalized and every branch averaged. At fixed 4.4, bullseye 31.58–48.61%, partial 16.87–26.20%, miss 30.26–50.52%, expected displayed coins 1104.56–1585.03. Bestanswer acrossvariants 4.3–4.6. These are sensitivity ranges, not calibrated confidence intervals or probabilities the base PMF is wrong.

### What remains limited

Matched first publication survey error history is absent; no new exact GDP median/range/contributor count was recovered. This is a real PMF constructed from owned transparent judgment, not an empirically validated statistical winner. Customs values must not be equated with real GDP; prices/imports/domestic value added remain material. Old TE5.2's q/q incoherence remains an excluded lead. Market prices are supporting context only. First print October 19 remains future. 

### Outcome and allocation review: 21 October 2026

Observed stake: 750 coins. Site status: bullseye; actual: 4.5; net gain: 1125. Reviewed answer: 4.4 (CURRENT_ERROR_PLUS_ACTUAL_RECONSTRUCTION_MATCHES_PRIOR_RECORD). Frozen-law bullseye probability at that answer: 42.27%; lowest saved/recovered stress: 31.58%. These are uncalibrated pre-lock model estimates; this is an outcome observation, not a revised forecast.

## Saved model results

| Saved version | Proposed answer | Bullseye | Partial only | Miss |
|---|---:|---:|---:|---:|
| oct14_2026_v1 | 4.4 | 42.3% | 21.5% | 36.2% |

These estimates describe the saved model proposals, not calibrated success rates. Percentages are rounded for display; exact scores remain in [model_output.json](model_output.json).

## Final entry and outcome

| Forecast | Actual | Confidence / 100 | Stake | Net coins | Outcome |
|---:|---:|---:|---:|---:|---|
| 4.4 | 4.5 | 42 | 750 | +1,125 | bullseye |

## Files

- [Model inputs](model_inputs.json)
- [Saved model outputs](model_output.json)
- [Model code](model.py)

[Round overview](../../summary.md)

### Source calculations

The source recipe and input files for each version are listed in [model_inputs.json](model_inputs.json). Use the [source runner](../../../../scripts/run_source_model.py) to copy them to a fresh output directory and run the calculation. `model.py` reconstructs and scores the saved law.
