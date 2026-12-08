import json, os, subprocess, sys, time
from pathlib import Path
import pytest
from marketmind_orchestrator.auth.credentials import ProtectedFileCredentialStore
from .conftest import ROOT


def protected(tmp_path):
    root = tmp_path / "protected"
    root.mkdir(mode=0o700)
    file = root / "credentials.json"
    file.write_text(
        json.dumps(
            dict(
                account=dict(
                    client_id="oaiapp_synthetic",
                    credential_id="selected",
                    subject="synthetic",
                    connected=True,
                    scopes=[],
                ),
                credentials=dict(
                    access_token="PRIVATE_SYNTHETIC", refresh_token="PRIVATE_REFRESH"
                ),
            )
        )
    )
    file.chmod(0o600)
    return file


def test_protected_backend_permissions_rotation_and_metadata(tmp_path):
    file = protected(tmp_path)
    store = ProtectedFileCredentialStore(file)
    assert "access_token" not in store.metadata()
    assert store.get("selected")["access_token"] == "PRIVATE_SYNTHETIC"
    assert store.get("other") is None
    store.put("selected", {"access_token": "ROTATED_SYNTHETIC"})
    assert store.get("selected")["access_token"] == "ROTATED_SYNTHETIC"
    assert file.stat().st_mode & 0o777 == 0o600
    store.delete("selected")
    assert store.get("selected") == {}


@pytest.mark.parametrize("permission", [0o644, 0o640, 0o666, 0o400])
def test_insecure_credentials_fail_closed(tmp_path, permission):
    file = protected(tmp_path)
    file.chmod(permission)
    with pytest.raises(RuntimeError):
        ProtectedFileCredentialStore(file)


def test_credential_symlink_directory_and_token_metadata_rejected(tmp_path):
    file = protected(tmp_path)
    alias = file.parent / "alias"
    alias.symlink_to(file)
    with pytest.raises(RuntimeError):
        ProtectedFileCredentialStore(alias)
    file.parent.chmod(0o755)
    with pytest.raises(RuntimeError):
        ProtectedFileCredentialStore(file)


def test_cli_once_daemon_clean_shutdown(monitor, tmp_path):
    env = dict(
        os.environ,
        PYTHONPATH=str(ROOT / "src"),
        MARKETMIND_APP_ROOT=str(ROOT),
        MARKETMIND_FORECASTING_REPO=str(monitor.repo.root),
        MARKETMIND_STATE_DB=str(tmp_path / "worker/workflow.sqlite3"),
    )
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "marketmind_orchestrator.cli",
            "monitor-worker",
            "--once",
        ],
        env=env,
        cwd=ROOT,
        text=True,
        capture_output=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
    assert not (
        tmp_path / "worker/workflow.sqlite3"
    ).exists()  # worker has no WorkflowService
    from marketmind_orchestrator.monitoring.storage import MonitoringStore

    worker_store = MonitoringStore(tmp_path / "worker/monitoring")
    activity = worker_store.get("worker_activity")
    proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "marketmind_orchestrator.cli",
            "monitor-worker",
            "--daemon",
        ],
        env=env,
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        deadline = time.monotonic() + 30
        while worker_store.get("worker_activity") == activity:
            assert proc.poll() is None
            assert time.monotonic() < deadline, "Daemon did not record a worker cycle"
            time.sleep(0.05)
        assert proc.poll() is None
    finally:
        proc.send_signal(2)
        out, err = proc.communicate(timeout=30)
    assert proc.returncode == 0, (out, err)
    assert "PRIVATE" not in out + err
