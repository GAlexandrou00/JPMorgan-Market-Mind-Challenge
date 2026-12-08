"""Trusted deterministic validation against isolated source, not host editable imports."""

from pathlib import Path
import hashlib
import xml.etree.ElementTree as ET
from .artifacts import private_directory, write_json
from .errors import ImplementationError
from .process import minimal_environment, run_process
from .schemas import FailureCode, ValidationResult


def validation_cwd(repo, value):
    if value == ".":
        return repo.root
    _, target = repo.resolve_path(value, allow_directory=True)
    if not target.is_dir():
        raise ValueError("Validation working directory must exist inside clone")
    return target


def pytest_evidence(path):
    """Require complete, uniquely identified cases; absent evidence never waives a failure."""
    try:
        tree = ET.parse(path)
        if any(int(suite.get("errors", "0")) for suite in tree.iter("testsuite")):
            return (), {}
        cases, failures, seen = [], {}, set()
        for case in tree.iter("testcase"):
            key = case.get("classname", "") + "::" + case.get("name", "")
            if key in seen or case.find("error") is not None:
                return (), {}
            seen.add(key)
            if case.find("skipped") is not None:
                continue
            cases.append(key)
            failure = case.find("failure")
            if failure is not None:
                failures[key] = hashlib.sha256(ET.tostring(failure)).hexdigest()
        return tuple(sorted(cases)), failures
    except (OSError, ET.ParseError, ValueError):
        return (), {}


def is_pytest(command):
    return len(command.argv) >= 3 and command.argv[1:3] == ("-m", "pytest")


def test_configuration(workspace):
    """A baseline warning cannot be obtained by weakening tests or their configuration."""
    entries = {}
    for path in workspace.path.rglob("*"):
        relative = path.relative_to(workspace.path)
        if ".git" in relative.parts or not path.is_file() or path.is_symlink():
            continue
        if (
            "tests" in relative.parts
            or "test" in relative.parts
            or path.suffix == ".py"
            or path.name
            in {"conftest.py", "pyproject.toml", "pytest.ini", "setup.cfg", "tox.ini"}
        ):
            entries[str(relative)] = hashlib.sha256(path.read_bytes()).hexdigest()
    return entries


def run_validation(
    workspace,
    plan,
    directory,
    *,
    max_log_bytes=2_000_000,
    cancellation=None,
    baseline=(),
    baseline_only=False,
    artifact_prefix="",
):
    env = minimal_environment()
    env.pop("CODEX_HOME", None)
    home = private_directory(Path(directory) / "validation_home")
    env.update(
        HOME=str(home),
        PYTHONPATH=str(workspace.path / "src"),
        PYTHONSAFEPATH="1",
        PYTHONDONTWRITEBYTECODE="1",
        PYTEST_ADDOPTS="-p no:cacheprovider",
        TMPDIR=str(private_directory(Path(directory) / "validation_tmp")),
    )
    results = []
    for index, command in enumerate(plan.commands):
        if baseline_only and not is_pytest(command):
            continue
        argv = command.argv
        junit = Path(directory) / f"validation_{index}_junit.xml"
        if is_pytest(command):
            argv = (*argv, "--junitxml=" + str(junit))
        stdout_name, stderr_name = (
            f"validation_{index}_stdout.txt",
            f"validation_{index}_stderr.txt",
        )
        process = run_process(
            argv,
            cwd=validation_cwd(workspace.repo, command.relative_cwd),
            env=env,
            timeout=command.timeout_seconds,
            stdout_path=Path(directory) / stdout_name,
            stderr_path=Path(directory) / stderr_name,
            max_log_bytes=max_log_bytes,
            cancellation=cancellation,
        )
        cases, failures = pytest_evidence(junit) if is_pytest(command) else ((), {})
        previous = next((r for r in baseline if r.command == command), None)
        known = bool(
            previous
            and process.exit_code == previous.exit_code == 1
            and not process.timed_out
            and not process.interrupted
            and not previous.timed_out
            and cases
            and previous.collected_tests
            and set(previous.collected_tests) <= set(cases)
            and failures
            and failures == previous.failed_tests
        )
        result = ValidationResult(
            command=command,
            exit_code=process.exit_code,
            duration_seconds=process.duration_seconds,
            passed=process.exit_code == 0
            and not process.timed_out
            and not process.interrupted,
            timed_out=process.timed_out,
            stdout_artifact=artifact_prefix + stdout_name,
            stderr_artifact=artifact_prefix + stderr_name,
            failed_tests=failures,
            collected_tests=cases,
            preexisting_failure=known,
        )
        results.append(result)
        write_json(
            directory, "validation.json", [r.model_dump(mode="json") for r in results]
        )
        if process.interrupted:
            break
        if (
            command.required
            and not result.passed
            and not result.preexisting_failure
            and not baseline_only
        ):
            break
    return tuple(results)


def marketmind_validation_plan(
    python_executable, round_number, *, required_artifact_paths=()
):
    """Trusted recipe from the inspected forecasting README, never model prose.

    Interpreter/dependencies come from the caller; PYTHONPATH always selects
    the isolated src tree. Quarto is optional and must be explicitly requested.
    """
    from .schemas import ImplementationValidationPlan, ValidationCommand

    if type(round_number) is not int or round_number < 1:
        raise ValueError("Positive round number required")
    return ImplementationValidationPlan(
        commands=(
            ValidationCommand(
                argv=(str(python_executable), "-m", "pytest"), timeout_seconds=600
            ),
            ValidationCommand(
                argv=(
                    str(python_executable),
                    "-m",
                    "marketmind",
                    "validate",
                    "--round",
                    str(round_number),
                )
            ),
            ValidationCommand(
                argv=(
                    str(python_executable),
                    "-m",
                    "marketmind",
                    "summary",
                    "--round",
                    str(round_number),
                )
            ),
        ),
        required_artifact_paths=tuple(required_artifact_paths),
    )
