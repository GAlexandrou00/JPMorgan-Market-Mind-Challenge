# Q08: US corn yield November-minus-October WASDE revision

## Question and resolution

Each month the US Department of Agriculture updates its estimate of the US corn harvest in the WASDE report, and the yield figure can move grain markets sharply. By how much will the USDA change its estimate of the 2026 US corn yield in the November 10 WASDE compared with the October report, in bushels per acre?

Resolves on the US corn yield for the 2026/27 marketing year in the November 10 WASDE minus the figure in the October WASDE, in bushels per acre to one decimal.

Answer in bushels per acre, to 1 decimal place. Bullseye tolerance: ±0.1; partial tolerance: ±0.8, in the same units. The partial band includes bullseyes; “partial only” excludes them.

At the displayed 1,000-coin reference stake: 3,500 coins for a bullseye, 2,250 for a partial payout and 0 for a miss. The [saved definition](../../questions.json) records the full wording and accounting qualifications.

## Research and model

I used a rounded mixture for the yield revision, anchored on the historical scale with a wider tail component. Weather and harvest uncertainty motivated opposing stresses. The central law did not support a positive expected-profit claim.

Latest research proposal after deeper review: **-0.3 bushels_per_acre**, model `oct28_2026_v2`, proposed coins **0**, partial-band confidence **35%**. See the detailed review below. The source inputs and allocation were prepared before lock on 28 October; delivery validation completed after lock on 29 October. These are preserved proposals, not official decisions or entries. Earlier research is preserved below.

### Official target

Enter your prediction to one decimal place; negative if revised down, e.g., -1.5 or 0.8

Bullseye within ±0.1, partial within ±0.8; displayed returns 3,500/2,250/0 at 1,000 reference coins. Confidence: “How confident are you that your forecast lands within ±0.8?”

### Verified evidence

The October WASDE’s US 2026/27 corn yield is 181.2 bushels/acre, up from the September estimate of 178.5. USDA schedules the next WASDE for November 10 at 12:00 Eastern.

### Initial assessment

The known 181.2 baseline must be subtracted from the November level. The previous +2.7 revision shows that large revisions are possible; it does not establish that the next revision has the same direction or size.

### Research and model approach

Use historical October-to-November revisions with vintage control, state-level harvest evidence, weather and survey yield forecasts. Convert a forecast for the November yield to a revision before scoring; retain both signs and tails.

### Definition trap

Yield change, not the yield level, production change or acreage change. Use the October report’s 2026/27 figure as fixed baseline. At one decimal, ±0.1 covers adjacent tenths only under the inclusive-boundary convention.

### Catalysts

Harvest progress/weather before lock and through resolution; pre-WASDE analyst surveys may arrive after lock and cannot be assumed available for the submission model.

### Remaining gaps

- Matched first-vintage historical revisions
- Harvest/state evidence and any pre-lock survey
- October/November correction handling not explicitly stated

### Sources

- <https://www.usda.gov/oce/commodity/wasde/wasde1026.txt>
- <https://www.usda.gov/about-usda/general-information/staff-offices/office-chief-economist/commodity-markets/wasde-report>

### Update history

- 2026-10-23T15:50:15.630464+00:00: Initial read-only intake and first analysis. No PMF/stress-law or numeric decision created.

### Q08 target, evidence and predictive judgment

Official [question definitions](../../questions.json) target: November 10 WASDE US2026/27 corn yield minus the October figure, one decimal bu/acre; release 12:00 EST(17:00 GMT). Inclusive bands±0.1 and±0.8; numeric displayed tiers 3500/2250/0 per 1000. Authority USDA; correction/first-publication handling unspecified. This is a revision, not the yield level.

**Facts.** Archived current USDA October report (official source) shows 181.2 versus September 178.5. Official Oct 26 Crop Progress shows 60% harvested as of Oct 25 versus 66% five-year average, unchanged 56% good/excellent; Iowa 47% versus 67%, Illinois 74% versus 73%. October Iowa State extension and Arkansas extension explain the October 2.7 increase and delayed/wet harvest; these are context, not independent observations of November yield. No current November survey was located. The October pre-report analyst guesses were much lower than 181.2; those are stale forecasts for an already-known release, never relabeled as November consensus.

