# JPMorgan Market Mind

I finished **17th out of 1,048 participants** in the J.P. Morgan Market Mind Challenge. Across six rounds, I researched ten questions per round and decided which forecasts to enter and how to allocate each 10,000-coin budget.

I organize the project into two connected folders:

- [Orchestrator](orchestrator/README.md): a locally hosted application that coordinates agents and automates research tasks, model implementation and allocation calculations, with human review at each major stage.
- [Research](research/README.md): the research records, forecasting models, reusable numerical code and tests that support the application, alongside the results from all six rounds.

For a worked example, start with the [Cushing inventory forecast](research/rounds/round_03/questions/q07_cushing_crude_inventories/analysis.md), which brings together the evidence, model comparison, uncertainty and final outcome. The [research overview](research/README.md#results) links the complete results.

## Workflow

I reviewed each question in its own conversation, checked the agents' sources and challenged their assumptions. I compared modelling approaches and reviewed the resulting distributions before considering allocations.

The allocation calculations compared the probabilities and payoffs of a bullseye, partial payout and miss. I reviewed the proposed answers and stakes, made my final decisions and entered them on the competition website. Material new information reopened the relevant research and calculations. I used the outcomes from completed rounds to inform subsequent decisions.

I developed the orchestrator alongside the competition, adding saved progress and review controls as the workflow evolved.

## Results

| Round | Entered questions | Allocated coins | Net gain | Round rank |
|---|---:|---:|---:|---:|
| [1](research/rounds/round_01/summary.md) | 10 | 10,000 | +625 | 418 |
| [2](research/rounds/round_02/summary.md) | 10 | 10,000 | +8,501 | 60 |
| [3](research/rounds/round_03/summary.md) | 10 | 10,000 | +3,625 | 153 |
| [4](research/rounds/round_04/summary.md) | 5 | 10,000 | +7,420 | 4 |
| [5](research/rounds/round_05/summary.md) | 5 | 10,000 | +7,653 | 111 |
| [6](research/rounds/round_06/summary.md) | 5 | 10,000 | +14,625 | 7 |

My 45 entries produced **42,449 net coins** on 60,000 allocated: **70.75%** in aggregate. Each round started with a fresh budget, so this is not a compounded return. There were 16 bullseyes, 13 partial payouts and 16 misses; I skipped 15 questions.

![Net coins by round](research/results/round_returns.svg)

The research preserves model proposals separately from my final submitted forecasts. Some of my entries differ from the saved model suggestions.
