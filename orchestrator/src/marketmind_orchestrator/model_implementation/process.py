"""Bounded subprocess groups and redacted evidence, never shell strings."""

import json
import os
import signal
import subprocess
import threading
import time
from dataclasses import dataclass
from .artifacts import redact


def minimal_environment():
    allowed = ("PATH", "HOME", "LANG", "LC_ALL", "LC_CTYPE", "CODEX_HOME")
    return {k: os.environ[k] for k in allowed if k in os.environ}


@dataclass(frozen=True)
class ProcessResult:
    exit_code: int | None
    duration_seconds: float
    timed_out: bool = False
    interrupted: bool = False


def terminate(process):
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        return
    try:
        process.wait(timeout=2)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        process.wait(timeout=2)


def scrub_value(value):
    if isinstance(value, str):
        return redact(value)
    if isinstance(value, list):
        return [scrub_value(v) for v in value]
    if isinstance(value, dict):
        return {
            k: "[REDACTED]"
            if any(s in k.lower() for s in ("password", "token", "api_key", "secret"))
            else scrub_value(v)
            for k, v in value.items()
        }
    return value


def run_process(
    argv,
    *,
    cwd,
    env,
    timeout,
    stdout_path,
    stderr_path,
    stdin=None,
    events=False,
    max_log_bytes=2_000_000,
    cancellation=None,
):
    start = time.monotonic()
    with (
        stdout_path.open("x", encoding="utf-8") as stdout,
        stderr_path.open("x", encoding="utf-8") as stderr,
    ):
        os.chmod(stdout_path, 0o600)
        os.chmod(stderr_path, 0o600)
        process = subprocess.Popen(
            list(argv),
            cwd=cwd,
            env=env,
            shell=False,
            start_new_session=True,
            stdin=subprocess.PIPE if stdin is not None else subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )

        def consume(pipe, destination, structured):
            count = 0
            private_key = False
            try:
                while raw := pipe.readline(65536):
                    text = raw.decode("utf-8", errors="replace")
                    if "-----BEGIN " in text and "PRIVATE KEY-----" in text:
                        private_key = True
                        text = "[REDACTED PRIVATE KEY]\n"
                    elif private_key:
                        if "-----END " in text:
                            private_key = False
                        continue
                    if structured:
                        try:
                            event = json.loads(text)
                            item = (
                                event.get("item", {}) if isinstance(event, dict) else {}
                            )
                            if (
                                "reasoning" in str(event.get("type", "")).lower()
                                or isinstance(item, dict)
                                and item.get("type") == "reasoning"
                            ):
                                continue
                            text = (
                                json.dumps(scrub_value(event), ensure_ascii=False)
                                + "\n"
                            )
                        except (ValueError, AttributeError):
                            text = (
                                json.dumps(
                                    {"type": "unparsed_output", "text": redact(text)}
                                )
                                + "\n"
                            )
                    else:
                        text = redact(text)
                    count += len(text.encode())
                    if count <= max_log_bytes:
                        destination.write(text)
                        destination.flush()
            finally:
                pipe.close()

        threads = [
            threading.Thread(
                target=consume, args=(process.stdout, stdout, events), daemon=True
            ),
            threading.Thread(
                target=consume, args=(process.stderr, stderr, False), daemon=True
            ),
        ]
        for thread in threads:
            thread.start()

        def feed_input():
            try:
                process.stdin.write(stdin.encode())
                process.stdin.close()
            except (BrokenPipeError, OSError):
                pass

        feeder = (
            threading.Thread(target=feed_input, daemon=True)
            if stdin is not None
            else None
        )
        if feeder is not None:
            feeder.start()
        timed_out = interrupted = False
        try:
            while process.poll() is None:
                if time.monotonic() - start >= timeout:
                    timed_out = True
                    terminate(process)
                    break
                if cancellation is not None and cancellation.is_set():
                    interrupted = True
                    terminate(process)
                    break
                time.sleep(0.02)
        except BaseException:
            terminate(process)
            raise
        finally:
            # Kill descendants left behind by a completed parent before draining pipes.
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            if feeder is not None:
                feeder.join(timeout=3)
            for thread in threads:
                thread.join(timeout=3)
            if any(thread.is_alive() for thread in threads):
                raise RuntimeError("Subprocess output did not close after termination")
        return ProcessResult(
            process.returncode, time.monotonic() - start, timed_out, interrupted
        )
