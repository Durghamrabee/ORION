"""Consistent SQLite snapshots and non-destructive recovery."""
import os
import sqlite3
from contextlib import closing
from pathlib import Path

from .schema import validate_database


def _validate(db):
    validate_database(db)


def snapshot(source, destination, *, recovery=False):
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
                if recovery and dst.execute("PRAGMA user_version").fetchone()[0]>=7:
                    with dst:
                        dst.execute("INSERT INTO agent_control VALUES (1,1) ON CONFLICT(id) DO UPDATE SET stopped=1")
                        dst.execute("UPDATE agent_jobs SET state='pending',code='reapproval_required' WHERE state='approved'")
                        if dst.execute("PRAGMA user_version").fetchone()[0]>=8:
                            dst.execute("UPDATE agent_jobs SET approval_until=''")
                        if dst.execute("PRAGMA user_version").fetchone()[0]>=9:
                            dst.execute("UPDATE runtime_state SET owner='',pid=0,heartbeat='' WHERE id=1")
                            dst.execute("UPDATE runtime_services SET enabled=0")
        except BaseException:
            destination.unlink(missing_ok=True)
            raise
    return destination
