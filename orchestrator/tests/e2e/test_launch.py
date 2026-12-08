"""Actual CLI/uvicorn startup, singleton lease, loopback HTTP and shutdown."""

import os
import socket
import subprocess
import sys
import time
from urllib.request import urlopen
from .support import ROOT


def test_local_cli_launch_and_shutdown(harness):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(("MARKETMIND_", "OPENAI_", "GIT_"))
    }
    env.update(
        MARKETMIND_APP_ROOT=str(ROOT),
        MARKETMIND_FORECASTING_REPO=str(harness.repo_root),
        MARKETMIND_STATE_DB=str(harness.directory / "launch/workflow.sqlite3"),
        MARKETMIND_CODEX_EXECUTABLE=str(harness.executable),
    )
    command = [
        sys.executable,
        "-m",
        "marketmind_orchestrator.cli",
        "app",
        "--port",
        str(port),
    ]
    log = harness.directory / "launch.log"
    with log.open("w") as output:
        process = subprocess.Popen(
            command, cwd=harness.directory, env=env, stdout=output, stderr=output
        )
        try:
            deadline = time.monotonic() + 20
            while True:
                try:
                    with urlopen(f"http://127.0.0.1:{port}/", timeout=1) as response:
                        assert response.status == 200
                        assert "Continue with ChatGPT" in response.read().decode()
                    break
                except OSError:
                    if process.poll() is not None or time.monotonic() > deadline:
                        raise AssertionError(log.read_text()) from None
                    time.sleep(0.1)
            duplicate = subprocess.run(
                command[:-1] + [str(port + 1 if port < 65535 else port - 1)],
                cwd=harness.directory,
                env=env,
                capture_output=True,
                timeout=20,
            )
            assert duplicate.returncode != 0 and b"already running" in duplicate.stderr
            assert not harness.provider.calls and not harness.provider.auth_calls
        finally:
            process.terminate()
            try:
                process.wait(timeout=15)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)
    assert process.returncode is not None
    assert "Shutting down" in log.read_text()
