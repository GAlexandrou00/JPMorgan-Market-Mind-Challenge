# Q10: Alphabet whole-call standalone AI count

## Question and resolution

Alphabet, Google’s parent company, reports third-quarter results on Wednesday, October 28, followed by a conference call with analysts. How many times will “AI” appear in the official transcript of that call, including both prepared remarks and the question-and-answer session?

Resolves on the official earnings call transcript published by Alphabet for its Q3 2026 results call of October 28. The result is the number of occurrences of “AI” as a standalone term, case-insensitive, including within compound names and phrases, across the whole transcript.

Answer in occurrences, as a whole number. Bullseye tolerance: ±2; partial tolerance: ±15, in the same units. The partial band includes bullseyes; “partial only” excludes them.

At the displayed 1,000-coin reference stake: 3,500 coins for a bullseye, 2,250 for a partial payout and 0 for a miss. The [saved definition](../../questions.json) records the full wording and accounting qualifications.

## Research and model

I used recent transcript counts with kernel smoothing and unchanged, increased and reduced emphasis scenarios. Counts are measured, while the emphasis weights are judgments. Older-call and wider-uncertainty alternatives test the sensitivity.

### Exact target and settlement

Input: Enter your prediction as a whole number, e.g., 85 Unit: **occurrences**. See the [question definitions](../../questions.json).

Bullseye ±2; partial ±15, inclusive under the working scoring implementation. At 1000 coins: bullseye 3500, partial 2250, miss 0 displayed coins. Scaling/gross-return planning is conditional on earlier observed settlements; Round 3 preview sliders were not changed. I assigned no value to unspecified bonuses. How confident are you that your forecast lands within ±15? I did not model any separate confidence-scoring bonus.

### Facts and current evidence

Full official transcript counts using a case-insensitive standalone AI token are 2024 Q3=70, 2025 Q2=88, 2025 Q4=94, 2026 Q1=93 and 2026 Q2=81. The most recent three are consecutive; the older calls provide level context only. Prepared remarks and Q&A are both included. Gemini and the words artificial intelligence are not counted unless the actual token AI appears.

### Model, scenario averaging and base rate

A kernel-smoothed empirical law over recent counts uses 60% unchanged emphasis, 25%+10 tokens and 15%−10 tokens, with bandwidth 5. Older-call inclusion, broader uncertainty and±12 emphasis shifts generate complete alternative laws. Counts are measured; emphasis probabilities and smoothing are judgments. The integer-grid best bullseye region is 92; the payout-focused answer 91 is a near neighbor.

The numerical scenarios, outcome masses and assumptions are retained in [model_inputs.json](model_inputs.json) and [model_output.json](model_output.json). All paths are averaged; a most-likely-path selection is not used. Tail handling, support and normalization are preserved in the recipe. Scenario probabilities are not presented as measured chances that the entire model is wrong.

### Proposal and answer comparison

**Answer 92; confidence 87/100; proposed coins 250.** Central bullseye 20.18%; partial-only 67.31%; miss 12.51%. Outside bullseye 79.82%. Confidence maps to rounded partial-or-better 87.49%, because that is the displayed event, not proprietary ex-post accuracy.

Best central bullseye answer 93; return-focused answer 91. Final choice uses a stress-floor tie break only within 0.25 percentage point of the best bullseye candidate. The declared grid is[40,150, 1] with 111 candidates, fully scored. This is best among evaluated candidates, not a global-domain proof. Candidate scores are retained in the [model outputs](model_output.json). Outcome moments and reference payout variance are retained in analysis; approximate tail bucketing is disclosed.

Across the central and declared stress laws at this answer: bullseye 8.8–20.2%; partial-only 48.8–67.3%; miss 12.5–42.4%. Stress ranges are sensitivity bounds, not confidence intervals. Expected displayed return at 1000 is 2220.68; expected gross-assumption net 1220.68. The portfolio comparison is in the [round allocation](../../allocation.json).

### Arguments against, gaps and reliability

A±2-token bullseye is hard to hit despite 87% estimated partial coverage. Transcript provider, hyphen handling, an AI-heavy analyst Q&A and changes in product names can move counts. The regex includes AI-powered and AI Mode, excludes Open AI; the exact official full transcript is preferred over media summaries. Five calls cannot establish out-of-sample calibration.

Source assessment: PRIMARY official transcript text and reproducible counts; very small sample and strong judgmental forward-content risk. Five actual whole-transcript counts; only three consecutive recent calls. No credible historical out-of-sample count calibration; full call differs from CEO blog excerpt. Reproduction establishes numerical agreement only, not predictive calibration. 

### Catalysts and substantive update history

Alphabet Q3 call October 28 at 16:30 EDT; transcript typically follows a day or two later. The transcript’s whole-call scope is the central settlement convention.

21 October initial packagev 1: complete first research and scenario/candidate review. Final 21 October sweep: no acquired evidence justified a numerical version change; relevant inaccessible or stale sources remain coverage limitations, not a successful all-clear.

### Sources

- [https://s206.q4cdn.com/479360582/files/doc_events/2026/Jul/22/2026_Q2_Earnings_Transcript.pdf](https://s206.q4cdn.com/479360582/files/doc_events/2026/Jul/22/2026_Q2_Earnings_Transcript.pdf)
- [https://s206.q4cdn.com/479360582/files/doc_events/2026/Apr/29/2026_Q1_Earnings_Transcript.pdf](https://s206.q4cdn.com/479360582/files/doc_events/2026/Apr/29/2026_Q1_Earnings_Transcript.pdf)
- [https://s206.q4cdn.com/479360582/files/doc_events/2026/Feb/04/2025_Q4_Earnings_Transcript.pdf](https://s206.q4cdn.com/479360582/files/doc_events/2026/Feb/04/2025_Q4_Earnings_Transcript.pdf)

The numerical inputs are retained with each model version. Public source URLs may change.

## Saved model results

| Saved version | Proposed answer | Bullseye | Partial only | Miss | Status |
|---|---:|---:|---:|---:|---|
| oct21_2026_v1 | 92 | 20.2% | 67.3% | 12.5% | saved proposal |

These are estimates for the saved model proposals. They were not recalculated at my final entry; displayed percentages may not sum to 100% after rounding.

## Final entry and outcome

| Forecast | Actual | Confidence / 100 | Stake | Net coins | Outcome |
|---:|---:|---:|---:|---:|---|
| 92 | 73 | 87 | 250 | -250 | miss |

## Files

- [Model inputs](model_inputs.json)
- [Saved model outputs](model_output.json)
- [Model code](model.py)

[Round overview](../../summary.md)

### Source calculations

The source recipe and input files for each version are listed in [model_inputs.json](model_inputs.json). Use the [source runner](../../../../scripts/run_source_model.py) to copy them to a fresh output directory and run the calculation. `model.py` reconstructs and scores the saved law.
