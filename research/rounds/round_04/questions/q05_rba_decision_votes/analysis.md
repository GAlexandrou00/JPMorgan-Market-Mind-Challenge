# Q05: RBA votes in favour of the exact November decision

## Question and resolution

The Reserve Bank of Australia’s Monetary Policy Board has nine members, and since 2025 the Bank has published how many voted for and against each decision, without naming them. How many of the nine members will be recorded as voting for the decision announced on Tuesday, November 3, exactly as it was made? A member who preferred a different outcome, whether a bigger or smaller move or no change at all, counts as voting against.

Resolves on the number of members recorded as voting in favour of the decision in the RBA’s monetary policy decision statement of November 3. “In favour” means the decision exactly as announced; members recorded as against are not counted, whatever alternative they preferred. If the statement does not record a vote, the question is void.

Answer in members, as a whole number. Bullseye tolerance: ±0; partial tolerance: ±1, in the same units. The partial band includes bullseyes; “partial only” excludes them.

At the displayed 1,000-coin reference stake: 3,500 coins for a bullseye, 2,250 for a partial payout and 0 for a miss. The [saved definition](../../questions.json) records the full wording and accounting qualifications.

## Research and model

I compared policy-conditioned vote-count scenarios with sparse empirical and prior-sensitive alternatives. The central preference for nine votes over eight was narrow and could reverse under plausible dissent assumptions. A large expected payout is not evidence of a precisely calibrated vote forecast.

Latest research proposal after deeper review: **9 members**, model `oct28_2026_v2`, proposed coins **2500**, partial-band confidence **70%**. See the detailed review below. The source inputs and allocation were prepared before lock on 28 October; delivery validation completed after lock on 29 October. These are preserved proposals, not official decisions or entries. Earlier research is preserved below.

### Official target

Enter your prediction as a whole number from 5 to 9, e.g., 7

Bullseye within ±0, partial within ±1; displayed returns 3,500/2,250/0 at 1,000 reference coins. Confidence: “How confident are you that your forecast lands within ±1?”

### Verified evidence

The RBA’s September 29 statement says the 25 bp increase to 4.60% was unanimous. It describes elevated inflation and activity slowing under tighter policy. ABS has scheduled the September CPI release for October 28; its August CPI was 4.0% YoY with trimmed mean 3.6%.

### Initial assessment

Unanimity is a plausible candidate to test, supported by the last meeting, but one meeting is not a reliable vote-frequency estimate. A close hold-versus-hike debate can reduce agreement even if the majority policy decision itself is forecast correctly.

### Research and model approach

Use a finite PMF over 5, 6, 7, 8, 9 votes, conditioned jointly on the policy decision and disagreement, plus an explicitly separate void state. Audit every published vote since disclosure began and update after October 28 CPI.

### Definition trap

Only votes for the exact announced action count. A member wanting a larger/smaller move votes against. Bullseye ±0 requires the exact count. If the statement records no vote the question is void; refund/points treatment for void is not specified.

### Catalysts

October 28 Australian CPI can be available before the inferred lock; the November 3 decision is after it.

### Remaining gaps

- Complete vote-history base rate
- Policy pricing and evidence of dissent
- Void accounting and missing-member treatment

### Sources

- <https://www.rba.gov.au/media-releases/2026/mr-26-27.html>
- <https://www.abs.gov.au/statistics/economy/price-indexes-and-inflation/consumer-price-index-australia/latest-release>

### Update history

- 2026-10-23T15:50:15.630464+00:00: Initial read-only intake and first analysis. No PMF/stress-law or numeric decision created.

### Model specification: votes for exact November 3RBA decision

**Proposed answer: 9 votes.** Numeric central PMF conditional on valid publication: 5=.0922, 6=.0727, 7=.1344, 8=.2185, 9=.4822. Exact scores for 9: B48.22%, partial-only 21.85%, miss 29.93%; separate void 0.5%. Unconditional four-way partition: B47.9789%, P21.74075%, M29.78035%, void 0.5%. Confidence proposed 70, rounding 69.71965% unconditional partial-or-better to nearest integer. Pessimistic zero-return-on-void gross 2168.428375 per 1000 stake (profit+1168.428375); refund-on-void gross 2173.428375(profit+1173.428375). Official void payout/points treatment UNKNOWN.

