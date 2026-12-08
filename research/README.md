# Market Mind research

I keep the evidence, models and results for all six rounds here. The reusable numerical library supports the [orchestrator](../orchestrator/README.md) and can also run independently through the commands below.

For each question, I define the target and resolution rules, assess the evidence and compare models. Predictive distributions provide bullseye, partial payout and miss probabilities for candidate answers; these feed the allocation calculations under the round's budget. My final submitted forecasts remain separate from the model proposals.

## Examples

- [Cushing crude inventories, Round 3](rounds/round_03/questions/q07_cushing_crude_inventories/analysis.md): historical changes, chronological evaluation and probability checks.
- [Treasury auction demand, Round 4](rounds/round_04/questions/q09_treasury_auction_bid_to_cover/analysis.md): a model revision informed by matched auction history and rolling comparisons.
- [Sony console shipments, Round 5](rounds/round_05/questions/q10_sony_ps5_shipments/analysis.md): sensitivity analysis and the limitations behind a withdrawn model recommendation, kept separate from the eventual entry.

## Rounds

| Round | Entered | Net coins | Research and results |
|---|---:|---:|---|
| 1 | 10 | +625 | [Round 1](rounds/round_01/summary.md) |
| 2 | 10 | +8,501 | [Round 2](rounds/round_02/summary.md) |
| 3 | 10 | +3,625 | [Round 3](rounds/round_03/summary.md) |
| 4 | 5 | +7,420 | [Round 4](rounds/round_04/summary.md) |
| 5 | 5 | +7,653 | [Round 5](rounds/round_05/summary.md) |
| 6 | 5 | +14,625 | [Round 6](rounds/round_06/summary.md) |

Each question folder has an [analysis](rounds/round_06/questions/q01_india_inflation/analysis.md), `model_inputs.json` and `model_output.json`. `model.py` reconstructs and scores the retained predictive law. Inputs and outputs retain named model versions where the analysis changed. `source_models/` preserves the source calculations and required data inputs for Rounds 1–4. Identical recipes are shared at round level; each question’s `model_inputs.json` identifies the recipe and inputs for every version. The source runner copies them to a fresh output directory before running them. Rounds 5–6 retain model specifications, fitted laws and sensitivity cases in the JSON inputs and use the shared numerical library. Round 5 Q09 records why no complete model was established and has no model script.

Numeric inputs include saved predictive laws, fitted parameters and retained observations where available. Reproduction reconstructs these laws and recomputes their band scores. It does not redownload revised source data or claim a new historical fit. The shared numerical library contains the fitting and evaluation methods used by the workflow. I link public sources beside the analysis; publishers may change or remove their pages.

## Results

| File | Contents |
|---|---|
| [submitted_forecasts.json](results/submitted_forecasts.json) | All 45 entries and 15 skipped questions, with observed outcomes, confidence, stakes and returns |
| [round_results.json](results/round_results.json) | Six round totals and ranks |
| [overall_results.json](results/overall_results.json) | Overall standing and aggregate results |
| [round_returns.svg](results/round_returns.svg) | Net competition coins by round |

The final entries come from the retained competition outcome observations. The site's signed forecast error is added to the actual outcome to reconstruct the entered forecast. Displayed coin rounding is retained. My overall standing was 17th of 1,048. The aggregate 70.75% return uses six separate budgets and is not compounded.

The result of a single question depends on the stake and payout bands as well as the forecast. These results alone do not establish that the model probabilities are calibrated. In particular, judgmental weights and small historical samples retain their limitations in the analysis.

## Run the calculations

