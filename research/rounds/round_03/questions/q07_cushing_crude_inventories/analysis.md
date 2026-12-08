# Q07: Cushing crude inventories week ending October 23

## Question and resolution

Every Wednesday the US Energy Information Administration reports how much crude oil is in storage at Cushing, Oklahoma, the delivery point for the WTI futures contract. What will Cushing crude inventories be for the week ending October 23, as published on Wednesday, October 28, in millions of barrels?

Resolves on the Cushing, Oklahoma crude oil stocks figure (excluding the Strategic Petroleum Reserve) for the week ending October 23, as published in the EIA’s Weekly Petroleum Status Report on October 28, in millions of barrels to one decimal.

Answer in millions of barrels, to 1 decimal place. Bullseye tolerance: ±0.9; partial tolerance: ±1.5, in the same units. The partial band includes bullseyes; “partial only” excludes them.

At the displayed 1,000-coin reference stake: 2,500 coins for a bullseye, 1,750 for a partial payout and 0 for a miss. The [saved definition](../../questions.json) records the full wording and accounting qualifications.

## Research and model

I compared recent natural-gas inventory changes with changes following a prior build. The empirical mixture showed only a modest chronological improvement over persistence and retained positive bias. Reversal and wider-build alternatives remain material.

### Exact target and settlement

Input: Enter your prediction in millions of barrels to one decimal place, e.g., 24.6 Unit: **millions_of_barrels**. See the [question definitions](../../questions.json).

Bullseye ±0.9; partial ±1.5, inclusive under the working scoring implementation. At 1000 coins: bullseye 2500, partial 1750, miss 0 displayed coins. Scaling/gross-return planning is conditional on earlier observed settlements; Round 3 preview sliders were not changed. I assigned no value to unspecified bonuses. How confident are you that your forecast lands within ±1.5? I did not model any separate confidence-scoring bonus.

### Facts and current evidence

Today’s EIA release reports Cushing 27.594m barrels for the week ending October 16, up 0.987m after the prior 1.862m build. The target is next week’s reported stock level for October 23, not the change. The fresh level is included in the frozen model; a stale prior-week level would materially miscenter it.

### Model, scenario averaging and base rate

616 weekly levels since 2015 are preserved. A208-change recent window and 103 observations following a prior build form an equal-weight mixture around the latest level. Kernel bandwidth 0.344m smooths the empirical changes. Across 406 chronological folds, conditional median MAE 1.077m versus persistence 1.109m is only a modest improvement; positive bias 0.327m remains. Recent-only, persistence, reversal and wider continuing-build full laws test the conclusion.

The numerical scenarios, outcome masses and assumptions are retained in [model_inputs.json](model_inputs.json) and [model_output.json](model_output.json). All paths are averaged; a most-likely-path selection is not used. Tail handling, support and normalization are preserved in the recipe. Scenario probabilities are not presented as measured chances that the entire model is wrong.

### Proposal and answer comparison

**Answer 27.7; confidence 80/100; proposed coins 2500.** Central bullseye 56.62%; partial-only 23.15%; miss 20.23%. Outside bullseye 43.38%. Confidence maps to rounded partial-or-better 79.77%, because that is the displayed event, not proprietary ex-post accuracy.

Best central bullseye answer 27.7; return-focused answer 27.8. Final choice uses a stress-floor tie break only within 0.25 percentage point of the best bullseye candidate. The declared grid is[20, 36, 0.1] with 161 candidates, fully scored. This is best among evaluated candidates, not a global-domain proof. Candidate scores are retained in the [model outputs](model_output.json). Outcome moments and reference payout variance are retained in analysis; approximate tail bucketing is disclosed.

Across the central and declared stress laws at this answer: bullseye 42.4–59.2%; partial-only 21.7–24.2%; miss 17.6–35.4%. Stress ranges are sensitivity bounds, not confidence intervals. Expected displayed return at 1000 is 1820.62; expected gross-assumption net 820.62. The portfolio comparison is in the [round allocation](../../allocation.json).

Additional retrospective probability check: 198 eligible one-week origins following a positive weekly change predicted mean bullseye probability 49.95%, with 55.05% realized bullseyes (Brier 0.24886). Mean partial-or-better 72.23% versus 82.83% realized (Brier 0.15420). This is a descriptive current-history check with serial dependence and no immutable release vintages, not proof that today’s56.6% estimate is calibrated. No probabilities were fitted or rescaled using those outcomes. All folds.

### Arguments against, gaps and reliability

The central 56.6% bullseye probability drops to 42.4% in the weakest modeled case. Builds do not guarantee another build. Pipeline/refinery flows, operational constraints and releases have fat tails. This is the strongest current bullseye opportunity but cannot be called sure.

Source assessment: PRIMARY EIA level/history; long chronological evaluation; modest conditional skill, unarchived historical vintages. Current EIA history; weekly publication lag respected by one-step target construction, but historical release vintages not recovered. Momentum mixture equal-weight judgment, not fitted calibration. Reproduction establishes numerical agreement only, not predictive calibration. 

### Catalysts and substantive update history

Week ending October 23, EIA WPSR October 28 at 10:30 EDT. API reports and operational flow news after lock are context, not the official resolution source.

21 October initial packagev 1: complete first research and scenario/candidate review. Final 21 October sweep: no acquired evidence justified a numerical version change; relevant inaccessible or stale sources remain coverage limitations, not a successful all-clear.

### Sources

- [https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?f=W&n=PET&s=W_EPC0_SAX_YCUOK_MBBL](https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?f=W&n=PET&s=W_EPC0_SAX_YCUOK_MBBL)
- [https://ir.eia.gov/wpsr/overview.pdf](https://ir.eia.gov/wpsr/overview.pdf)

The numerical inputs are retained with each model version. Public source URLs may change.

## Saved model results

| Saved version | Proposed answer | Bullseye | Partial only | Miss | Status |
|---|---:|---:|---:|---:|---|
| oct21_2026_v1 | 27.7 | 56.6% | 23.1% | 20.2% | saved proposal |

These are estimates for the saved model proposals. They were not recalculated at my final entry; displayed percentages may not sum to 100% after rounding.

## Final entry and outcome

| Forecast | Actual | Confidence / 100 | Stake | Net coins | Outcome |
|---:|---:|---:|---:|---:|---|
| 27.7 | 27 | 80 | 2,500 | +3,750 | bullseye |

## Files

- [Model inputs](model_inputs.json)
- [Saved model outputs](model_output.json)
- [Model code](model.py)

[Round overview](../../summary.md)

### Source calculations

The source recipe and input files for each version are listed in [model_inputs.json](model_inputs.json). Use the [source runner](../../../../scripts/run_source_model.py) to copy them to a fresh output directory and run the calculation. `model.py` reconstructs and scores the saved law.
