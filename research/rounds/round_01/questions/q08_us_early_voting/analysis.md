# Q08: US early-vote total

## Question and resolution

Millions of Americans vote before election day by mail or in person. How many pre-election ballots will have been cast nationally by 12:00 ET on Monday, November 2 2026, according to the University of Florida Election Lab's early-vote tracker?

National total at 12:00 ET on November 2; ballots returned and accepted, not requested.

Answer in million ballots, to 1 decimal place. Bullseye tolerance: ±0.8; partial tolerance: ±6, in the same units. The partial band includes bullseyes; “partial only” excludes them.

At the displayed 1,000-coin reference stake: 3,500 coins for a bullseye, 2,250 for a partial payout and 0 for a miss. The [saved definition](../../questions.json) records the full wording and accounting qualifications.

## Research and model

I combined participation and reporting-lag scenarios for the early-vote total. The revised answer was 44.2 million; the earlier 44.7 proposal remains available. Reporting lags and uncertain source timestamps limit the interpretation.

### Source totals

The publicly linked [national JavaScript](https://election.lab.ufl.edu/wp-content/themes/electionlab2023/2026-early-voting-national.js) was downloaded at 18:10:34 UTC and preserved with SHA256. Lines 92–107 sum every truthy integer state `voted_all`; in-person, `accept_all` and requests are independently summed. Dates determine map flags, not inclusion in the national sum. Lines 423–426 explicitly document each state pipeline overwriting its one row and the combined CSV retaining latest figures. Thus stale rows remain in the sum; no date filter or deduction is applied by the front end. Upstream pipeline code itself was not recovered.

The [raw US.csv](https://election.lab.ufl.edu/data-downloads/earlyvote/2026/US.csv), preserved at 18:11:01 UTC, contains 49 rows, 33 with positive totals. Replication gives **1,969,110** total, 390,591 in person, 1,578,519 returned mail, and 52,810,522 requests. Minnesota's63,396 is dated October 2 and remains included. This equality of components happens in the current snapshot; do not assume it always holds. The raw HTML says last updated October 7 at 14:06 EDT; an earlier web-tool cache returned 13:26 EDT. HTML and data are separate fetches, so these are not an atomic snapshot. The current count is genuinely available evidence, not a future observation.

The [UF methodology page](https://election.lab.ufl.edu/early-vote/2026-early-voting/) warns about refreshes, states without daily reporting and some privately supplied official data. `accept_all` is displayed as returned mail. [Nevada 2024 notes](https://election.lab.ufl.edu/early-vote/2024-early-voting/2024-general-election-early-vote-nevada/) include received-but-unprocessed ballots that might later be rejected. Follow the operative national headline; avoid subtracting such ballots without an explicit resolver instruction. Party registration is not candidate vote choice and is not used here.

### Historical anchors and corrections

The earlier 42.0–43.5m claimed 2022 noon interval and 6:58a.m. timestamp are withdrawn. Fresh [PolitiFact](https://www.politifact.com/factchecks/2022/nov/08/instagram-posts/social-media-post-falsely-claims-2022-election-fra/) reports approximately 22.3m mail plus 18.5m inperson **by midday November 7**, giving about 40.8m. Publication is November 8; observation minute is unspecified and components rounded. It is a secondary midday proxy, not a recovered 12:00 tracker capture. Later >42m and >43.5m reports are lower bounds from later/stale vintages, not noon bounds. The preserved final 2022 tracker shows 45,920,446; its later/final vintage must not replace election-eve noon.

In 2018, the [CNN November 5 16:00ET broadcast](https://prod.transcripts.cnn.com/show/cg/date/2018-11-05/segment/01) reported at least 31m. This is not noon. The current [historical 2018 tracker](https://www.electproject.org/early_2018) displays 39,054,218 and a November 6 update, a later vintage. Election-eve evening 36m reporting also cannot establish noon. Exact election-eve noon captures for 2018/2022 were not recovered; bounded Wayback/CDX requests timed out. No exact historical cutoff series or genuine backtest is claimed.

2024 is a presidential cycle and is used for reporting mechanics only. Preserved 2024 US.csv totals 85,903,679 across 49 rows; its components do not equal that total, further warning against reconstruction from independently sourced components. It is a later 2024 snapshot, not an election-eve noon comparator or an 85.9m2026 turnout assumption. The 2020 pandemic presidential cycle is unsuitable as the central midterm baseline.

### Current structure and timing

Large voting windows have yet to open. [Texas](https://www.sos.state.tx.us/elections/voter/important-election-dates.shtml) early in-person voting is October 19–30; [North Carolina](https://www.ncsbe.gov/voting/vote-early-person) October 15–31; [New York](https://elections.ny.gov/early-voting) October 24–November 1. County/state publication, UF row refresh and browser cache form separate reporting layers. The October 7 count cannot be multiplied by a fixed daily rate. Sunday November 1 final voting activity can appear in a Monday morning refresh or after noon. Future state actuals and future UF updates are not available and are not inserted into the model.

### Explicit physical distribution

Let F be ballots cast by cutoff that would enter a fully captured, UF-compatible reporting universe, and L be the aggregate difference between F and the latest reported national rows. L is in millions of ballots, not a number of days. It includes normal coverage/reporting shortfalls once; latest-row carryforward is the mechanism, not another deduction.

Normal branch 95%: F has four uniform participation regimes: 40–44m weight 15%, 44–48m40%, 48–52m30%, 52–58m15%. L has uniform reporting regimes: 0–1m20%, 1–3m50%, 3–6m25%, 6–10m5%. Independence within this branch is a simplifying judgment. Y=F−L. These are not fitted turnout predictions, polls or calibrated probabilities. F's mean 47.95m is a modest-growth midpoint relative to the later 2022 recorded 45.92m benchmark, with broad support; that comparison does not identify 2022 noon or true full-universe turnout.

Separate stale-snapshot branch 5%: Y uniform 28–38m, replacing the normal branch. It represents a still-visible older tracker national snapshot after major delayed refreshes. Do not apply L again to this branch. The normal branch already includes ordinary/state-specific reporting delay; the stale branch is a more serious national refresh failure. Complete page/file unavailability is a separate 2% judgment risk with no fabricated outcome value. Official fallback is unspecified; headline probabilities are conditional on resolution, and no invented 0-ballot observation is assigned.

The resulting distribution has 5th percentile 35.665m, 10th 38.273m, median 44.776m, 90th 51.325m and 95th 53.547m. Arguments above center are greater midterm participation or earlier/complete reporting; arguments below are lower participation, more lag and stale large-state totals. No numerical consensus or suitable market-implied early-vote distribution was acquired. Electoral outcome markets do not identify this administrative snapshot statistic.

### Contest optimization and robustness

Actual Decimal analytic integration, not simulation, evaluates the 0.0–100.0 one-decimal grid. Difference-of-uniform CDFs preserve the full participation/lag uncertainty. At **44.7m** the displayed amount objective 3500PB+2250PP is 1899.4483. The pure bullseye optimum is 44.4m, PB13.9191% and displayed amount 1895.1214. Its very small amount gap shows that fine cent-level arithmetic is not precise evidence about the optimum.

The saved seven-component uniform±1.5m mixture is independently reproduced: unique 45.2m optimum, 22% B, 61.333% partial-only, 16.667% miss and 2150 displayed amount. That arithmetic was valid; its unsupported point/latency weights are not retained as unconditional evidence. Previous 43.8m/44.0m optimizer claims were incorrect for that mixture.

Increasing normal reporting deficit by 2m shifts the amount optimum to 42.6m; increasing participation by 1m shifts it to 45.7m. At the base 44.7m answer, extra 2m lag reduces PB to 11.6348% and displayed amount 1795.6265. Doubling stale-snapshot weight to 10% leaves optimum 44.7 but raises miss to 27.3091%. These changes exceed the bullseye tolerance. All parameter weights and tails remain openly judgmental; there is no invented historical calibration, survey or outage backtest.

### Monitoring and limitations

Accept the verified headline aggregation plus the specified participation, reporting and stale-tail assumptions, and the unresolved complete-outage fallback/rounding convention. Exact historical noon data and upstream pipeline source would improve evidence but are not falsely represented as prerequisites already satisfied. Research is ready for explicit human review, not already approved or implemented.

Monitor state voting starts, same-relative-date growth after windows open, large-state source timestamps, UF current US.csv and public code changes, refresh gaps and any competition fallback clarification. Preserve raw HTML, JS and CSV together with access times and hashes; keep retrieval snapshots rather than overwriting. Capture around 17:00 UTC November 2 and distinguish last information known at cutoff from later corrections or post-noon reports. A later report can explain latency but cannot rewrite the cutoff headline.

### Answer comparison and retained stresses

Original 44.7 and implemented 44.2 remain preserved. The final comparison chose 44.6 from the same frozen turnout/reporting law; no new observation was linearly extrapolated.

At my reviewed answer, the saved bullseye estimate was 13.88%; the lowest retained stress estimate was 11. These estimates were not calibrated frequencies.

## Saved model results

| Saved version | Proposed answer | Bullseye | Partial only | Miss |
|---|---:|---:|---:|---:|
| desktop_20261007_v1 | 44.2 | 13.9% | 62.3% | 23.8% |

These estimates describe the saved model proposals, not calibrated success rates. Percentages are rounded for display; exact scores remain in [model_output.json](model_output.json).

## Final entry and outcome

| Forecast | Actual | Confidence / 100 | Stake | Net coins | Outcome |
|---:|---:|---:|---:|---:|---|
| 44.6 | 56.6 | 40 | 2,250 | -2,250 | miss |

## Files

- [Model inputs](model_inputs.json)
- [Saved model outputs](model_output.json)
- [Model code](model.py)

[Round overview](../../summary.md)

### Source calculations

The source recipe and input files for each version are listed in [model_inputs.json](model_inputs.json). Use the [source runner](../../../../scripts/run_source_model.py) to copy them to a fresh output directory and run the calculation. `model.py` reconstructs and scores the saved law.
