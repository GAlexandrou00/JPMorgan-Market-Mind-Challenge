"""Explicit SQLite connection lifecycle; no application schema is created."""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager

from marketmind_orchestrator.config import Settings


@contextmanager
def open_storage(settings: Settings) -> Iterator[sqlite3.Connection]:
    """Open local storage, commit on success, roll back on error, and always close."""
    settings.state_db.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(settings.state_db, timeout=5.0)
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        with connection:
            yield connection
    finally:
        connection.close()
