# Q10: First-published Red Book PDF pages

## Question and resolution

On Wednesday, October 28, HM Treasury publishes the main Budget document, known as the "Red Book", alongside the Chancellor's speech. It sets out every policy decision, the costings and the fiscal tables. How many pages will the Autumn Budget 2026 Red Book run to, as published on gov.uk?

Resolves on the total number of pages in the PDF of the main Autumn Budget 2026 document (the HC-numbered Treasury paper, not the OBR forecast or separate annexes) as first published on gov.uk on October 28.

Answer in pages, as a whole number. Bullseye tolerance: ±9; partial tolerance: ±15, in the same units. The partial band includes bullseyes; “partial only” excludes them.

At the displayed 1,000-coin reference stake: 2,500 coins for a bullseye, 1,750 for a partial payout and 0 for a miss. The [saved definition](../../questions.json) records the full wording and accounting qualifications.

## Research and model

I compared Budget document formats and page-count anchors, then integrated editorial and publication-format uncertainty. Discrete geometric kernels retain broad tails. The five selected historical documents and current-versus-first-publication differences do not support precise empirical probabilities.

### Information set and limitations

Confidence, bonuses, payout scaling and gross/profit remain unconfirmed mechanics; arbitrary-stake planning is conditional. Partial-only excludes bullseye. All probabilities are model estimates; source reproducibility does not establish predictive calibration. Monitoring is not scheduled, and missing checks remain explicit gaps.

### Q10 statistical research update —14 October 2026

**Analytical proposal: 163 whole pages**, under the fully marginalized base scenario tree. I used explicit comparator and uncertainty judgments to construct the law. Its probabilities are not empirically calibrated. 

Cutoff/run: 2026-10-14T19:14:38.665158+00:00. Reproducible model, all outcomes and candidate metrics, source provenance. Run locally with Python 3; only this workspace output is written. No network calls in the model.

### New evidence and effect

The Treasury Growth Summit transcript was **published 13 October, delivered 8 October**, and is newly acquired by my research. It distinguishes the Budget, separate Rewiring State White Paper and next year's Spending Review. This is stronger evidence against an integrated 2021-style full departmental review than the original dossier contained. It is not a14 October change in policy. [Official Treasury transcript](https://www.gov.uk/government/speeches/exchequer-secretary-to-the-treasury-speech-at-the-west-midlands-growth-summit)

Resolution Foundation's13 October publication also says the Spending Review is due 2027. I use it as overlapping corroboration, not an independent probability update. Its tax/spending proposals do not predict page count. [Resolution Foundation](https://www.resolutionfoundation.org/press-releases/the-chancellor-must-balance-support-for-struggling-families-at-the-budget-with-the-need-to-rebuild-confidence-in-the-public-finances-as-headroom-halved-to-12-billion/)

No new 14 October official page-count/format announcement was acquired in the bounded search. All five previous PDF measurements and vintage caveats are reused; no current file is falsely called firstpublished.

### Own comparator and uncertainty choices

Modern ordinary Budget templates dominate. Historical compact 86/106-page papers retain 12% weight, guarding return to a shorter format. Conditional on modern format, 4% integrated review remains as residual scope uncertainty; absent that review, 20% expanded narrative, 80% ordinary recent. Their marginal weights before contamination are compact 12%, review 3.52%, expanded 16.896%, ordinary 67.584%.

Ordinary recent template anchors 152/170 with 60/40 weights favouring the latest 2025 layout. Compact anchors 86/106 with 35/65. Expanded narrative anchors 170/202 with 70/30. Review anchor 202. These are comparator judgments, not estimated annual frequencies. Only five selected present-version files exist, and 2021 includes a combined review.

The first-Chancellor **status is known**, while its editorial effect is uncertain: ordinary/compact branches marginalize 45% chance of+6 pages and 55% noincrement. Expanded/review branches already represent larger narrative scope, so that increment is not counted twice. Every branch is integrated; the calculation does not select just the most probable path.

At each anchor, the nonnegative discrete two-sided-geometric kernel has scales 12 ordinary/compact, 18 expanded and 20 combined.12 is a judgment allowing variation of the same order as the 18-page recent difference, **not a fitted residual scale**. A5% structural-contamination component centered 170 withscale 45 guards unexpected changes. Wide/narrow/tail stress alternatives expose those choices.

Publication ambiguity is modeled jointly as offsets−4/−2/0/+2/+7 with weights 10/20/40/25/5%. This guards web/print choices and first/current correction mismatch; it **does not assert those were any historical first publication correction counts**. Historical print-minus-web differences range−2 to+7 and are inconsistent. Alternative ±7 shifts are separate modelstress.

