"""Keep foundation tests independent of developer credentials and paths."""

import pytest


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch):
    for name in (
        "MARKETMIND_APP_ROOT",
        "MARKETMIND_SESSION_DB",
        "MARKETMIND_AGENT_MODEL",
        "MARKETMIND_APP_PORT",
        "MARKETMIND_FORECAST_PYTHON",
        "OPENAI_API_KEY",
        "MARKETMIND_FORECASTING_REPO",
        "MARKETMIND_STATE_DB",
        "MARKETMIND_LOG_LEVEL",
        "MARKETMIND_FORECAST_BRANCH",
        "MARKETMIND_FORECAST_REMOTE",
        "MARKETMIND_CODEX_EXECUTABLE",
        "MARKETMIND_CODEX_MODEL",
        "MARKETMIND_CODEX_TIMEOUT_SECONDS",
        "MARKETMIND_IMPLEMENTATION_RUNTIME_ROOT",
        "MARKETMIND_IMPLEMENTATION_MAX_FILE_BYTES",
        "MARKETMIND_RETAIN_FAILED_IMPLEMENTATION_WORKSPACES",
    ):
        monkeypatch.delenv(name, raising=False)


# All Git integration tests use synthetic repositories and local bare remotes.
import csv
import hashlib
import json
import os
import subprocess
from pathlib import Path


