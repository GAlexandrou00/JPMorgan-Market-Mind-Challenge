# Q09: US 10-year note auction bid-to-cover ratio

## Question and resolution

The US Treasury borrows by auction, and the ratio of bids received to bonds on offer, the “bid-to-cover”, is the market’s quick read on appetite for US debt. What will be the bid-to-cover ratio at the Treasury’s 10-year note auction on Tuesday, November 10?

Resolves on the bid-to-cover ratio in the Treasury’s official auction results for the 10-year note auctioned on November 10, to two decimal places. If the auction date moves within the week, the rescheduled auction resolves the question.

Answer in ratio, to 2 decimal places. Bullseye tolerance: ±0.04; partial tolerance: ±0.12, in the same units. The partial band includes bullseyes; “partial only” excludes them.

At the displayed 1,000-coin reference stake: 3,000 coins for a bullseye, 2,000 for a partial payout and 0 for a miss. The [saved definition](../../questions.json) records the full wording and accounting qualifications.

## Research and model

I compared matched new-issue auction observations and adopted a simpler Student-t predictive law. Earlier strong- and weak-demand mixtures remain alternatives. The interpretation assumes a comparable sampling process and retains uncertainty around reopening signals.

Latest research proposal after deeper review: **2.48 ratio**, model `oct28_2026_v3`, proposed coins **2417**, partial-band confidence **69%**. See the detailed review below. The source inputs and allocation were prepared before lock on 28 October; delivery validation completed after lock on 29 October. These are preserved proposals, not official decisions or entries. Earlier research is preserved below.

### Official target

Enter your prediction to two decimal places, e.g., 2.55

Bullseye within ±0.04, partial within ±0.12; displayed returns 3,000/2,000/0 at 1,000 reference coins. Confidence: “How confident are you that your forecast lands within ±0.12?”

### Verified evidence

CME’s October 7 auction report lists bid-to-cover of 2.77 versus 2.71 previously, with a $39 bn reopening and a 5.300% high yield. The official Treasury page was readable as a directory but its dynamic auction rows were unavailable in extraction; the primary auction record remains to be archived.

### Initial assessment

A reopening is an imperfect analogue for a November refunding new issue. High yields can draw demand, but supply size, dealer capacity and rate volatility can offset that. No public consensus was identified.

### Research and model approach

Build a distribution from comparable 10-year new-issue auctions, separating reopenings, and condition on size and pre-lock rate/volatility information. Stress uncertainty in the November 4 refunding announcement, which follows the inferred lock.

### Definition trap

Bid-to-cover ratio, not indirect bidder share, stop-out yield, tail or total bid amount. If the auction moves within that week the rescheduled auction resolves it; a move outside the week is unspecified.

### Catalysts

November 4 refunding terms, rates and demand conditions up to the auction, and the official result shortly after 13:00 EST on the auction date.

### Remaining gaps

- Primary historical new-issue result archive
- November issue size unavailable until later announcement
- Out-of-week rescheduling rule

### Sources

- <https://www.cmegroup.com/education/events/econoday/692908>
- <https://www.treasurydirect.gov/auctions/announcements-data-results/>

### Update history

- 2026-10-23T15:50:15.630464+00:00: Initial read-only intake and first analysis. No PMF/stress-law or numeric decision created.

### Q09 target, evidence and predictive judgment

**Facts and base rate.** The Treasury API supplied 23 matched records: competitive close dates 2021-01-01 through 2026-10-28, original term 10-Year, reopening No, inflationProtectedNo, nonempty published result. Future announced rows were excluded.23 exact NEW issues have mean 2.47826, sample SD0.11625; latest 7 mean 2.45429, SD0.08772. Original Treasury PDF snapshots for latest matched issues and Oct 7 reopening are retained and their text is extracted. The Aug 12 new issue is 2.53 on$42 bn offered; Oct 7 reopening 2.77 on$39 bn offered. Do not confuse SOMA-inclusive total sold with offered amount or recompute the ratio from a wrong denominator. No public consensus bid-to-cover forecast located.

