# Q03: OBR fiscal-mandate headroom

## Question and resolution

On Wednesday, October 28, the Chancellor delivers the Autumn Budget and the Office for Budget Responsibility publishes its forecast alongside it. The OBR states how much "headroom" the Chancellor has: the margin by which the government is forecast to meet its main fiscal rule in the target year. What will the OBR report as the headroom against the fiscal mandate, in £ billions?

Resolves on the headroom against the fiscal mandate in the target year as stated in the OBR's Economic and Fiscal Outlook published October 28, in £ billions to one decimal place.

Answer in gbp billions, to 1 decimal place. Bullseye tolerance: ±.7; partial tolerance: ±5, in the same units. The partial band includes bullseyes; “partial only” excludes them.

At the displayed 1,000-coin reference stake: 3,500 coins for a bullseye, 2,250 for a partial payout and 0 for a miss. The [saved definition](../../questions.json) records the full wording and accounting qualifications.

## Research and model

I linked fiscal headroom scenarios to conditional policy responses, so the policy reaction depends on the macro outcome. Triangular residuals and a broad tail component retain uncertainty around scoring and late policy decisions. The policy weights are explicit judgments.

### Information set and limitations

Confidence, bonuses, payout scaling and gross/profit remain unconfirmed mechanics; arbitrary-stake planning is conditional. Partial-only excludes bullseye. All probabilities are model estimates; source reproducibility does not establish predictive calibration. Monitoring is not scheduled, and missing checks remain explicit gaps.

### Q03: October 14 conditional statistical model

Research cutoff **October 14, 2026, 18:31 UTC / 19:31 BST**. Official target, historical facts and source assessments are reused from the October 13 dossier. Only October 13–14 news was searched for new evidence. The model uses explicit judgmental assumptions, with the limitations set out below.

**Analytical proposal: £17.0 bn**, with a closely competing more conservative cross-model answer **£18.4 bn**. Under the declared base judgment distribution, £17.0 has approximately **10% bullseye, 46% partial-only and 44% miss**, and **1,392 expected displayed coins at the reference 1,000 stake**. These are model probabilities, explicitly **not empirically calibrated**. The expected displayed amount is not verified net profit. No stake/confidence is proposed.

### New evidence and how it changes the view

