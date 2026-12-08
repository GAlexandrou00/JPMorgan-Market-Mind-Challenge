"""Real, bounded calculator process probes; no model calls or production state."""

import errno
import json
from pathlib import Path
import platform
import sys
import time

import pytest

from marketmind_orchestrator.proposal_pipeline.compute import (
    Calculator,
    TrustedComputePort,
    CALCULATORS,
)

PROBE = """import argparse,json,os,socket,time
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--input');p.add_argument('--output');a=p.parse_args()
data=json.loads(Path(a.input).read_text())
if data.get('sleep'):time.sleep(data['sleep'])
network_denied=False
if data.get('probe_network'):
 try:socket.create_connection(('127.0.0.1',9),timeout=.1)
 except OSError as e:network_denied=e.errno in (1,13)
escape_denied=False
if data.get('probe_write'):
 try:Path(a.output).parent.parent.joinpath('outside-task.txt').write_text('should be denied')
 except OSError as e:escape_denied=e.errno in (1,13)
Path(a.output).write_text(json.dumps({'network_denied':network_denied,'escape_denied':escape_denied,'ambient_secret_present':'SYNTHETIC_SECRET' in os.environ}))
"""


def port(tmp_path, monkeypatch, *, wall=2, isolation=True):
    (tmp_path / "probe_worker.py").write_text(PROBE)
    monkeypatch.setitem(
        CALCULATORS,
        "synthetic_probe",
        Calculator(
            "synthetic_probe", "probe_worker", wall_seconds=wall, cpu_seconds=wall
        ),
    )
    return TrustedComputePort(
        sys.executable, [tmp_path], tmp_path, require_network_isolation=isolation
    )


def real_or_skip(receipt):
    if receipt["status"] == "COMPUTE_UNAVAILABLE":
        pytest.skip(
            "OS sandbox unavailable in inherited execution context; run this file through authorized outer test process"
        )


def test_registered_child_enforces_network_write_and_clean_environment(
    tmp_path, monkeypatch
):
    monkeypatch.setenv("SYNTHETIC_SECRET", "synthetic-do-not-pass-to-child")
    p = port(tmp_path, monkeypatch)
    r = p.run(
        "synthetic_probe",
        {"probe_network": True, "probe_write": True},
        tmp_path / "output",
    )
    real_or_skip(r)
    assert (
        r["status"] == "VERIFIED_NUMERICAL"
        and r["network_enforcement"] == "OS_SANDBOX_ENFORCED"
    )
    assert r["result"] == {
        "network_denied": True,
        "escape_denied": True,
        "ambient_secret_present": False,
    }
    assert not (tmp_path / "outside-task.txt").exists()


def test_child_timeout_and_cancellation_are_hard_bounded(tmp_path, monkeypatch):
    p = port(tmp_path, monkeypatch, wall=1)
    r = p.run("synthetic_probe", {"sleep": 10}, tmp_path / "timeout")
    real_or_skip(r)
    assert r["status"] == "TIMEOUT" and r["timeout"] and r["wall_seconds"] < 3
    start = time.monotonic()
    r = p.run(
        "synthetic_probe",
        {"sleep": 10},
        tmp_path / "cancelled",
        cancel_requested=lambda: time.monotonic() - start > 0.2,
    )
    assert r["status"] == "CANCELLED" and r["cancelled"] and r["wall_seconds"] < 2


def test_missing_network_enforcement_is_explicit_and_registry_is_closed(
    tmp_path, monkeypatch
):
    p = port(tmp_path, monkeypatch)
    p.sandbox = None
    r = p.run("synthetic_probe", {}, tmp_path / "unavailable")
    assert r["status"] == "COMPUTE_UNAVAILABLE"
    with pytest.raises(ValueError, match="Unregistered"):
        p.run("model-selected-shell", {}, tmp_path / "unknown")