**Judgment and law.** Central 65% Normal(historical mean 2.47826, historical SD*sqrt(1+1/23)=approximately 0.11875), 25% Normal(2.64, 0.13) strong end-demand, 10% Normal(2.30, 0.18) weak/volatile refunding. Weights are judgments. Strong 2.64 shrinks October reopening strength toward matched new-issue history; the reopening is not quietly pooled as a comparable auction. Scale is not narrowed to fit contest bands. Gaussian mixtures conditioned on positive ratios and rounded to official hundredths. Stress matched-history-only, weak-demand and strong-demand full laws retained; at 2.50 displayed EV1689.4/871.5/956.9 versus 1424.95 central. Preferred answers 2.48/2.36/2.64. Shared rate/supply risk could co-move with other financial questions; independence is provisional.

**Gaps/catalysts.** Nov 4 quarterly refunding terms, issue size and auction-day yields/volatility unknown before lock. Recent high yields can attract buyers but also indicate duration/volatility pressure. Current macro news does not identify a causal bid-to-cover coefficient. Rescheduling outside the specified week/cancellation branch remains unresolved, not an invented positive void forecast.

### Current calculations and reproduction

The model files retain the central and sensitivity laws, assumptions and candidate scores. Scoring uses inclusive Decimal boundaries and exclusive bullseye, partial-only and miss categories. The proposed confidence is partial-or-better probability rounded half-up to a whole percentage point.

The saved numerical scores are in [model_output.json](model_output.json). These checks establish repeatability, not calibration. Tail bucket representative values are not treated as identified moments. Earlier versions remain available for comparison; the version-specific changes are described in this question’s research.

### Q09 deeper review: recommended versioned model revision

**Recommendation: use the simpler matched-new-issue Student-t predictive law and answer 2.48, while preserving the earlier 2.50 mixture as history and a full stress.** The first law's65/25/10 weights were openly judgmental but did not have a tested mapping from recent reopening strength into next new-issue demand. New rolling-origin comparisons support a parsimonious recent-new-issue mean baseline; they do not establish a calibrated distribution or justify eliminating strong-demand/weak-demand stress.

The source recipe and its inputs are listed below. The retained research also records checks against the shared candidate scorer.

### Proposed current result

|Answer|Bullseye|Partial-only|Miss|Partial-or-better|Proposed confidence|Displayed EV/1000|Conditional profit/coin|
|---:|---:|---:|---:|---:|---:|---:|---:|
|2.48|29.0901%|40.3106%|30.5994%|69.4006%|69|1678.9127|+0.6789127|

Confidence is rounded partial-or-better, not bullseye, reliability or proprietary scoring. Void 0 remains a normal-auction planning assumption: out-of-week move/cancellation mechanics and probability are UNKNOWN. Numeric payouts 3000/2000/0; no badge multiplication or bonus/confidence value. Net accounting conditional on existing gross/proportional payout audit. **A large stake would be an expected-profit allocation to an uncertain question, with only 29% central bullseye probability, not a sure answer.**

### Exact target and source audit

Official target unchanged: nominal 10-year note Nov 10 auction official bid-to-cover, two decimals,±0.04 bullseye/±0.12 partial inclusive. Rescheduled auction within that week included; outside-week unspecified. Normal close 13:00 EST(18:00 GMT). Treasury results PDF ratio excludes SOMA add-ons from the ratio denominator; avoid replacing announced offering amount with SOMA-inclusive total awarded.

The primary source was the official Treasury notes feed. This review parsed 102 nominal 10-year NEW issues Feb 2000–Aug 2026. New issues used reopening No/inflationProtectedNo/originalSecurityTerm 10-Year and nonempty bid-to-cover before cutoff. Four original 10-year CUSIPs subsequently reissued at 3-year or 6-year remaining maturity were found in the broad original-term feed. They are **excluded from preceding 10-year reopening predictors** from that predictor sample; their presence does not change the 23 current new-issue anchors or any new-issue central parameter. Excluding them fixes a false one-day “preceding reopening” in 2019.

All matched preceding reopenings in evaluation are at least 27 days before target auction, so existed before a target-minus 13 day pseudo-lock matching today's horizon. No later auction outcome is passed to a forecast callback. Original source correction vintages are not recovered. Current-feed auction dates and results provide a credible availability sequence, not proof of a fully vintage-frozen historical archive.

