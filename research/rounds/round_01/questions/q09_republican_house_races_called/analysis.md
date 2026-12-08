# Q09: Republican House races called

## Question and resolution

Americans vote in the midterm elections on Tuesday, November 3 2026, with all 435 House seats contested. Counting continues for days in close districts. How many House races will the Associated Press have called for the Republican Party by 09:00 ET on Wednesday, November 4 2026?

Republican House races called by exactly 09:00 ET on November 4; uncalled races excluded and later calls ignored.

Answer in seats, as a whole number. Bullseye tolerance: ±1; partial tolerance: ±12, in the same units. The partial band includes bullseyes; “partial only” excludes them.

At the displayed 1,000-coin reference stake: 3,500 coins for a bullseye, 2,250 for a partial payout and 0 for a miss. The [saved definition](../../questions.json) records the full wording and accounting qualifications.

## Research and model

I modelled seats called by the specified cutoff, rather than eventual seats won. The discrete law retains uncertainty in election outcomes and call timing. The complete source recipe and sensitivity cases are linked below.

### Historical timing evidence

The saved research supported contemporary 2024 count 198, near-time 2022 count 199, and lacked exact raw archive extraction. I recovered Git snapshots at 13:59:37 UTC and 14:00:37 UTC on 6 November 2024, matching metadata/progress raw files and hashes, plus final AP-derived 435-race outcome data. Before commit 3e875 eaaa 1992 cf 0c71849515d7e649385584 be 7; afterac 5 eac 01149e0d085e47a0f534e58f3732a34c91. [Archive](https://github.com/cuihaoleo/2024-us-election-result-snapshots) reports best-effort minute captures of AP's public national files and acknowledges gaps.

**Important discrepancy:** filtering 435 next-term races, including Louisiana nonpartisan elections and excluding separate special-term TX18/WI8 races, yields 197 GOP/177 Dem in both snapshots. Final called At timestamps reconstruct the same 197 GOP before 14:00. Final outcome 220 GOP/215 Dem matches [AP's eventual report](https://apnews.com/article/8f72b71c047ef1f671658bd3b2a6b54e). Thus 23 eventual GOP wins were not called by cutoff in this archive. A naïve General-only filter gives 193 GOP and misses Louisiana; adding same-day specials incorrectly changes the total. Archived 197 conflicts with contemporary 198/180; **I do not certify either as an authoritative AP national Won snapshot**. The raw archive is a reproducible timing anchor with a stated discrepancy, not a replacement resolution authority. Keep the earlier 198 finding visible. Historical 2022 remains near-time 199, not exact; 2018/2020 exact snapshots remain unavailable. No four-cycle calibrated timing model is claimed.

The 23 late GOP winners were concentrated in AZ5, CA4, CO3, PA3, WA2 and AK/IA/MI/NE/VA/WI one each. This shows why state reporting and close-race mix matter; it does not establish fitted 2026 state probabilities. Archive's one-cycle completion 197/220=89.55%; contemporary 198 implies 90%. These are reference ratios, not universal q estimates.

### Current neutral primary evidence

[Cook summary](https://www.cookpolitical.com/ratings), updated 25 September: 176 solid R and 29 likely/lean R; 185 solid D and 23 likely/lean D; 22 toss-ups. This supports 205R-favored/208D-favored rather than a final seat distribution. Directpage 403; dated primary search-index extract retained. Older 11 September variants excluded.

[Sabato's29 September update](https://sabatoscrystalball.substack.com/p/will-republicans-wake-up-as-september) reports 202 atleast Leans R, 213 atleast Leans D, 20 toss-ups, following further D-favorable revisions. [Emerson poll](https://emersoncollegepolling.com/september-2026-national-poll-democrats/) fielded 21–22 September, released 24 September, n1000 likelyvoters: generic D53/R42/undecided 5; stated credibility interval±3 points. A national ballot does not map mechanically into district seats.

Two current independent publishers provide additional sensitivity evidence: [Call the Map](https://www.callthemap.com/house)7 October expected R203.1, median 205, 80% range 181–224, majority 20%; [Solid Purple](https://www.solid-purple.com/2026/house) history through 6 October median 203, 80% range 184–220, majority 13%. Their performance claims were not independently audited here. They share underlying national and district evidence with other sources; they are not independent data draws or an established calibrated ensemble.

[Polymarket balance market](https://polymarket.com/event/balance-of-power-2026-midterms) displays 65% Demsweep, 28% Rsenate/Dhouse, 8% Rsweep, 1% Dsenate/Rhouse. Rounded values sum 102%; the GOP-House component is about 9%, or 8.8% after normalizing these four displayed values. This is an approximate control expectation, with no exact quote timestamp or depth verification, **not an AP-called-count or seat distribution**. AI-generated marketcontext prose is excluded from evidence. The primary law's final-GOP-majority probability 17.69% is above this market indication and within the two independent publishers'13–20% range; disagreement is visible rather than suppressed.

### Declared physical joint law; actual calculation

Let R=eventual Republican next-term winners, U=those not AP-called Republican by cutoff, Y=R−U. Five national-outcome regimes have Rcenters 188/200/210/222/238 and weights 15%/30%/35%/15%/5%. Each center has uniform integer jitter−6…+6. This gives final Rmean 206.7, with meaningful wave and GOP-upside tails. Centers and weights are **my judgment**, rooted in the contrast between ratings favoring roughly 202–205 GOP districts, unresolved toss-ups and polling/model downside. They are not issued Cook/Sabato probabilities or a recovered external seat PMF.

The weights deliberately reserve 80% for the three outcomes centered at 188–210 and 20% for 222/238. The 35% central 210 scenario reflects the established ratings'202–205 GOP-favored counts plus uncertain toss-ups, while allowing favored seats to be lost; it is not a literal half-toss-up conversion. The 30% at 200 represents the independent forecast centers near 203 and the adverse polling environment. The 15% at 188 allows a larger Democratic wave; 15% at 222 allows a GOP retention outcome; 5% at 238 permits a substantial GOP reversal despite current evidence. Uniform±6 jitter prevents false concentration at five exact totals. These are an explicit conservative synthesis and not optimized or statistically fitted weights. A ratings-only interpretation that simply retains all favored seats and splits toss-ups would imply roughly 212–216 GOP winners, higher than this law's206.7 mean. That alternative is legitimate: it would generally raise the AP-called center toward 191–194 under the same timing rule. The primary law puts more weight on current polling downside than that mechanical ratings conversion. Source overlap prevents claiming the multiple forecasters independently establish these weights.

Conditional expected uncalled count is round-half-up[23+0.25(R−220)]. The 23 anchor uses the reproduced 2024 final 220/cutoff 197 gap; substituting 22 is a plausible nearby convention. The positive slope is a judgment: a larger GOP winner set includes additional marginal wins that may take longer to call. Timing shocks−10/−5/0/+5/+10 uncalled seats receive 10%/20%/40%/20%/10% weights. This allows common state/reporting delays; it is not 435 independent Bernoulli calls. U is constrained 0≤U≤R, so every outcome obeys 0≤Y≤R≤435. Dependence between election results and uncalled GOP races is preserved. Each of 325 joint nodes, its rational weight and final/uncalled/called values is saved.

The joint law and marginal distribution were actually calculated in isolation. Exact rational comparisons avoid rounding-driven ties; repository Decimal scoring verifies inclusive bands. Primary 186 bullseye includes 185–187; total partial includes 174–198; partial-only excludes 185–187. Physical mean 187.04 is separate from contest answer 186. Historical 198 persistence is an alternative diagnostic, not the selected model or anchor for the proposed answer.

### Sensitivity at primary 186

|Scenario|Bullseye|Partial-only|Miss|Own displayed-reward optimum|
|---|---:|---:|---:|---:|
|primary|0.122|0.620|0.258|186|
|faster_calls|0.100|0.592|0.307|191|
|slower_calls|0.102|0.598|0.300|181|
|lower_gop_outcome|0.101|0.621|0.278|182|
|higher_gop_outcome|0.095|0.620|0.286|190|
|wider_timing|0.121|0.551|0.328|186|

Primary displayed weighted reward 1823.08 at reference 1000. Faster/slower calls shift their optimal answers to 191/181. A±5 final-seat shift moves the answer about 4 seats because extra winners partly remain uncalled. Wider timing raises miss risk 32.81%. Robust 186 is robust only across these declared alternatives, not all plausible electoral or counting models. Scenario weight changes and unmodeled state changes can move the center further; the fairly narrow±1 bullseye should not be treated as reliable precision. Finite law support and judgmental tail weights remain limitations.

### Arguments and catalysts

Higher called count: GOP outcomes above ratings/poll centers, wins by larger margins, faster eastern-state reporting, and fewer slow western marginal GOP wins. Lower: a stronger Democratic wave reduces eventual GOP winners; close surviving GOP districts and late mail/tabulation delay calls. Faster calls increase Y without increasing R; a win-probability-only election model cannot capture this distinction.

Between 7 October research cutoff and 3 November: new national/district polling, candidate developments and changes to ballot-counting procedures can change both components. On election night, poll close, uncontested status, observed margin and state reporting speed determine calls; no district model with fitted timestamp history was produced. AP's4 November cutoff resolves the count; later calls are deliberately excluded. Future measurements after personal deadline 7 October 19:12:52 UTC do not enter this research snapshot.

### Answer comparison and retained stresses

At my reviewed answer, the saved bullseye estimate was 12.23%; the lowest retained stress estimate was 9. These estimates were not calibrated frequencies.

## Saved model results

| Saved version | Proposed answer | Bullseye | Partial only | Miss |
|---|---:|---:|---:|---:|
| desktop_20261007_v1 | 186 | 12.2% | 62.0% | 25.8% |

These estimates describe the saved model proposals, not calibrated success rates. Percentages are rounded for display; exact scores remain in [model_output.json](model_output.json).

## Final entry and outcome

| Forecast | Actual | Confidence / 100 | Stake | Net coins | Outcome |
|---:|---:|---:|---:|---:|---|
| 186 | 139 | 30 | 1,000 | -1,000 | miss |

## Files

- [Model inputs](model_inputs.json)
- [Saved model outputs](model_output.json)
- [Model code](model.py)

[Round overview](../../summary.md)

### Source calculations

The source recipe and input files for each version are listed in [model_inputs.json](model_inputs.json). Use the [source runner](../../../../scripts/run_source_model.py) to copy them to a fresh output directory and run the calculation. `model.py` reconstructs and scores the saved law.
