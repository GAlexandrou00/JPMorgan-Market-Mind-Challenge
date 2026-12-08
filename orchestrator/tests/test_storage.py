"""Prove local persistence, rollback and connection cleanup without workflow tables."""

import sqlite3

import pytest

from marketmind_orchestrator.config import load_settings
from marketmind_orchestrator.orchestrator.storage import open_storage


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setenv("MARKETMIND_STATE_DB", str(tmp_path / "nested/state.sqlite3"))
    return load_settings(env_file=None)


def test_open_creates_parent_enables_foreign_keys_and_closes(settings):
    assert not settings.state_db.parent.exists()
    with open_storage(settings) as connection:
        assert connection.execute("PRAGMA foreign_keys").fetchone() == (1,)
        assert connection.execute("SELECT name FROM sqlite_master").fetchall() == []
    assert settings.state_db.exists()
    with pytest.raises(sqlite3.ProgrammingError):
        connection.execute("SELECT 1")


def test_persistence_and_rollback(settings):
    with open_storage(settings) as connection:
        connection.execute("CREATE TABLE foundation_test (value TEXT)")
        connection.execute("INSERT INTO foundation_test VALUES (?)", ("saved",))
    with pytest.raises(RuntimeError):
        with open_storage(settings) as failed_connection:
            failed_connection.execute(
                "INSERT INTO foundation_test VALUES (?)", ("rollback",)
            )
            raise RuntimeError("synthetic failure")
    with pytest.raises(sqlite3.ProgrammingError):
        failed_connection.execute("SELECT 1")
    with open_storage(settings) as connection:
        assert connection.execute("SELECT value FROM foundation_test").fetchall() == [
            ("saved",)
        ]