**Historical anchors.** the cited historical report, the cited historical report, the cited historical report are original November WASDE PDFs showing both October and November crop-year columns. the cited historical report and the cited historical report are USDA November Feed Outlook narratives giving both month levels, a close official-source proxy with residual first-vintage caveat. Frozen revisions: 2018 -1.8; 2020 -2.6; 2022 +0.4; 2023 +1.9; 2024 -0.7. Mean-0.56, sample SD1.78. These 5 nonconsecutive accessible years are **selection-limited scale anchors**, not a representative frequency estimate or valid calibration set. Original legacy USDA URLs returned 404; all failed attempts retained in download log.

**Judgment and law.** Central 85% rounded Normal(-0.25, 1.7) plus 15% Normal(-0.25, 3.4). Scale 1.7 is close to observed 1.78; doubled tail-scale weight 15% is an explicit model-risk judgment for sparse selected history and incomplete harvest. Weak negative center reflects some wet/delay downside, not a mechanical reversal of October's surprise. Further western-state yield strength argues against a large downward shift. Broadening was chosen before scoring. Stress laws: neutral N(0, 1.8); wet-downside 85% N(-1, 2.2)+15% N(-1, 4.4); upside 85% N(1, 1.7)+15% N(1, 3.4). At central answer, displayed EV879.94 moves to 888.7/659.2/683.6. Stress-optimal answers 0.0/-1.0/+1.0. No attractive positive expected-profit claim under central law; leaving the question unentered remains an option.

**Gaps/catalysts.** Missing complete matched first-vintage history, fresh November survey, farm sampling results and a measured weather-to-national-yield coefficient. Future Nov 2/9 Crop Progress, harvest weather and pre-WASDE surveys can change the law but occur after lock. Futures prices conflate usage, stocks and global supply; no defensible market-implied yield revision law was extracted.

### Current calculations and reproduction

The model files retain the central and sensitivity laws, assumptions and candidate scores. Scoring uses inclusive Decimal boundaries and exclusive bullseye, partial-only and miss categories. The proposed confidence is partial-or-better probability rounded half-up to a whole percentage point.

The saved numerical scores are in [model_output.json](model_output.json). These checks establish repeatability, not calibration. Tail bucket representative values are not treated as identified moments. Earlier versions remain available for comparison; the version-specific changes are described in this question’s research.

### Deeper funded-question review: 28 October 2026

The deeper evidence work focused on the five funded questions. This question retains the earlier frozen law and answer. The updated optional-participation allocation still proposes zero coins. Its earlier substantive research and full laws remain in force; no new target-specific evidence refresh is claimed in this follow-up.

## Saved model results

| Saved version | Proposed answer | Bullseye | Partial only | Miss | Status |
|---|---:|---:|---:|---:|---|
| oct28_2026_v1 | -0.3 | 6.5% | 29.0% | 64.5% | saved proposal |
| oct28_2026_v2 | -0.3 | 6.5% | 29.0% | 64.5% | saved proposal |

These are estimates for the saved model proposals. They were not recalculated at my final entry; displayed percentages may not sum to 100% after rounding.

Recorded information cutoffs: oct28_2026_v1: `2026-10-28T20:56:02.987337+00:00`; oct28_2026_v2: `2026-10-28T20:53:00+00:00`.

## Final entry and outcome

I did not allocate coins to this question. Its eventual outcome is not present in the retained result evidence.

## Files

- [Model inputs](model_inputs.json)
- [Saved model outputs](model_output.json)
- [Model code](model.py)

[Round overview](../../summary.md)

### Source calculations

The source recipe and input files for each version are listed in [model_inputs.json](model_inputs.json). Use the [source runner](../../../../scripts/run_source_model.py) to copy them to a fresh output directory and run the calculation. `model.py` reconstructs and scores the saved law.