The historical extraction contained 280 original-term records; filtering left 276 properly matched rows, including 102 new issues. New-issue cadence was 2/year 2000–01, 3 in 2002, 4/year 2003 on; do not call those early cadence changes missing quarterly data. Exact dates retained.

### Chronological comparison

I evaluated predefined persistence, 12-issue mean, 20-issue mean, expanding mean, reopening-adjusted, rolling reopening-slope and 20-issue KDE laws. Each fold trains strictly on earlier new issues; matched reopening predictor also precedes pseudo-lock.67 common folds from 2010, with 23 since 2021 and 11 since 2024. The comparison results and availability limitations are shown below.

|Method, 2021 on|n|MAE|RMSE|Three-event Brier|Mean negative log score|
|---|---:|---:|---:|---:|---:|
|Last new issue|23|0.1604|0.1927|0.6361|4.4301|
|Recent 12 mean Student-t|23|0.0998|0.1248|0.6680|3.9786|
|Recent 20 mean Student-t|23|0.0993|0.1243|0.6652|3.9774|
|Recent 20 mean Normal|23|0.0993|0.1243|0.6602|3.9625|
|Preceding reopening + prior mean gap|23|0.1273|0.1576|0.6300|4.2061|
|Rolling 40-pair reopening-anomaly slope|23|0.1007|0.1247|0.7010|4.0387|
|Recent 20 Gaussian KDE|23|0.0993|0.1243|0.6958|4.0347|

Brier diagnostics above score three exclusive events at each model's **rounded mean answer**, not a separate payout-optimized answer. Methods trade off metrics; no universal winner is claimed. Recent means improve point error and density log score over simple persistence and fully adjusted reopening; Brier does not rank them best. KDE adds complexity without an evident benefit here.12/20 mean performance is near tied. Choosing 20 fixes a simple five-year quarterly window and retains more observations; it is not a tuned optimum or evidence that precisely 20 is correct.

The recent 20 Student-t model's2021 on average bullseye probability 23.93% versus 21.74% realized; partial-or-better 59.69% versus 73.91% realized. Since 2024 predicted bullseye 25.81% versus 18.18% realized, partial-or-better 63.35% versus 81.82% realized. These small dependent samples do **not** show uniformly overconfident or uniformly underconfident probabilities; do not fit a calibration multiplier from them. For 2010 on 67, 20-mean t predicted 18.74% bullseye versus 17.91% realized, partial 48.13% versus 47.76% realized; changing regimes weaken transport to 2026.

Descriptive reopening anomaly correlation is 0.674 since 2010, but only 0.143 since 2021(n23). Long-sample association includes shared regime/trend effects and is not a causal demand coefficient. Rolling slope predictor does not clearly improve recent error or density scores; the contemporary strong reopening remains a meaningful **full alternative**, not an established central adjustment.

### Current law and model risk

Latest 20 NEW issues, Nov 2021–Aug 2026: mean 2.4765, sample SD0.11590718. Normal IID unknown-mean/variance Jeffreys-prior posterior prediction is Student-t(df 19, location 2.4765, scale 0.11876951=s*sqrt(1+1/20)). This is a transparent supported statistical assumption, not empirically proven iid Normality. Rounded to 0.01 and conditioned positive; Student-t parameter uncertainty adds tails. All candidate scoring uses Decimal inclusive boundaries after this predictive law is built.

Eight full alternative laws, scored at proposed 2.48:

|Alternative|Preferred answer|Displayed EV at 2.48/1000|
|---|---:|---:|
|Recent 12 Student-t|2.47|1914.06|
|Recent 20 Normal|2.48|1709.51|
|Recent 20 KDE|2.48|1595.60|
|1.6x regime dispersion Student-t|2.48|1147.35|
|Recent 40 reopening-anomaly predictor|2.58|1113.24|
|Preserved initial central 65/25/10 mixture|2.50|1413.16|
|Preserved initial weak-demand law|2.36|924.64|
|Preserved initial strong-demand law|2.64|864.82|

The reopening slope stress uses current pre-target fitted 40-pair anomaly slope, projecting 2.5808555 with predictive scale 0.1651993(df 39). This is a sensitivity model, not a reliable estimate of the true conditional center. Original weak/strong stresses remain judgmental alternatives; they can produce negative expected profit at 2.48. No arbitrary averaging of stresses into central probabilities or taking their minimum as a statistical confidence bound.

