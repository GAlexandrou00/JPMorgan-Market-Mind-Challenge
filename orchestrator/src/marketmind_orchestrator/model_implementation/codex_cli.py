"""Installed-CLI adapter; inspect flags/auth before any workflow start."""

import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from .artifacts import write_artifact, write_json, reject_secrets, redact
from .errors import ImplementationError
from .process import minimal_environment, run_process
from .schemas import CodexImplementationReport, FailureCode


class CodexCLI:
    def __init__(
        self,
        executable="codex",
        *,
        model=None,
        timeout_seconds=1800,
        max_log_bytes=2_000_000,
        require_chatgpt_plan=False,
    ):
        self.require_chatgpt_plan = require_chatgpt_plan
        self.executable = executable
        self.model = model
        self.timeout = timeout_seconds
        self.max_log_bytes = max_log_bytes

    def preflight(self):
        executable = shutil.which(self.executable)
        if executable is None:
            raise ImplementationError(
                FailureCode.CODEX_NOT_AVAILABLE, "Codex executable is unavailable"
            )
        self.resolved_executable = executable

        def inspect(*args):
            try:
                return subprocess.run(
                    [executable, *args],
                    env=minimal_environment(),
                    capture_output=True,
                    timeout=15,
                    check=False,
                    shell=False,
                )
            except (OSError, subprocess.TimeoutExpired):
                raise ImplementationError(
                    FailureCode.CODEX_NOT_AVAILABLE, "Codex inspection failed"
                ) from None

        version = inspect("--version")
        match = re.search(rb"codex-cli [0-9]+\.[0-9]+\.[0-9]+", version.stdout)
        exec_help = inspect("exec", "--help")
        global_help = inspect("--help")
        required = (
            b"--sandbox",
            b"workspace-write",
            b"--json",
            b"--output-schema",
            b"--output-last-message",
            b"--ignore-user-config",
            b"--ignore-rules",
            b"--ephemeral",
        )
        if (
            version.returncode
            or not match
            or exec_help.returncode
            or any(flag not in exec_help.stdout for flag in required)
            or b"--ask-for-approval" not in global_help.stdout
        ):
            raise ImplementationError(
                FailureCode.CODEX_NOT_AVAILABLE,
                "Installed Codex CLI does not support required safe invocation",
            )
        auth = inspect("login", "status")
        if auth.returncode:
            raise ImplementationError(
                FailureCode.CODEX_AUTH_FAILED,
                "Codex CLI authentication is required; login is never automatic",
            )
        if (
            self.require_chatgpt_plan
            and b"chatgpt" not in (auth.stdout + auth.stderr).lower()
        ):
            raise ImplementationError(
                FailureCode.CODEX_AUTH_FAILED,
                "MarketMind requires Codex ChatGPT login; API-key or unverified authentication is not accepted",
            )
        if self.model is not None and not re.fullmatch(
            r"[A-Za-z0-9][A-Za-z0-9._/-]{0,127}", self.model
        ):
            raise ImplementationError(
                FailureCode.PREFLIGHT_FAILED, "Invalid model override"
            )
        return match.group().decode()

    def execute(self, workspace, directory, prompt, *, cancellation=None):
        schema = write_json(
            directory,
            "report.schema.json",
            CodexImplementationReport.model_json_schema(),
        )
        output = Path(directory) / "codex_result.raw.json"
        write_artifact(directory, output.name, "")  # Private before CLI writes it.
        args = [
            self.resolved_executable,
            "--ask-for-approval",
            "never",
            "exec",
            "--sandbox",
            "workspace-write",
            "--ignore-user-config",
            "--ignore-rules",
            "--ephemeral",
            "--json",
            "--color",
            "never",
            "--output-schema",
            str(schema),
            "--output-last-message",
            str(output),
            "-c",
            "sandbox_workspace_write.writable_roots=[]",
            "-c",
            "sandbox_workspace_write.exclude_slash_tmp=true",
            "-c",
            "sandbox_workspace_write.exclude_tmpdir_env_var=true",
            "-c",
            "sandbox_workspace_write.network_access=false",
            "-c",
            "shell_environment_policy.experimental_use_profile=false",
            "-c",
            f'projects.{json.dumps(str(workspace))}.trust_level="untrusted"',
        ]
        if self.model:
            args += ["--model", self.model]
        args += ["-"]
        try:
            result = run_process(
                args,
                cwd=workspace,
                env=minimal_environment(),
                timeout=self.timeout,
                stdout_path=Path(directory) / "codex_events.jsonl",
                stderr_path=Path(directory) / "codex_stderr.txt",
                stdin=prompt,
                events=True,
                max_log_bytes=self.max_log_bytes,
                cancellation=cancellation,
            )
            if result.timed_out:
                raise ImplementationError(
                    FailureCode.CODEX_TIMEOUT,
                    "Codex timed out; isolated changes were not applied",
                )
            if result.interrupted:
                raise ImplementationError(
                    FailureCode.INTERRUPTED, "Codex execution was cancelled"
                )
            if result.exit_code:
                raise ImplementationError(
                    FailureCode.CODEX_EXIT_FAILURE,
                    "Codex exited unsuccessfully",
                    exit_code=result.exit_code,
                )
            if output.is_symlink() or output.stat().st_size > self.max_log_bytes:
                raise ValueError("Invalid result artifact")
            raw = output.read_text()
            reject_secrets(raw)
            report = CodexImplementationReport.model_validate_json(raw)
            write_artifact(directory, "codex_result.json", report.model_dump_json())
            return result, report
        except ImplementationError:
            raise
        except (OSError, ValueError):
            raise ImplementationError(
                FailureCode.MALFORMED_CODEX_RESULT,
                "Codex structured report was missing, malformed or unsafe",
            ) from None
        finally:
            # Never retain the raw final message, including on failed/timeout runs.
            if output.is_symlink() or output.exists():
                output.unlink()