### Definition and current evidence

Official question definitions, Q05: integer 5–9 number voting for decision exactly as announced November 3; ±0/±1, payouts 3500/2250/0 per 1000. Any preference for a larger/smaller move or hold is dissent. If statement lacks vote, question void. RBA standard decision time 14:30AEDT=03:30 UTC. Do not treat 9 as number simply favoring any hike.

Primary ABS September CPI was released October 28 11:30AEDT: headline 4.3% YoYvs 4.0 August, trimmedmean 3.6% vsrevised 3.5, monthly trimmed mean 0.3%. Separately, quarterly trimmed 1.0% Qo Q/3.7% YoY comes from same-day NAB/market commentary and is not identical to monthlyannual 3.6. Latest September 29RBA statement/minutes: unanimous 25 bphike to 4.60%; inflation risks had materialized and domestic capacity pressures persisted. This makes another hike plausible while previous tightening and slowing activity support a pause.

Published-vote primary-history audit since July 2025: July 2025 hold 6–3; Augcut 9–0; Sephold 9–0; Novhold 9–0; Dechold 9–0; Feb 2026 hike 9–0; Marchhike 5–4; Mayhike 8–1; Junehold 9–0; Aughold 9–0; Septemberhike 9–0. Eightof 11 unanimous; 2026 hikes specifically 9, 5, 8, 9 votes. April/May 2025 minutes exist but vote disclosure was not explicit; excluded from vote-frequency denominator. Small, selected policy-regime sample cannot calibrate forward vote probabilities.

Post-CPI secondary pricing reports 82–85% hike; direct fresh primary ASX snapshot acquisition failed/stale. rate probability page says 84% asof October 28 but its page has conflicting cached panels. forex.comcommentary says 85%. Earlier AMP October 23 said 40% and favoredpause, demonstrating this is date-sensitive. Central policy probabilities are judgments informed by current pricing, not asserted measured probabilities. No direct market for exact vote count acquired.

### Conditional tree, void and stresses

Central paths conditional on publication: 79%+25 bp, 18% hold, 2%+50 bp, 0.5%−25 bp, 0.5% allother action sizes. Conditional vote distributions 5..9 respectively:

- +25:[.08,.06,.12,.22,.52]
- hold:[.12,.10,.18,.22,.38]
- +50:[.22,.24,.26,.18,.10]
- −25 andother:[.30,.25,.20,.15,.10]

This averages all paths; it does not select the most likely action and then assume unanimity. Conditional +25 unanimity 52% roughly matches two of 2026 four hikes, with disagreement uncertainty. The separate 0.5% void is judgmental governance/publication risk despite 11/11 observed disclosures. Stress void 0% and 2%, under both zero-return and refund interpretations. Never silently fold void into miss.

At proposed 9, high-dissent stress conditional B21.25/P24.50/M54.25%, gross 1295; consensus-hike stress B66.90/P17.65/M15.45%, gross 2738.625. Central 8 gives gross 2152.10 versus 9 at 2179.325: only 27.225 per 1000 or 2.7225% stake difference. High-dissentstress prefers 8. Confidence and allocation should expose this near tie and substantial model risk. All 5 legal answers searched.

### Catalysts, sources and reproduction

No additional Australian CPI before the decision; RBA communication, external policy/news shocks and any board absence remain risks. Nine-member assumption follows question and observed roster; official handling of absence/tie is not separately specified.