From the project root, after installing the two packages as described in the [application setup](../orchestrator/README.md#run-locally):

```sh
.venv/bin/python research/scripts/reproduce.py
.venv/bin/python research/scripts/validate.py
.venv/bin/python -m pytest research/tests
```

Run an individual model by its path. Use `--version` to select an earlier retained model and `--answer` to score a supported alternative answer. A model result is a proposal, not an official submission.

To rerun a source calculation, select a version from `source_calculations` in the question’s `model_inputs.json`. For example, from the project root:

```sh
.venv/bin/python research/scripts/run_source_model.py \
  research/rounds/round_03/questions/q01_us_durable_goods_orders \
  --version oct21_2026_v1 --output /tmp/marketmind-q01-run
```

The output directory must be new and outside `research/`. This runs the retained recipe with its original inputs; it does not fetch new data or overwrite the saved results.

Each round's `allocation.json` records saved allocation inputs/proposals and final stakes. The shared [allocation command](scripts/allocate.py) evaluates a complete explicit allocation input through the common engine. Earlier round objectives remain labelled; later expected-profit policies are not retroactively attributed to earlier decisions.

List a round’s retained records before selecting one:

```sh
.venv/bin/python research/scripts/allocate.py research/rounds/round_06/allocation.json --list
```

The list distinguishes `input` records from saved proposals and results. Use `--scenario NAME` to calculate an input, or `--show NAME` to inspect any saved record. Rounds 1–3 retain their original allocation comparisons and proposals, rather than inputs for the later expected-profit engine. Their final stakes remain in `allocation.json`.

## Working records

The public results are complete observed competition records. The orchestrator creates a separate local research workspace for new work. That workspace has its own revision and monitoring ledgers. Neither generating a model result nor approving it in the application submits an entry on the competition website.

## Files

| File | Purpose |
|---|---|
| [pyproject.toml](pyproject.toml) | Python dependencies, CLI and test settings |
| [config/competition.json](config/competition.json) | Competition-wide definitions and budget rules |
| [config/allocation.json](config/allocation.json) | Allocation-engine policy parameters |
| [scripts/allocate.py](scripts/allocate.py) | Inspect saved proposals/results or calculate an explicit allocation input |
| [scripts/reproduce.py](scripts/reproduce.py) | Reconstruct saved model laws and verify their scores |
| [scripts/run_source_model.py](scripts/run_source_model.py) | Run a source recipe and its version-specific inputs in a fresh directory |
| [scripts/validate.py](scripts/validate.py) | Check definitions, result totals and reader links |
| [scripts/build_results.py](scripts/build_results.py) | Rebuild round totals and the chart from observed entries |
| [scripts/initialize_workspace.py](scripts/initialize_workspace.py) | Initialize live records in a separate working copy |

Each round contains `questions.json` for its ten official definitions, `summary.md` for navigation and results, `allocation.json` for allocations. Each question's `analysis.md` explains the work, `model_inputs.json` supplies its numerical assumptions and `model_output.json` preserves the resulting law and scores.

The shared round recipes are:

| Recipe | Used by |
|---|---|
| [Round 3 scenario models](rounds/round_03/source_models/scenario_models.py) | Initial versions of Q01–Q10; Q02’s later revision has its own recipe |
| [Round 4 macro models](rounds/round_04/source_models/macro_models.py) | Q01–Q03 |
| [Round 4 holdings, votes and earnings](rounds/round_04/source_models/holdings_votes_earnings.py) | Q04–Q06; Q06’s later revision has its own recipe |
| [Round 4 Gaussian mixtures](rounds/round_04/source_models/gaussian_mixtures.py) | Q08–Q10; Q09’s later revision has its own recipe |

<details>
<summary>Shared library and tests</summary>

| Area | Code |
|---|---|
| Data preparation, baselines, distributions and model evaluation | [forecasting/](src/marketmind/forecasting/) |
| Bullseye, partial-only and miss scoring | [scoring.py](src/marketmind/scoring.py) |
| Allocation comparisons and expected-profit policy | [allocation.py](src/marketmind/allocation.py), [return_first.py](src/marketmind/return_first.py) |
| Outcome evaluation and calibration diagnostics | [calibration.py](src/marketmind/calibration.py) |
| Evidence monitoring and material changes | [monitoring/](src/marketmind/monitoring/) |
| Typed records, storage and validation | [models.py](src/marketmind/models.py), [storage.py](src/marketmind/storage.py), [validation.py](src/marketmind/validation.py) |
| Live-workspace command-line interface | [cli.py](src/marketmind/cli.py) |

[The tests](tests/) check numerical methods, allocation rules, timing constraints and storage. [test_archive.py](tests/test_archive.py) checks the saved laws, sensitivities, final results and local links. Small `model.py` files in the question folders are entry points to the shared calculations; the numerical methods live in the library and source recipes.

</details>
