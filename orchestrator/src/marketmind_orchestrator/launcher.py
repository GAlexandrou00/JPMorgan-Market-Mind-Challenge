"""Mac local service ownership, without automatic analytical dispatch."""

import argparse
import fcntl
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import urllib.request

URL = "http://127.0.0.1:8765"


def identity(pid):
    result = subprocess.run(
        ["/bin/ps", "-p", str(pid), "-o", "lstart=", "-o", "command="],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        return None
    stamp = result.stdout.strip()
    # macOS rewrites the venv interpreter path after process startup. Keep
    # the start time and exact module/arguments as the durable identity.
    if " -m marketmind_orchestrator.launcher supervise" in stamp:
        prefix, module = stamp.split(" -m ", 1)
        return prefix.rsplit(None, 1)[0] + " -m " + module
    return stamp


def ready():
    try:
        with urllib.request.urlopen(URL + "/health", timeout=1) as response:
            return json.load(response) == {
                "application": "marketmind-orchestrator",
                "ready": True,
            }
    except Exception:
        return False


def owned(record):
    return bool(
        record
        and identity(record["pid"]) == record["identity"]
        and "marketmind_orchestrator.launcher supervise" in record["identity"]
    )


def supervise(repo, runtime):
    from .model_implementation.artifacts import redact

    child = subprocess.Popen(
        [
            str(repo / ".venv/bin/python"),
            "-m",
            "marketmind_orchestrator.cli",
            "app",
            "--port",
            "8765",
        ],
        cwd=repo,
        env=os.environ | {"PYTHONPATH": str(repo / "src")},
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )

    def stop(signum, frame):
        if child.poll() is None:
            child.terminate()

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    # Private, bounded log; redact provider credential patterns before persistence.
    log = runtime / "service.log"
    if log.exists() and log.stat().st_size > 5_000_000:
        log.replace(runtime / "service.previous.log")
    with log.open("a") as stream:
        os.chmod(log, 0o600)
        for line in child.stdout:
            stream.write(redact(line))
            stream.flush()
    return child.wait()


def control(repo, operation, *, open_browser=True, timeout=40):
    runtime = repo / ".state/launcher"
    runtime.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(runtime, 0o700)
    with (runtime / "control.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        state = runtime / "service.json"
        record = json.loads(state.read_text()) if state.exists() else None
        if operation == "stop":
            if owned(record):
                os.kill(record["pid"], signal.SIGTERM)
                deadline = time.monotonic() + timeout
                while owned(record) and time.monotonic() < deadline:
                    time.sleep(0.1)
                if owned(record):
                    raise RuntimeError(
                        "Service is still stopping; inspect private logs."
                    )
            state.unlink(missing_ok=True)
            return
        if not ready():
            if not owned(record):
                # Never take over or terminate another listener.
                import socket

                with socket.socket() as sock:
                    if sock.connect_ex(("127.0.0.1", 8765)) == 0:
                        raise RuntimeError(
                            "Port 8765 is occupied. Quit the existing MarketMind instance first."
                        )
                child = subprocess.Popen(
                    [
                        str(repo / ".venv/bin/python"),
                        "-m",
                        "marketmind_orchestrator.launcher",
                        "supervise",
                    ],
                    cwd=repo,
                    env=os.environ | {"PYTHONPATH": str(repo / "src")},
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    start_new_session=True,
                )
                stamp = identity(child.pid)
                if not stamp:
                    raise RuntimeError("Service did not start. Inspect launcher logs.")
                state.write_text(json.dumps({"pid": child.pid, "identity": stamp}))
                os.chmod(state, 0o600)
            deadline = time.monotonic() + timeout
            while not ready():
                if time.monotonic() >= deadline:
                    raise RuntimeError(
                        "Startup timed out. Inspect .state/launcher/service.log."
                    )
                time.sleep(0.2)
        if open_browser:
            subprocess.run(["/usr/bin/open", URL], check=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("operation", choices=["start", "stop", "supervise"])
    args = parser.parse_args()
    repo = Path.cwd()
    if not (repo / ".venv/bin/python").exists() or not (repo / "ui/templates").is_dir():
        parser.error("Launch from the MarketMind checkout with its existing venv")
    if args.operation == "supervise":
        sys.exit(supervise(repo, repo / ".state/launcher"))
    control(repo, args.operation)


if __name__ == "__main__":
    main()