Mathematical support is all nonnegative whole pages, with geometric tails. The machine export explicitly contains every page 0–2000, including every integer 135–185, then normalizes away at most 1.07e-12 omitted probability above 2000 across stresslaws. This numerical omission is documented rather than representing a central 135–185-only distribution. Page 0 has negligible mathematical probability; a physical Red Book cannot be empty.

### Distribution and scoring

Base mean 159.8, median 162, SD33.9 pages. Judgmental 5th/95th quantiles 96/211; these are conditional model quantiles, not validated coverage intervals. Mass below 135:17.2%; 135–185:65.9%; above 185:16.9%.

At 163: bullseye 31.69%, partial-only 17.29%, miss 51.02%. Expected **displayed** payout 1094.85 at reference 1000; variance 1311510 coins². If display is gross, conditional expected profit 94.85; if display is profit onwins, conditional expected profit 584.66. Neither interpretation is confirmed.

Whole answers 0–400 were scored and all 401–2000 checked as tail candidates; the best tailcandidate is inferior under each tested law. Exact integer distance uses locally inclusive 9/15 bands. No stake, confidence, approved forecast, or submitted answer assigned.

| Law | Best answer | PB at 163 | Partial-only at 163 | Miss at 163 | Displayed EV at 163 |
|---|---:|---:|---:|---:|---:|
| base | 163 | 31.7% | 17.3% | 51.0% | 1094.8 |
| compact_heavy | 162 | 22.3% | 12.5% | 65.3% | 774.4 |
| ordinary_recent_heavy | 162 | 36.9% | 20.1% | 43.0% | 1273.4 |
| expanded_review_heavy | 166 | 25.9% | 14.3% | 59.8% | 898.2 |
| wide_kernels | 163 | 24.1% | 13.6% | 62.3% | 840.2 |
| narrow_kernels | 163 | 35.5% | 19.2% | 45.2% | 1224.7 |
| publication_shift_minus 7 | 156 | 29.4% | 16.0% | 54.6% | 1015.0 |
| publication_shift_plus 7 | 170 | 30.1% | 15.3% | 54.6% | 1020.7 |
| latest_2025_heavy | 158 | 32.3% | 17.2% | 50.5% | 1109.0 |
| 2024_template_heavy | 172 | 30.7% | 17.4% | 51.9% | 1071.2 |
| structural_tail_heavy | 163 | 30.3% | 16.6% | 53.2% | 1046.7 |

The base top is 163; 162 and 164 are within roughly 2.4 displayedcoins, so one-page precision has weak practical meaning. Variant best answers span 156–172. At 163, stress EV spans 774.4–1273.4; PB spans 22.3–36.9%. The tested-law maximin-displayed-EV answer is 162; it is an analytical sensitivity statistic, not a robust guarantee over all possible models or an allocation recommendation.

### Remaining limitations

Simultaneous web/print resolver choice, first publication vintage comparator counts, actual siteboundary inclusivity and payout accounting remain unresolved. I selected the comparator and parameter assumptions below. The PMF's largest uncertainty is whether its chosen scales and scope weights are trustworthy; no fitted model or five-file empirical frequency calculation supplies calibration. New official scope/format evidence should change tree weights; official resolver clarification should change offset law.

### Validation and integrity

Actual local model run completed; all 11 laws sum to 1 and have positive page probabilities. Independent integer-classification check reproduces PB/partial at 163 from exported laws. Codehash and run timestamp saved. These are mathematical/implementation checks, **not predictive backtests**. 

### Outcome and allocation review: 21 October 2026

At the reviewed model answer 163, the bullseye estimate was 31.69%; the lowest retained stress estimate was 22.26%. These are uncalibrated model estimates. My final entry and outcome are listed below.

## Saved model results

| Saved version | Proposed answer | Bullseye | Partial only | Miss |
|---|---:|---:|---:|---:|
| oct14_2026_v1 | 163 | 31.7% | 17.3% | 51.0% |

These estimates describe the saved model proposals, not calibrated success rates. Percentages are rounded for display; exact scores remain in [model_output.json](model_output.json).

## Final entry and outcome

| Forecast | Actual | Confidence / 100 | Stake | Net coins | Outcome |
|---:|---:|---:|---:|---:|---|
| 163 | 166 | 32 | 250 | +375 | bullseye |

## Files

- [Model inputs](model_inputs.json)
- [Saved model outputs](model_output.json)
- [Model code](model.py)

[Round overview](../../summary.md)

### Source calculations

The source recipe and input files for each version are listed in [model_inputs.json](model_inputs.json). Use the [source runner](../../../../scripts/run_source_model.py) to copy them to a fresh output directory and run the calculation. `model.py` reconstructs and scores the saved law.