Candidate grid 1.50–3.50 in 0.01 steps. Existing exact scoring matches candidate review. Central probability tails bound any answer outside this grid's maximum possible expected displayed payout below 0.0013 coins per 1000, versus 1678.91 central best, so the central answer is also certified against all positive two-decimal answers outside the grid under this law. Tail bucket 20 includes ratios above 10.005 and is uniformly miss over the searched domain; moments using its label are approximate. Largest atom placed last so existing exact Decimal normalization preserves tiny tails across execution precision.

### Current refunding context and remaining limits

Primary Treasury [August 5 refunding statement](https://home.treasury.gov/news/press-releases/sb0590) says current nominal coupon auction sizes are expected to remain stable for several quarters; its August new 10-year size was$42 bn. This supports an expected$42 bn November issue, while the actual November 4 announcement remains after lock. Its next-refunding date and [current document index](https://home.treasury.gov/policy-issues/financing-the-government/quarterly-refunding/most-recent-quarterly-refunding-documents/) agree on Nov 2 financing estimates/Nov 4 terms. Raw current pages, hashes and exact 21:24 access times are retained. This reduces the argument for a large central supply-size shock; it does not forecast demand.

Search found secondary summaries attributed to bank November refunding previews; no accessible original numeric BTC forecast was acquired, so none is imported as a measured consensus. Futures/yield levels do not uniquely imply bid-to-cover. Nov 4 terms, Nov 6 employment and Nov 10 CPI before the auction are still major after-lock demand/volatility channels. Rates and political uncertainty may create dependence with other questions; central marginals do not identify portfolio dependence.

### Prior mistakes applied

The review applied the following principles: current expected-profit objective supersedes old bullseye-first preference; partial-heavy profit is valid but not called certainty. Exact source/remaining maturity and auction type checked; current law built separately from scoring. Small outcome samples do not establish calibration or justify a global probability haircut. Frozen full stress laws retained and scored at the actual proposed answer. Genuine reproduction and existing scorer checks are calculation QA only. 

Cutoff 21:27 GMT for new world evidence; later activity is source modeling/validation. Model selection remains exploratory with no untouched final holdout; recent regime and sample size are consequential gaps. A revised distribution requires a fresh comparison of answers and allocations.

Latest complete laws and scoring: model package. Independent source reruns and table reconciliation: review verification. Q05 law is conditional on vote publication; final table separates the 0.5% void branch. Confidence is the unconditional partial-band probability rounded half-up to whole percent; official scoring effect and exact UI increments were not established.

## Saved model results

| Saved version | Proposed answer | Bullseye | Partial only | Miss | Status |
|---|---:|---:|---:|---:|---|
| oct28_2026_v1 | 2.50 | 23.8% | 35.5% | 40.7% | saved proposal |
| oct28_2026_v2 | 2.50 | 23.8% | 35.5% | 40.7% | saved proposal |
| oct28_2026_v3 | 2.48 | 29.1% | 40.3% | 30.6% | saved proposal |

These are estimates for the saved model proposals. They were not recalculated at my final entry; displayed percentages may not sum to 100% after rounding.

Recorded information cutoffs: oct28_2026_v1: `2026-10-28T20:56:04.923344+00:00`; oct28_2026_v2: `2026-10-28T20:53:00+00:00`; oct28_2026_v3: `2026-10-28T21:27:00+00:00`.

## Final entry and outcome

| Forecast | Actual | Confidence / 100 | Stake | Net coins | Outcome |
|---:|---:|---:|---:|---:|---|
| 2.48 | 2.46 | 69 | 2,420 | +4,840 | bullseye |

## Files

- [Model inputs](model_inputs.json)
- [Saved model outputs](model_output.json)
- [Model code](model.py)

[Round overview](../../summary.md)

### Source calculations

The source recipe and input files for each version are listed in [model_inputs.json](model_inputs.json). Use the [source runner](../../../../scripts/run_source_model.py) to copy them to a fresh output directory and run the calculation. `model.py` reconstructs and scores the saved law.
