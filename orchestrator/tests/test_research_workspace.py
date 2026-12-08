"""A working checkout must be separate and must never replace existing data."""

import importlib.util
from pathlib import Path
import subprocess

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/create_research_workspace.py"
spec = importlib.util.spec_from_file_location("create_research_workspace", SCRIPT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def test_workspace_is_independent_and_excludes_private_runtime(tmp_path, monkeypatch):
    # Identity is explicit and confined to this synthetic test process.
    monkeypatch.setenv("GIT_CONFIG_COUNT", "2")
    monkeypatch.setenv("GIT_CONFIG_KEY_0", "user.name")
    monkeypatch.setenv("GIT_CONFIG_VALUE_0", "Workspace test")
    monkeypatch.setenv("GIT_CONFIG_KEY_1", "user.email")
    monkeypatch.setenv("GIT_CONFIG_VALUE_1", "test@example.invalid")
    source = tmp_path / "archive"
    (source / "config").mkdir(parents=True)
    (source / "config/competition.yaml").write_text("rounds: 6\n")
    (source / ".env").write_text("synthetic-private-value")
    destination = tmp_path / "working"
    module.create_workspace(source, destination)
    assert (destination / ".git").is_dir() and not (source / ".git").exists()
    assert not (destination / ".env").exists()
    assert (
        subprocess.check_output(["git", "status", "--porcelain"], cwd=destination)
        == b""
    )
    assert subprocess.check_output(["git", "remote"], cwd=destination) == b""
    (destination / "config/competition.yaml").write_text("rounds: 1\n")
    assert (source / "config/competition.yaml").read_text() == "rounds: 6\n"
    with pytest.raises(ValueError, match="already exists"):
        module.create_workspace(source, destination)


def test_nested_destination_is_rejected_before_copying(tmp_path):
    with pytest.raises(ValueError, match="outside"):
        module.create_workspace(tmp_path, tmp_path / "nested")
    assert not (tmp_path / "nested").exists()
