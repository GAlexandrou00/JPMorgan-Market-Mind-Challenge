"""Check configuration precedence, path handling and read-only loading."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from marketmind_orchestrator.config import PROJECT_ROOT, Settings, load_settings
from marketmind_orchestrator.errors import MarketMindError


def test_defaults_need_no_key_and_create_no_state():
    settings = load_settings(env_file=None)
    assert settings.openai_api_key is None
    assert settings.forecasting_repo == PROJECT_ROOT / ".state/research-workspace"
    assert settings.state_db == PROJECT_ROOT / ".state/orchestrator.sqlite3"
    with pytest.raises(MarketMindError, match="OPENAI_API_KEY"):
        settings.require_api_key()


def test_environment_paths_expand_and_loading_does_not_write(tmp_path, monkeypatch):
    monkeypatch.setenv("MARKETMIND_FORECASTING_REPO", str(tmp_path / "forecasting"))
    monkeypatch.setenv("MARKETMIND_STATE_DB", str(tmp_path / "state/database.sqlite3"))
    monkeypatch.setenv("MARKETMIND_LOG_LEVEL", "debug")
    repo = tmp_path / "forecasting"
    repo.mkdir()
    marker = repo / "untouched.txt"
    marker.write_text("preserve me")
    before = marker.stat()
    settings = load_settings(env_file=None)
    assert settings.forecasting_repo == repo
    assert settings.state_db == tmp_path / "state/database.sqlite3"
    assert settings.log_level == "DEBUG"
    assert marker.read_text() == "preserve me"
    assert marker.stat().st_mtime_ns == before.st_mtime_ns
    assert list(repo.iterdir()) == [marker]
    assert not settings.state_db.parent.exists()


def test_dotenv_precedence_blank_defaults_and_secret_redaction(tmp_path, monkeypatch):
    dotenv = tmp_path / ".env"
    dotenv.write_text(
        "OPENAI_API_KEY=synthetic-test-value\n"
        "MARKETMIND_FORECASTING_REPO=\n"
        "MARKETMIND_STATE_DB=\n"
        "MARKETMIND_LOG_LEVEL=WARNING\n"
    )
    monkeypatch.setenv("MARKETMIND_LOG_LEVEL", "ERROR")
    settings = load_settings(env_file=dotenv)
    assert settings.log_level == "ERROR"
    assert settings.forecasting_repo == PROJECT_ROOT / ".state/research-workspace"
    assert settings.state_db == PROJECT_ROOT / ".state/orchestrator.sqlite3"
    assert settings.require_api_key() == "synthetic-test-value"
    assert "synthetic-test-value" not in repr(settings)
    assert "synthetic-test-value" not in settings.model_dump_json()


def test_relative_paths_and_invalid_level(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("MARKETMIND_STATE_DB", "local/state.sqlite3")
    assert load_settings(env_file=None).state_db == tmp_path / "local/state.sqlite3"
    monkeypatch.setenv("MARKETMIND_LOG_LEVEL", "invalid")
    with pytest.raises(ValidationError):
        load_settings(env_file=None)


def test_home_expansion(monkeypatch):
    monkeypatch.setenv("MARKETMIND_FORECASTING_REPO", "~/marketmind-test-path")
    monkeypatch.setenv("MARKETMIND_STATE_DB", "~/marketmind-test-state/test.sqlite3")
    settings = load_settings(env_file=None)
    assert settings.forecasting_repo == Path.home() / "marketmind-test-path"
    assert settings.state_db == Path.home() / "marketmind-test-state/test.sqlite3"


def test_forecast_python_preserves_virtual_environment_symlink(tmp_path):
    interpreter = tmp_path / "venv/bin/python"
    interpreter.parent.mkdir(parents=True)
    interpreter.symlink_to("/usr/bin/python3")
    assert Settings(forecast_python=interpreter).forecast_python == interpreter