def git_test(root, *args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(
        GIT_AUTHOR_NAME="MarketMind Test",
        GIT_AUTHOR_EMAIL="test@example.invalid",
        GIT_COMMITTER_NAME="MarketMind Test",
        GIT_COMMITTER_EMAIL="test@example.invalid",
    )
    return (
        subprocess.run(
            ["git", "-c", "commit.gpgsign=false", *args],
            cwd=root,
            env=env,
            capture_output=True,
            check=True,
        )
        .stdout.decode()
        .strip()
    )


def fixture_commit(root):
    git_test(root, "add", "--all")
    git_test(root, "commit", "-m", "synthetic fixture")
    return git_test(root, "rev-parse", "HEAD")


@pytest.fixture
def repo_tree(tmp_path):
    from marketmind_orchestrator.forecast_repository.contexts import (
        FORECAST_COLUMNS,
        RESULT_COLUMNS,
    )

    root = tmp_path / "forecast"
    root.mkdir()
    git_test(root, "init", "-b", "main")
    git_test(root, "config", "user.name", "MarketMind Test")
    git_test(root, "config", "user.email", "test@example.invalid")
    git_test(root, "config", "commit.gpgsign", "false")
    files = {
        "AGENTS.md": "Official YAML controls facts; decisions control architecture.",
        "README.md": "Synthetic six round project.",
        "config/competition.yaml": "rounds:\n  total: 6\n  questions_per_round: 2\n",
        "data/round_01/questions.yaml": "round:\n  number: 1\nquestions:\n- question_id: Q01\n  title: CPI\n- question_id: Q02\n  title: GDP\n",
        "data/round_01/research/q01_cpi.qmd": "# CPI\n\n## Update history\nInitial view.\n",
        "data/round_01/research/q02_gdp.qmd": "# GDP\n",
        "data/round_01/model_outputs/README.md": "Real run evidence only.",
        "data/round_01/monitoring/watchlist.yaml": "schema_version: 1\nround: 1\nquestions:\n  Q01:\n    status: needs_research\n  Q02:\n    status: researched\n",
        "data/round_01/monitoring/catalysts.yaml": "schema_version: 1\nround: 1\nevents:\n- question_ids: [Q01]\n  event_name: release\n- question_ids: [Q02]\n  event_name: other\n",
        "data/round_01/monitoring/state.json": '{"schema_version":1,"last_successful_scan":null,"seen_information":[]}',
        "data/round_01/monitoring/events.jsonl": '{"question_ids":["Q01"],"headline":"release"}\n{"question_ids":["Q02"],"headline":"other"}\n',
        "data/round_01/monitoring/runs.jsonl": '{"targeted_questions":["Q01"],"status":"incomplete"}\n{"targeted_questions":["Q02"],"status":"complete"}\n',
        "data/round_01/monitoring/digest.md": "Round-wide review.",
    }
    for name in (
        "decision_log",
        "forecasting_framework",
        "methodology",
        "monitoring",
        "unknown_rules",
        "competition_rules",
    ):
        files[f"docs/{name}.md"] = f"# {name}\n"
    previous = None
    history = []
    for qid in ("Q01", "Q02"):
        record = {
            "question_id": qid,
            "forecast": "1.2",
            "reason": "human decision",
            "timestamp": "2026-10-05T10:00:00+00:00",
            "source_notes": "QMD",
            "previous_hash": previous,
        }
        record["record_hash"] = hashlib.sha256(
            json.dumps(
                record, ensure_ascii=False, sort_keys=True, allow_nan=False
            ).encode()
        ).hexdigest()
        previous = record["record_hash"]
        history.append(json.dumps(record))
    files["data/round_01/revisions.jsonl"] = "\n".join(history) + "\n"
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    with (root / "data/round_01/forecasts.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FORECAST_COLUMNS)
        writer.writeheader()
        writer.writerow({"question_id": "Q01", "status": "draft"})
        writer.writerow({"question_id": "Q02", "forecast": "1.2", "status": "draft"})
    with (root / "data/round_01/results.csv").open("w", newline="") as stream:
        csv.writer(stream).writerow(RESULT_COLUMNS)
    fixture_commit(root)
    return root


@pytest.fixture
def forecast_repo(repo_tree):
    from marketmind_orchestrator.forecast_repository import GitForecastRepository

    return GitForecastRepository(repo_tree)


@pytest.fixture
def remote_tree(repo_tree, tmp_path):
    bare = tmp_path / "origin.git"
    git_test(tmp_path, "init", "--bare", str(bare))
    git_test(repo_tree, "remote", "add", "origin", str(bare))
    git_test(repo_tree, "push", "-u", "origin", "main")
    other = tmp_path / "other"
    git_test(tmp_path, "clone", "--branch", "main", str(bare), str(other))
    git_test(other, "config", "user.name", "MarketMind Test")
    git_test(other, "config", "user.email", "test@example.invalid")
    git_test(other, "config", "commit.gpgsign", "false")
    return bare, other


@pytest.fixture
def implementation_rig(forecast_repo, tmp_path):
    import hashlib
    import sys
    from marketmind_orchestrator.config import Settings
    from marketmind_orchestrator.workflow import WorkflowService
    from marketmind_orchestrator.orchestrator.runner import CoreOrchestrator
    from marketmind_orchestrator.orchestrator.actions import ActionKind
    from marketmind_orchestrator.agents.outputs import ImplementationHandoffOutput
    from marketmind_orchestrator.forecast_repository import RepositoryWriteAuthorization
    from marketmind_orchestrator.model_implementation import (
        ScopedImplementationRequest,
        ImplementationValidationPlan,
        ValidationCommand,
    )
    from marketmind_orchestrator.model_implementation.jobs import ImplementationJobStore
    from marketmind_orchestrator.model_implementation.codex_cli import CodexCLI
    from marketmind_orchestrator.model_implementation.executor import (
        CodexImplementationExecutor,
    )

    path = "data/round_01/research/q01_cpi.qmd"
    (forecast_repo.root / ".gitignore").write_text(
        "__pycache__/\n*.pyc\n.pytest_cache/\n"
    )
    fixture_commit(forecast_repo.root)
    workflow = WorkflowService(Settings(state_db=tmp_path / "workflow.sqlite3"))
    workflow.create_round(1, ("Q01",), event_id="create")
    workflow.start_triage(1, event_id="triage-start")
    workflow.complete_triage(1, "T1", event_id="triage-complete")
    workflow.start_research(1, "Q01", event_id="research")
    version = forecast_repo.read_artifact(path).content_version
    workflow.mark_research_ready(1, "Q01", version, event_id="research-ready")
    workflow.approve_research(1, "Q01", version, event_id="human-research")
    workflow.start_handoff(1, "Q01", event_id="handoff-start")
    workflow.mark_handoff_ready(1, "Q01", event_id="handoff-ready")
    core = CoreOrchestrator(workflow)
    action = next(
        a
        for a in core.get_plan(1).actions
        if a.action_kind == ActionKind.RUN_IMPLEMENTATION
    )
    handoff = ImplementationHandoffOutput(
        round_number=1,
        question_id="Q01",
        readiness="READY",
        implementation_spec="Preserve the existing research and add the approved implementation evidence.",
    )
    authorization = RepositoryWriteAuthorization(
        authorization_id="participant-scope",
        reason="approved synthetic implementation",
        expected_head=forecast_repo.snapshot().head_sha,
        allowed_paths=(path,),
        allow_modify=True,
    )
    request = ScopedImplementationRequest(
        action=action,
        expected_forecasting_head=authorization.expected_head,
        research_version=version,
        handoff=handoff,
        handoff_reference="approved-handoff:test",
        specification_version="sha256:"
        + hashlib.sha256(handoff.implementation_spec.encode()).hexdigest(),
        repository_authorization=authorization,
        implementation_manifest_paths=(path,),
        validation_plan=ImplementationValidationPlan(
            commands=(
                ValidationCommand(
                    argv=(sys.executable, "-c", 'print("independent validation")')
                ),
            )
        ),
    )
    jobs = ImplementationJobStore(tmp_path / "runtime")

    def executor(executable, **kwargs):
        return CodexImplementationExecutor(
            core,
            forecast_repo,
            jobs,
            cli=CodexCLI(str(executable), timeout_seconds=kwargs.pop("timeout", 5)),
            **kwargs,
        )

    return {
        "repo": forecast_repo,
        "wf": workflow,
        "core": core,
        "jobs": jobs,
        "request": request,
        "executor": executor,
        "path": path,
        "tmp": tmp_path,
    }


@pytest.fixture
def fake_codex(tmp_path):
    import sys
    import shlex

    def factory(
        *,
        writes=None,
        mode="success",
        timeout=0,
        unresolved=False,
        model_check=False,
        scoped_writes=False,
        auth_label="Authenticated",
    ):
        executable = tmp_path / f"fake-codex-{len(list(tmp_path.glob('fake-codex-*')))}"
        configuration = {
            "writes": writes or {},
            "mode": mode,
            "timeout": timeout,
            "unresolved": unresolved,
            "scoped_writes": scoped_writes,
            "auth_label": auth_label,
        }
        script = """import json,os,sys,time,subprocess
from pathlib import Path
cfg=CONFIGURATION
args=sys.argv[1:]
if '--version' in args:
 print('codex-cli 0.160.0'); sys.exit(0)
if '--help' in args:
 print('--sandbox workspace-write --json --output-schema --output-last-message --ignore-user-config --ignore-rules --ephemeral --ask-for-approval'); sys.exit(0)
if args[:2]==['login','status']:
 print(cfg['auth_label'])
 sys.exit(1 if cfg['mode']=='auth-fail' else 0)
assert args[:3]==['--ask-for-approval','never','exec']
assert '--sandbox' in args and args[args.index('--sandbox')+1]=='workspace-write'
assert '--ignore-user-config' in args and '--ignore-rules' in args
assert not any('danger' in a for a in args)
assert 'sandbox_workspace_write.writable_roots=[]' in args
assert 'sandbox_workspace_write.exclude_slash_tmp=true' in args
assert 'sandbox_workspace_write.exclude_tmpdir_env_var=true' in args
assert 'sandbox_workspace_write.network_access=false' in args
assert 'OPENAI_API_KEY' not in os.environ and 'UNRELATED_SECRET' not in os.environ
prompt=sys.stdin.read()
assert 'Approved specification' in prompt and 'Do not stage, commit or push' in prompt
assert subprocess.check_output(['git','remote']).strip()==b''
assert subprocess.check_output(['git','branch','--show-current']).strip()==b''
assert str(Path.cwd()) not in prompt
if cfg['scoped_writes']:
 paths=json.loads(prompt.split('Write only these exact authorized paths: ',1)[1].split('.\\n',1)[0])
 for path in paths:
  target=Path(path)
  cfg['writes'][path]=(target.read_text() if target.exists() else '')+'\\n## Implementation evidence\\nSynthetic independently validated implementation.\\n'
for path,text in cfg['writes'].items():
 target=Path(path)
 if text is None: target.unlink()
 else:
  target.parent.mkdir(parents=True,exist_ok=True); target.write_text(text)
if cfg['mode']=='metadata': subprocess.check_call(['git','config','unsafe.setting','changed'])
if cfg['mode']=='branch': subprocess.check_call(['git','branch','unauthorized'])
if cfg['mode']=='mode': os.chmod(next(iter(cfg['writes'])),0o755)
if cfg['mode']=='symlink': Path('link').symlink_to('/etc/passwd')
if cfg['mode']=='fail': print('password=HIDDEN',file=sys.stderr); sys.exit(7)
if cfg['timeout']: time.sleep(cfg['timeout'])
print(json.dumps({'type':'new.noncritical.event','note':'api_key=HIDDEN'}),flush=True)
print(json.dumps({'type':'item.completed','item':{'type':'reasoning','text':'PRIVATE_REASONING'}}),flush=True)
print(json.dumps({'type':'turn.completed','usage':{'output_tokens':1}}),flush=True)
output=Path(args[args.index('--output-last-message')+1])
if cfg['mode']=='malformed': output.write_text('{broken')
else:
 report={'summary':'Implemented approved specification','claimed_files_changed':['self-report-is-advisory'],
         'claimed_validations_run':['claimed only'], 'unresolved_issues':['missing approved data'] if cfg['unresolved'] else [],
         'limitations':[], 'notes_for_reviewer':[str(Path.cwd())]}
 output.write_text(json.dumps(report))
""".replace("CONFIGURATION", repr(configuration))
        # Kernel shebang parsing cannot execute an interpreter path with spaces.
        # Keep the test payload separate and quote argv through a tiny shell shim.
        payload = tmp_path / ("codex-payload-" + executable.name + ".py")
        payload.write_text(script)
        executable.write_text(
            "#!/bin/sh\nexec "
            + shlex.quote(sys.executable)
            + " "
            + shlex.quote(str(payload))
            + ' "$@"\n'
        )
        executable.chmod(0o755)
        return executable

    return factory
