# Q09: UNFCCC NDC submitting Parties

## Question and resolution

Under the Paris Agreement, every country is asked to submit a national climate plan, known as a Nationally Determined Contribution (NDC), to the UN. COP31 runs in Antalya, Türkiye, until Friday, November 20. How many countries will submit a new or updated NDC to the UN’s NDC Registry between 00:00 CET on Thursday, November 12 and 12:00 CET on Friday, November 20?

Resolves on the number of Parties with an NDC on the UNFCCC NDC Registry showing a submission date between November 12 and November 20, 2026, as recorded by the Amplify ME team at 12:00 CET on November 20. Each Party counts once, however many documents or language versions it submits; the European Union counts as one Party.

Answer in parties, as a whole number. Bullseye tolerance: ±1.2; partial tolerance: ±4, in the same units. The partial band includes bullseyes; “partial only” excludes them.

At the displayed 1,000-coin reference stake: 3,000 coins for a bullseye, 2,000 for a partial payout and 0 for a miss. The [saved definition](../../questions.json) records the full wording and accounting qualifications.

## Research and model

I compared slow, normal and COP-surge submission scenarios, counting distinct eligible Parties. Preparation announcements do not establish an in-window filing commitment. The count law and confidence are judgmental; duplicate documents and translations count only once per Party.

### Research update: 11 November 2026 (afternoon)

This update records the afternoon proposal. My final entry is listed separately below.

**Proposal: 5 Parties; confidence 83/100; 2,500 coins.**

Unique Parties submitting an NDC between 12 November 00:00 CET and 20 November 12:00 CET; registry snapshot at the endpoint. UK window: 11 November 23:00 to 20 November 11:00. Each Party once, EU as one Party, duplicate documents/languages excluded. Bands: bullseye ±1.2, partial-or-better ±4, in the displayed answer's units.

The official registry was viewed through web extraction; a direct HTTP download returned only a 212-byte access-block page and is explicitly not accepted as registry coverage. A dated mirror supplies the working series. Deduplicating Party/date and excluding the official non-Party archives gives five October Parties and six during 1–10 November. The latter are North Macedonia, Argentina, Palestine, Botswana, Egypt and Libya. They are historical predictors, not already-counted results for the future window. Slow, normal and COP-surge scenarios centre on 2, 5 and 10. Country-specific submission intentions have not been comprehensively verified.

**Model and uncertainty.** Official registry/mirror deduplicated Party/date: 5 October and 6 Nov 1-10 submissions, excluding non-Party USA/Yemen. For future 8.5 day COP window use judgment slow/normal/surge count centers 2/5/10, weights 25/60/15%, discrete-Laplace scale 2. Upper 198 is conservative UNFCCC-party universe ceiling, not count of current Paris Parties. No forecast fitted from one conference; all 0..198 mass retained. EU once, translations deduplicated. Parties that have already filed may update again but past filings not counted as target outcomes.

The fitted parameters and law are retained in the model inputs. Mixture weights and uncertainty scales are judgments informed by the historical statistics; they do not establish predictive calibration. Quantiles 5% / 50% / 95%: 1.00 / 5.00 / 11.00 in the target unit. These are model intervals.

At the proposed answer: bullseye 39.7%; partial only 43.5%; miss 16.7%. Expected net return per 1,000 staked coins under conditional gross/proportional payouts: 1,062.28. The searched answer set runs from 0 to 198 in increments of 1. The retained law and answer-search domain both span 0–198.

Structural alternatives are rescored at the **same proposed answer**, not their own best answers:

| Alternative | Bullseye | Partial or better | Expected net / 1,000 |
|---|---:|---:|---:|
| cop_surge | 9.9% | 40.3% | -96.18 |
| slow | 20.7% | 88.2% | 970.84 |

**Planned checks before submission:** Recheck the official registry, eligible Party status and credible country announcements. At 23:00 UK the observation window begins; an actual in-window submission before lock must be counted separately from prior history.

Sources:

- [UNFCCC NDC Registry](https://unfccc.int/NDCREG)
- [Open Climate Data NDC mirror](https://raw.githubusercontent.com/openclimatedata/ndcs/master/data/ndcs.csv)

A material change to the evidence required revisiting the distribution, answer scoring and allocation.

The round’s saved allocation scenarios are in [allocation.json](../../allocation.json).

### Follow-up: country pipeline and pasted-analysis audit, 11 November

Country-specific evidence and claim audit. Senegal, Laos, Uganda and Vietnam have concrete NDC preparation signals, but no exact-window filing commitment was established. The pasted claim of zero COP30 in-conference submissions is false. Its proposed timing odds and confidence settings have no supplied numerical justification. The afternoon numerical proposal remains frozen historical research and is under review; no answer, confidence, stake or official entry was changed.

## Saved model results

| Saved version | Proposed answer | Bullseye | Partial only | Miss | Status |
|---|---:|---:|---:|---:|---|
| afternoon | 5 | 39.7% | 43.5% | 16.7% | saved proposal |

These are estimates for the saved model proposals. They were not recalculated at my final entry; displayed percentages may not sum to 100% after rounding.

Recorded information cutoffs: afternoon: `2026-11-11T12:34:10.411103+00:00`.

The saved calculation is conditional on a valid resolution; an unconditional void probability was not estimated.

## Final entry and outcome

| Forecast | Actual | Confidence / 100 | Stake | Net coins | Outcome |
|---:|---:|---:|---:|---:|---|
| 4 | 3 | 83 | 2,500 | +5,000 | bullseye |

The saved afternoon proposal was 5; 2,500 coins. The table records my final entry separately from that proposal.

## Files

- [Model inputs](model_inputs.json)
- [Saved model outputs](model_output.json)
- [Model code](model.py)

[Round overview](../../summary.md)