Sources: [RBA 2026 minutes](https://www.rba.gov.au/monetary-policy/rba-board-minutes/2026/), [29 September minutes](https://www.rba.gov.au/monetary-policy/rba-board-minutes/2026/2026-09-29.html), [ABS September CPI](https://www.abs.gov.au/statistics/economy/price-indexes-and-inflation/consumer-price-index-australia/sep-2026), [rate-pricing comparison](https://rateprobability.com/rba) and [Forex.com commentary](https://www.forex.com/en/news-and-analysis/rba-rate-hike-bets-surge-as-australian-inflation-heats-up/?amp=true). The rate-pricing sources describe policy expectations, not a forecast of the vote count.

Cutoff 20:49:08UTC October 28. 

### Current calculations and reproduction

The model files retain the central and sensitivity laws, assumptions and candidate scores. Scoring uses inclusive Decimal boundaries and exclusive bullseye, partial-only and miss categories. The proposed confidence is partial-or-better probability rounded half-up to a whole percentage point.

The saved numerical scores are in [model_output.json](model_output.json). These checks establish repeatability, not calibration. Tail bucket representative values are not treated as identified moments. Earlier versions remain available for comparison; the version-specific changes are described in this question’s research.

### Q05 critical review: policy evidence, vote priors and answer 9 versus 8

**Central proposal remains 9 votes**, with conditional B/P/M = 48.22% / 21.85% / 29.93%, separate void 0.5%. Unconditional B/P/M/void =47.9789% /21.74075% /29.78035% /0.5%, proposed confidence 70. Expected gross under pessimistic zero return for void remains 2168.428375 per 1000 stake. New evidence improves the argument's source quality; it does not identify a calibrated vote-count law.

### Primary policy evidence acquired

Governor Bullock's October 28 Senate opening statement says domestic capacity pressures persist, the labour market is judged a little tighter than previously thought despite unemployment rising more than expected, and several upside inflation risks have materialised. Inflation will probably be higher than the August base case. She also notes policy lags, subdued household spending and weaker housing, with the next Board meeting explicitly considering whether tightening to date is sufficient. This supports a hike while preserving a meaningful hold case.

Crucial timing: the opening statement was scheduled **11:15 AEDT**, before ABS's **11:30 AEDT** CPI release. It is **not the Governor's reaction to the published CPI**. Her capacity reassessment is an additional primary signal, but its effect is already reflected in the same-day pricing/NAB reaction; do not count each retelling as independent evidence.

Hauser's October 21 transcript likewise describes materially worse inflation, global oil/AI and domestic supply constraints, while acknowledging weaker labour/housing and hard choices under the dual mandate. Iain Ross's September 22 speech argues that no wage-price spiral is evident and that present labour institutions differ from the 1970s. That supplies a reason for varied policy judgments, not knowledge of how Ross or any unnamed member voted. Votes remain anonymous.

ABS's primary CPI media release confirms headline September 4.3% YoY, monthly fuel+9.4%, and quarterly headline 1.3% / quarterly trimmed mean(pre-October 2025 basis)1.0%. The primary monthly trimmed-mean figure is 3.6% YoY; quarterly trimmed 3.7% YoY is a different collection basis, not a conflicting monthly number.

NAB's directly acquired October 28 research explains its switch to a November 25 bp hike. Its finer analysis says monthly trimmed mean 0.26%, quarterly 1.00% and 3.66% YoY; most marginal headline strength came from volatile fuel, travel and fruit. New dwelling prices were flat, market services 0.15% monthly and market goods 0.12%, so the September marginal month did not add the same persistent-component alarm implied by headline 0.8%. In contrast, it estimated 59% of the basket rising faster than 3.5% annualised over three months and highlighted the Governor's capacity reassessment. Both sides matter: headline surprise alone is an inadequate dissent forecast.

Sources for the policy review: [Bullock’s 28 October statement](https://www.rba.gov.au/speeches/2026/sp-gov-2026-10-28.html), [Hauser’s 21 October speech](https://www.rba.gov.au/speeches/2026/sp-dg-2026-10-21.html), [Ross’s 22 September speech](https://www.rba.gov.au/speeches/2026/sp-mpb-2026-09-22.html), [ABS CPI media release](https://www.abs.gov.au/media-centre/media-releases/cpi-rose-43-year-september-2026), [NAB’s 28 October analysis](https://www.nab.com.au/news/interest-rates/rba-watch--nab-now-expects-the-rba-to-hike-in-november-).

### Does the vote base rate justify the proposed weights?

The complete disclosed-vote sample has 11 meetings: 8 unanimous, one each at 5, 6 and 8 votes. Conditioning reveals why the pooled 8/11 rate is not sufficient: all four 2026 hikes produced 9, 5, 8, 9 votes; the six holds included five 9s and one 6; the single cut was 9. The pooled sample overweights unanimous holds relative to the current likely hike.

The original conditional count weights remain judgments. I added complete empirical sensitivity laws using the same policy-path weights and symmetric Dirichlet 0.1, 0.5 and 1 pseudo-observations per legal count. Unseen +50 bp/other action sizes receive uniform legal counts, making sparse-data uncertainty visible. These priors are not estimated hyperparameters. A separate hierarchy uses Jeffreys Beta(0.5, 0.5)for unanimity, then a Jeffreys Dirichlet over 5–8 conditional on dissent. This exposes sensitivity to whether the prior treats unanimity as one of five categories or as a distinct event; choosing whichever prior has the highest payout would be unjustified.

| Conditional predictive law | Best answer | Gross at 9 per 1000 | Gross(9) minus gross(8) |
|---|---:|---:|---:|
| Original central tree | 9 | 2179.325 | +27.225 |
| Policy-conditioned empirical, alpha 0.1 | 9 | 2267.705 | +338.957 |
| Policy-conditioned empirical, alpha 0.5 | 9 | 1942.982 | +112.650 |
| Policy-conditioned empirical, alpha 1 | 8 | 1733.580 | -34.407 |
| Binary unanimity hierarchical Jeffreys | 9 | 2289.855 | +360.067 |
| Pooled 11 meetings, alpha 0.5 | 9 | 2453.704 | +564.815 |
| High-dissent scenario | 8 | 1295.000 | -527.750 |

Answer 9's central advantage is only 27.225 coins per 1000 stake, or 2.7225% of stake. Algebraically, 9 beats 8 iff **1.25×(p9−p8)>2.25×p7**. The ranking flips under plausible prior/dissent assumptions. Answer 9 remains positive-EV throughout these retained alternatives, but exact-count optimality is uncertain. The pooled empirical law is a benchmark, not a reason to assert high unanimity after conditioning on a contentious hike.

A binary Jeffreys calculation for only 2 unanimoushikes outof 4 gives a very broad 90% posterior parameter interval, approximately 0.165–0.835. That depends on unverified exchangeability and is not an accuracy interval for the central PMF. The main lesson is the lack of evidence to precisely choose p9 or p7. Do not mistake eleven published votes for calibration of a multibranch policy/dissent model.

### Recommendation and reproducibility

Retain 9 under the stipulated maximum-central-EV answer objective, present 8 as a material near-tied alternative, and stress the allocation against high dissent and the empirical prior laws. A large stake can be justified by the stronger payout edge relative to other questions, not by claiming a narrow or well-calibrated vote forecast. The proposed confidence remains unconditional partial-band probability, separate from this reliability criticism.

The expanded laws and their input specifications are retained in the model files below. All 5 legal answers are rescored in the sensitivity comparison above; existing exact Decimal band scoring was used. Fresh-directory source reruns pass every central/stress support, probability and assumption comparison. Any numerical change would require repeating the scoring and allocation. Central probabilities and answer did not change; evidence/stress coverage did. 

Latest complete laws and scoring: model package. Independent source reruns and table reconciliation: review verification. Q05 law is conditional on vote publication; final table separates the 0.5% void branch. Confidence is the unconditional partial-band probability rounded half-up to whole percent; official scoring effect and exact UI increments were not established.

## Saved model results

| Saved version | Proposed answer | Bullseye | Partial only | Miss | Status |
|---|---:|---:|---:|---:|---|
| oct28_2026_v1 | 9 | 48.2% | 21.8% | 29.9% | saved proposal |
| oct28_2026_v2 | 9 | 48.2% | 21.8% | 29.9% | saved proposal |

These are estimates for the saved model proposals. They were not recalculated at my final entry; displayed percentages may not sum to 100% after rounding.

Recorded information cutoffs: oct28_2026_v1: `2026-10-28T20:54:12.809158+00:00`; oct28_2026_v2: `2026-10-28T21:24:59+00:00`.

## Final entry and outcome

| Forecast | Actual | Confidence / 100 | Stake | Net coins | Outcome |
|---:|---:|---:|---:|---:|---|
| 9 | 6 | 70 | 2,500 | -2,500 | miss |

## Files

- [Model inputs](model_inputs.json)
- [Saved model outputs](model_output.json)
- [Model code](model.py)

[Round overview](../../summary.md)

### Source calculations

The source recipe and input files for each version are listed in [model_inputs.json](model_inputs.json). Use the [source runner](../../../../scripts/run_source_model.py) to copy them to a fresh output directory and run the calculation. `model.py` reconstructs and scores the saved law.
