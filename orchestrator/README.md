# Market Mind orchestrator

I use this locally hosted application to coordinate research agents and run modelling and allocation tasks through the [research package](../research/README.md). Each question has its own conversation and saved state. The interface shows completed work and the decisions waiting for my review.

Agent responses can vary, while numerical calculations use explicit inputs, configuration and random seeds where sampling is involved. Review controls bind my decisions to a particular version of the work; material changes reopen the affected review. I submit final entries manually on the competition website.

## Run locally

Python 3.12 or later, Git and Node.js 22 or later are required. From the project root:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e './research[dev]' -e './orchestrator[dev,proposal]'
npm --prefix orchestrator ci
npm --prefix orchestrator run setup
.venv/bin/python orchestrator/scripts/create_research_workspace.py
cd orchestrator
../.venv/bin/python -m marketmind_orchestrator.cli app
```

Open `http://127.0.0.1:8765`. The workspace command requires your configured Git name and email. It creates a separate local research checkout under `.state/research-workspace`; it refuses to overwrite an existing workspace. Empty live forecast and monitoring records are initialized there. The competition results remain in the research archive.

Use the interface's sign-in controls with your own account. Implementation jobs also require the installed `codex` command. Account availability and live inference depend on your own setup. The automated tests use synthetic services and temporary repositories.

Browser dependencies are installed locally by `npm ci` and `npm run setup`. The downloaded files and their notices stay in ignored directories. They are required for safe Markdown and mathematical rendering.

## Configuration

Copy [.env.example](.env.example) to `.env` here when you need overrides. Credentials belong in the OS credential store. Sessions, jobs and workflow databases stay under ignored local state.

| Setting | Purpose |
|---|---|
| `MARKETMIND_FORECASTING_REPO` | Independent research working checkout |
| `MARKETMIND_STATE_DB` | Local application database |
| `MARKETMIND_APP_PORT` | Browser interface port; default 8765 |
| `MARKETMIND_FORECAST_PYTHON` | Python interpreter for research calculations |
| `MARKETMIND_CODEX_EXECUTABLE` | Implementation CLI executable |

## Interface and setup files

| File | Purpose |
|---|---|
| [ui/templates/app.html](ui/templates/app.html) | Page structure and interface controls |
| [ui/static/app.css](ui/static/app.css) | Layout, typography and styling |
| [ui/static/app.js](ui/static/app.js) | Chats, streaming responses, navigation and review actions |
| [ui/static/rich-text.js](ui/static/rich-text.js) | Sanitized Markdown and mathematics rendering |
| [scripts/setup_ui.mjs](scripts/setup_ui.mjs) | Prepare installed browser dependencies for the local server |
| [scripts/create_research_workspace.py](scripts/create_research_workspace.py) | Create and initialize the independent working checkout |
| [scripts/install-mac-launcher.sh](scripts/install-mac-launcher.sh) | Optional macOS launcher installation |
| [config/step_plan.json](config/step_plan.json) | Calculation pipeline dependencies and step definitions |
| [pyproject.toml](pyproject.toml) | Python dependencies, package and launch commands |
| [package.json](package.json) | Browser dependencies and setup command |
| [package-lock.json](package-lock.json) | Exact browser dependency versions and integrity values |

## Agent skills

Each skill has a short entry file and two references: one for calculation proposals and one for actions requiring review. The app loads the appropriate reference for the current workflow mode.

| Skill | Purpose |
|---|---|
| [marketmind-core](skills/marketmind-core/SKILL.md) | Shared workflow and review boundaries |
| [round-triage](skills/round-triage/SKILL.md) | Define and prioritize the ten questions |
| [question-research](skills/question-research/SKILL.md) | Research each target and challenge the evidence |
| [source-quality](skills/source-quality/SKILL.md) | Assess source quality, timing and conflicting claims |
| [forecasting-models](skills/forecasting-models/SKILL.md) | Build and compare distributions and model assumptions |
| [codex-handoff](skills/codex-handoff/SKILL.md) | Prepare scoped implementation tasks |
| [allocation](skills/allocation/SKILL.md) | Compare answers, payoffs and coin allocations |
| [monitoring](skills/monitoring/SKILL.md) | Identify new information that needs review |

## Application code

The package is `src/marketmind_orchestrator`. Agent roles describe analytical work; the workflow and coordination modules control progression and approvals. Model implementation runs in an isolated workspace. The proposal pipeline handles calculations and their inputs. Runtime modules connect those parts to saved conversations and the browser interface.

| Folder | Responsibility |
|---|---|
| [ui/](ui/) | Browser layout, styles and interaction code |
| [src/marketmind_orchestrator/ui/](src/marketmind_orchestrator/ui/) | Local server routes, requests and responses |
| [runtime/](src/marketmind_orchestrator/runtime/) | Conversations, streaming and application sessions |
| [agents/](src/marketmind_orchestrator/agents/) and [skills/](skills/) | Research roles and the instructions they use |
| [workflow/](src/marketmind_orchestrator/workflow/) | Versioned research, modelling and allocation review |
| [orchestrator/](src/marketmind_orchestrator/orchestrator/) | Coordination, action planning and persisted progress |
| [model_implementation/](src/marketmind_orchestrator/model_implementation/) | Scoped code execution and implementation jobs |
| [proposal_pipeline/](src/marketmind_orchestrator/proposal_pipeline/) | Source processing, numerical calculations and proposal checks |
| [forecast_repository/](src/marketmind_orchestrator/forecast_repository/) | Reading and updating the separate research workspace |
| [monitoring/](src/marketmind_orchestrator/monitoring/) | Evidence changes and review triggers |
| [auth/](src/marketmind_orchestrator/auth/) | Sign-in, credential storage and account-usage checks |

For the main application path, start with [cli.py](src/marketmind_orchestrator/cli.py), then [the browser interface](ui/static/app.js) and [the workflow package](src/marketmind_orchestrator/workflow/).

## Tests

From the project root:

```sh
.venv/bin/python -m pytest orchestrator/tests
```

The tests cover application routes, review gates, persistence, numerical jobs and repository boundaries. [test_app_workflow.py](tests/test_app_workflow.py) exercises the application workflow; [test_implementation_execution.py](tests/test_implementation_execution.py) covers scoped implementation jobs. The [browser checks](tests/e2e/) exercise the interface separately and require their browser setup.
