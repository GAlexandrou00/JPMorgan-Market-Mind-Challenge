"""Allowlisted subprocess calculator port with explicit enforcement evidence."""

from __future__ import annotations
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import signal
import subprocess
import time
from .contracts import canonical, digest, now
from .store import scoped_path


@dataclass(frozen=True)
class Calculator:
    calculator_id: str
    module: str
    version: str = "1"
    wall_seconds: int = 120
    cpu_seconds: int = 120
    memory_bytes: int = 2 * 1024**3


CALCULATORS = {
    "question_reproduction": Calculator(
        "question_reproduction", "marketmind_orchestrator.proposal_pipeline.compute_worker"
    ),
    "allocation_proposal": Calculator(
        "allocation_proposal",
        "marketmind_orchestrator.proposal_pipeline.allocation_worker",
        wall_seconds=180,
        cpu_seconds=180,
    ),
}


class TrustedComputePort:
    def __init__(
        self,
        interpreter,
        source_roots,
        artifact_root,
        *,
        require_network_isolation=True,
    ):
        self.interpreter = Path(
            interpreter
        ).absolute()  # Preserve the virtualenv entry path.
        if not self.interpreter.is_file():
            raise ValueError("Trusted interpreter missing")
        self.interpreter_hash = hashlib.sha256(
            self.interpreter.read_bytes()
        ).hexdigest()
        self.interpreter_target = str(self.interpreter.resolve())
        self.roots = tuple(Path(p).resolve() for p in source_roots)
        self.root = Path(artifact_root).resolve()
        self.require_network_isolation = require_network_isolation
        self.sandbox = (
            Path("/usr/bin/sandbox-exec")
            if platform.system() == "Darwin" and Path("/usr/bin/sandbox-exec").exists()
            else None
        )

    def _limits(self, calc):
        def apply():
            resource.setrlimit(
                resource.RLIMIT_CPU, (calc.cpu_seconds, calc.cpu_seconds + 1)
            )
            resource.setrlimit(
                resource.RLIMIT_FSIZE, (128 * 1024 * 1024, 128 * 1024 * 1024)
            )
            resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
            if platform.system() != "Darwin":
                resource.setrlimit(
                    resource.RLIMIT_AS, (calc.memory_bytes, calc.memory_bytes)
                )

        return apply

    def run(self, calculator_id, input_dict, output_dir, *, cancel_requested=None):
        if calculator_id not in CALCULATORS:
            raise ValueError("Unregistered calculator")
        calc = CALCULATORS[calculator_id]
        if (
            hashlib.sha256(self.interpreter.read_bytes()).hexdigest()
            != self.interpreter_hash
            or str(self.interpreter.resolve()) != self.interpreter_target
        ):
            raise ValueError("Trusted interpreter drift")
        out = scoped_path(self.root, Path(output_dir).absolute())
        if out.exists() and any(out.iterdir()):
            raise ValueError("Calculator requires fresh output directory")
        out.mkdir(parents=True, exist_ok=True, mode=0o700)
        src = out / "input.json"
        result = out / "result.json"
        src.write_bytes(canonical(input_dict))
        src.chmod(0o600)
        env = {
            "PATH": "/usr/bin:/bin",
            "PYTHONPATH": os.pathsep.join(str(r) for r in self.roots),
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONNOUSERSITE": "1",
            "LANG": "C.UTF-8",
            "OMP_NUM_THREADS": "1",
            "OPENBLAS_NUM_THREADS": "1",
            "MKL_NUM_THREADS": "1",
            "TMPDIR": str(out),
        }
        argv = [
            str(self.interpreter),
            "-m",
            calc.module,
            "--input",
            str(src),
            "--output",
            str(result),
        ]
        enforcement = "UNAVAILABLE"
        if self.sandbox:
            # No network and no writes except this calculator's private output directory.
            escaped = str(out).replace("\\", "\\\\").replace('"', '\\"')
            profile = f'(version 1)(allow default)(deny network*)(deny file-write*)(allow file-write* (subpath "{escaped}") (literal "/dev/null"))'
            argv = [str(self.sandbox), "-p", profile, *argv]
            enforcement = "OS_SANDBOX_REQUESTED"
        elif self.require_network_isolation:
            return {
                "status": "COMPUTE_UNAVAILABLE",
                "reason": "OS network/write isolation unavailable",
                "network_enforcement": "UNAVAILABLE",
            }
        start = now()
        before = time.monotonic()
        cancelled = False
        timeout = False
        process = subprocess.Popen(
            argv,
            cwd=out,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            preexec_fn=self._limits(calc),
            start_new_session=True,
        )
        try:
            while True:
                remaining = calc.wall_seconds - (time.monotonic() - before)
                cancelled = bool(cancel_requested and cancel_requested())
                if remaining <= 0 or cancelled:
                    timeout = remaining <= 0
                    # This port owns this newly created process group only.
                    try:
                        os.killpg(process.pid, signal.SIGTERM)
                    except ProcessLookupError:
                        pass
                    try:
                        stdout, stderr = process.communicate(timeout=1)
                    except subprocess.TimeoutExpired:
                        try:
                            os.killpg(process.pid, signal.SIGKILL)
                        except ProcessLookupError:
                            pass
                        stdout, stderr = process.communicate()
                    break
                try:
                    stdout, stderr = process.communicate(timeout=min(0.2, remaining))
                    break
                except subprocess.TimeoutExpired:
                    continue
        finally:
            if process.poll() is None:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait()
        code = process.returncode
        # Deterministic diagnostics are bounded and private. A calculator defect
        # is not evidence that the enforcing OS capability is unavailable.
        for label, body in (("stdout", stdout), ("stderr", stderr)):
            path = out / (label + ".txt")
            path.write_bytes(body[:65536])
            path.chmod(0o600)
        sandbox_denied = bool(
            self.sandbox
            and code != 0
            and any(
                marker in stderr
                for marker in (
                    b"sandbox-exec:",
                    b"sandbox_apply:",
                    b"failed to initialize sandbox",
                )
            )
        )
        receipt = {
            "calculator_id": calculator_id,
            "calculator_version": calc.version,
            "input_hash": digest(input_dict),
            "interpreter_entry": str(self.interpreter),
            "interpreter_target": self.interpreter_target,
            "interpreter_hash": self.interpreter_hash,
            "environment_hash": digest(env),
            "started_at": start,
            "completed_at": now(),
            "wall_seconds": time.monotonic() - before,
            "argv": argv,
            "exit_code": code,
            "timeout": timeout,
            "cancelled": cancelled,
            "stdout_hash": hashlib.sha256(stdout).hexdigest(),
            "stderr_hash": hashlib.sha256(stderr).hexdigest(),
            "network_enforcement": enforcement,
            "resource_limits": {
                "wall_seconds": calc.wall_seconds,
                "cpu_seconds": calc.cpu_seconds,
                "address_space_enforced": platform.system() != "Darwin",
            },
            "diagnostics": {
                "stdout_bytes": len(stdout),
                "stderr_bytes": len(stderr),
                "retained_prefix_limit": 65536,
                "directory": str(out),
                "untrusted_advisory_only": True,
            },
            "status": "VERIFIED_NUMERICAL"
            if code == 0 and result.is_file()
            else "COMPUTE_UNAVAILABLE"
            if sandbox_denied
            else "FAILED",
        }
        if cancelled:
            receipt["status"] = "CANCELLED"
        elif timeout:
            receipt["status"] = "TIMEOUT"
        if receipt["status"] == "VERIFIED_NUMERICAL":
            receipt["result"] = json.loads(result.read_text())
            receipt["result_hash"] = digest(receipt["result"])
            receipt["network_enforcement"] = (
                "OS_SANDBOX_ENFORCED" if self.sandbox else "NOT_ENFORCED"
            )
            if not self.sandbox:
                receipt["status"] = "CONDITIONAL_DIAGNOSTIC"
        return receipt
