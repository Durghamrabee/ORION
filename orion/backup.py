"""Consistent SQLite snapshots and non-destructive recovery."""
import os
import sqlite3
from contextlib import closing
from pathlib import Path

from .memory import SCHEMA_VERSION


def _validate(db):
    version = db.execute("PRAGMA user_version").fetchone()[0]
    if not 0 <= version <= SCHEMA_VERSION:
        raise sqlite3.DatabaseError("Unsupported schema")
    required = {"notes": {"key", "value"}, "audit": {"id", "at", "action", "outcome"}}
    if version >= 1:
        required["tasks"] = {"id", "title", "done"}
    if version >= 2:
        required["reminders"] = {"id", "due", "title", "ack"}
    tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if not required.keys() <= tables:
        raise sqlite3.DatabaseError("Invalid ORION database")
    for table, columns in required.items():
        # Identifiers are hardcoded above, never derived from database or user input.
        actual = {row[1] for row in db.execute(f"PRAGMA table_info({table})")}
        if not columns <= actual:
            raise sqlite3.DatabaseError("Invalid ORION table")
    if db.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
        raise sqlite3.DatabaseError("Invalid ORION database")


def snapshot(source, destination):
    """Copy a validated source to a new file. Never overwrite existing data."""
    source = Path(source).expanduser().resolve(strict=True)
    destination = Path(destination).expanduser()
    if not source.is_file():
        raise ValueError("Source must be a file")
    # Reject destination symlinks (including dangling ones) and existing files atomically.
    with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True, timeout=5)) as src:
        _validate(src)
        fd = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        os.close(fd)
        try:
            with closing(sqlite3.connect(destination, timeout=5)) as dst:
                src.backup(dst)
                _validate(dst)
        except BaseException:
            destination.unlink(missing_ok=True)
            raise
    return destination