The [Mizuho October 14 Budget preview](https://www.mizuhogroup.com/emea-news/autumn-budget-preview---whats-in-the-red-box), by its multi-asset/FICC strategists, estimates current headroom nearer £12 bn and argues that a credible post-Budget buffer might be nearer £15 bn. The article expects respect for existing rules, relatively restrained near-term commitments and use of reprioritisation/tax measures/capital-spending flexibility. This is a conditional strategist view, not an official OBR forecast or survey consensus. It describes the earlier £23.6 bn as FY25/26 headroom, an inaccurate target-period label, and does not provide a reproducible complete bridge. Direct web opening failed; the detailed indexed text was retrieved through focused search. I discount its precision and cannot establish its intraday publication time.

This is genuinely new relative to yesterday's source packet. October 13 retellings of the IFS spending-pressure assessment are duplicate evidence and receive no independent numeric weight. The earlier IFS pre-measures scenarios remain relevant; £20 bn must not become the final post-policy forecast automatically. The model now represents disagreement between lower pre-policy room and the IFS middle/upside cases, plus a conditional policy response aimed at a credible buffer. Removing the new lower-buffer interpretation moves the model-optimal answer to £20.3 bn, so this source/model choice is material and visible.

### Exact target and assumptions

Working estimand: the **post-measures current-budget headroom in 2029–30** printed in the October 28 EFO, rounded to one decimal. The exact fiscal year and pre/post-measures precedence remain unconfirmed in the official packet; research interpretation is not an official-definition edit. Negative input permissions, revision precedence, bonus condition, actual lock and winning gross/profit accounting were not established.

Model scoring assumes inclusive absolute-error bands ±0.7 and ±5, with bullseye first, and displayed reference amounts 3,500/2,250/0. All outcomes and candidate answers are integer tenths internally, avoiding binary floating-point errors in band boundaries. Only probability arithmetic uses floats.

### Reproducible conditional model

The source recipe uses the standard library. The source runner listed below regenerates its calculation outputs in a separate directory. This actual run generated a finite one-decimal physical PMF and scored **every answer from −25.0 to 85.0 in 0.1 steps**, covering all modeled/stressed outcomes plus tolerance margins. Normal distributions, fabricated regressions and invented backtest metrics are not used.

1. **Pre-policy macro regime:** triangular discrete components centred on £12 bn, £20 bn and £32 bn, with halfwidths £7 bn, £6 bn and £10 bn; weights 30%, 50%, 20%. The centres represent source disagreement and a softened high-earnings branch. Their widths and weights are researcher judgments. They are not external confidence intervals or measured frequencies.
2. **Conditional policy tree:** four reactions, with probabilities differing across low/middle/high macro regimes:

| Reaction | Low macro | Middle macro | High macro | Final centre given pre-policy B |
|---|---:|---:|---:|---|
| Limited new net policy | 15% | 25% | 20% | B−2 |
| Move toward credible £15 bn buffer | 45% | 35% | 25% | 0.35B+0.65×15 |
| Restore inherited buffer | 25% | 20% | 20% | max(B, 23.6) |
| Spend some available room | 15% | 20% | 35% | B−min(10, 0.35×max(0, B)) |

The credible-buffer reaction consolidates when B is low and uses some room when B is high. The restoration reaction adds net policy when needed, while the spending reaction uses more room when macro headroom is larger. This represents **policy dependence on macro conditions**; multiplying independently selected unconditional policy and macro probabilities would be wrong. Conditional branch weights legitimately multiply along this specified tree.

3. **Within-branch judgment uncertainty:** triangular ±£4 bn additive residual, intended to represent OBR scoring, partial implementation, policy composition and late evidence. Its conditional independence is a simplifying assumption, not an established fact. The triangular shape provides smooth nearby support instead of placing excessive mass on round numbers. It is not fitted to historical errors.
4. **Broad out-of-model tail:** 5% uniform mass on final outcomes −£10 bn to £60 bn, including downside mandate/uncosted-policy risk. These are subjective stress supports, not impossible-outside bounds. The heavy-tail variant uses 15% on −£20 bn to £80 bn and wider ±£7 bn branch residuals.

These choices own the judgments requested by the participant and expose them for criticism. Historical March 2025 policy restoration motivates inclusion of a restoration branch, but one event cannot estimate its likelihood. The limited-change −2 bn and spending fractions are explicit sensitivities, not claimed official costings. Retaining high and low tails prevents the £15 bn buffer story from excluding other fiscal decisions.

### Distribution and contest results

Base PMF mean **£18.7 bn**, median **£17.6 bn**; model central 80% region **£10.7–26.8 bn** and central 90% **£8.1–32.3 bn**. These coverage levels describe the constructed PMF, not validated real-world coverage. Probability below zero is approximately 0.7%, mainly the declared tail overlay. The payout-best answer differs from the mean because the density and wide partial band matter.

| Analytical answer | Bullseye | Partial-only | Miss | Expected displayed coins | Core-stress expected-coins range |
|---|---:|---:|---:|---:|---:|
| 15.0 | 10.6% | 43.2% | 46.3% | 1,341 | 614–1,637 |
| 16.0 | 10.7% | 44.6% | 44.7% | 1,379 | 668–1,625 |
| **17.0** | **10.0%** | **46.3%** | **43.7%** | **1,392** | **767–1,568** |
| 18.0 | 8.6% | 48.0% | 43.4% | 1,380 | 914–1,469 |
| **18.4** | **7.9%** | **48.6%** | **43.5%** | **1,370** | **983–1,487** |
| 19.0 | 6.9% | 49.1% | 43.9% | 1,348 | 930–1,533 |
| 20.0 | 6.2% | 47.5% | 46.3% | 1,285 | 844–1,572 |
| 23.6 | 7.8% | 28.9% | 63.2% | 925 | 610–1,506 |

At £17.0, payout variance is **1,632,448 coins²** (standard deviation about 1,278 coins) under the base law. Across all declared variants, bullseye is approximately **4–11%**, partial-only **28–52%**, miss **37–68%**, displayed expected coins **767–1,568**. Those extrema do not all occur in the same variant and are **model disagreement, not statistical confidence intervals**.

£18.4 maximizes the minimum expected displayed reward across the seven core method variants: lowest expected reward about 983 coins. Its base reward cost relative to £17.0 is only about 21 coins. I report both because the source/conditional-policy uncertainty is larger than that difference. My initial proposal remains **17.0** for the specified base evidence weighting; **18.4** is attractive if the participant prioritizes resilience to buffer-restoration scenarios. Neither is a round allocation instruction.

### If prioritizing bullseye over total displayed reward

The base-law bullseye-only best answer is **£15.7 bn**: approximately **10.8% bullseye**, compared with **10.0% at 17.0**. This small difference is dominated by policy-model uncertainty. It increases exposure to the restoration branch; its base payout advantage is lower than 17.0. My own recommendation is **17.0** when assessing bullseye and partial payout together; if the participant explicitly prioritizes bullseye rather than total reward, **15.7** is the analytical alternative. Neither has a high bullseye probability, so precision should not be confused with certainty. I have supplied the policy assumptions rather than asking the participant to invent the model.

### Sensitivity results and limitations

| Variant | Its own best answer | Expected displayed coins at proposed 17.0 | Miss at 17.0 |
|---|---:|---:|---:|
| Base | 17.0 | 1,392 | 44% |
| Remove new lower-buffer interpretation | 20.3 | 1,340 | 45% |
| More weight on lower-room/£15 bn response | 15.2 | 1,568 | 37% |
| Restoration reaction dominates | 23.2 | 767 | 68% |
| Spending reaction dominates | 12.8 | 1,115 | 54% |
| More high-macro weight | 19.0 | 1,304 | 47% |
| Wider judgment/heavier tails | 17.2 | 1,202 | 51% |
| Pre-measures interpretation | 18.8 | 1,236 | 49% |
| Later target-year proxy +£6 bn | 23.0 | 883 | 63% |

The target-year shift is a coarse definition-risk test, **not an independently forecast later-year fiscal balance**. Pre-measures and later-year variants are excluded from the core robust criterion because they stress the estimand itself, not merely the forecasting method. Their full outputs remain preserved. Alternatives change weights and substantive reaction functions, not only a cosmetic error bar.

Statistical validation here means PMF normalization, nonnegative weights, exhaustive scoring and exact integer band classification. It does **not** establish empirical predictive accuracy. No comparable vintage-error panel or fresh complete market/ready-reckoner bridge was acquired. The finite PMF is useful for transparent sensitivity and consistent scoring, with low reliability for precise bullseye probabilities. The main unresolved judgment is which fiscal-policy reaction the government will select; model complexity does not resolve that uncertainty.

### Next evidence and integrity

Before actual lock, a verified statement about an intended buffer, targeted net policy costings, or source correction to the Mizuho bridge would materially change the conditional tree. Repeated media coverage of IFS is not a fresh independent observation. October 28 EFO resolves the question; later evidence cannot become a locked submission update.

### Outcome and allocation review: 21 October 2026

At the reviewed model answer 17.0, the bullseye estimate was 10.01%; the lowest retained stress estimate was 4.00%. These are uncalibrated model estimates. My final entry and outcome are listed below.

## Saved model results

| Saved version | Proposed answer | Bullseye | Partial only | Miss |
|---|---:|---:|---:|---:|
| oct14_2026_v1 | 17.0 | 10.0% | 46.3% | 43.7% |

These estimates describe the saved model proposals, not calibrated success rates. Percentages are rounded for display; exact scores remain in [model_output.json](model_output.json).

## Final entry and outcome

| Forecast | Actual | Confidence / 100 | Stake | Net coins | Outcome |
|---:|---:|---:|---:|---:|---|
| 17 | 15 | 10 | 250 | +313 | partial only |

## Files

- [Model inputs](model_inputs.json)
- [Saved model outputs](model_output.json)
- [Model code](model.py)

[Round overview](../../summary.md)

### Source calculations

The source recipe and input files for each version are listed in [model_inputs.json](model_inputs.json). Use the [source runner](../../../../scripts/run_source_model.py) to copy them to a fresh output directory and run the calculation. `model.py` reconstructs and scores the saved law.
