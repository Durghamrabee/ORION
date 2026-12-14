"""Consistent SQLite snapshots and non-destructive recovery."""
import os
import sqlite3
from contextlib import closing
from pathlib import Path

from .schema import validate_database
from .storage import connect, database_errors, raw_key


def _validate(db):
    validate_database(db)


def snapshot(source, destination, *, recovery=False, key=None, encrypt=False):
    """Copy a validated source to a new file. Never overwrite existing data."""
    source = Path(source).expanduser().resolve(strict=True)
    destination = Path(destination).expanduser()
    if not source.is_file():
        raise ValueError("Source must be a file")
    # Reject destination symlinks (including dangling ones) and existing files atomically.
    if encrypt and key is None:
        raise ValueError("Encryption requires a database key")
    with database_errors(key):
        fd = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        os.close(fd)
        try:
            with closing(connect(destination.resolve(), key)) as dst:
                uri = source.as_uri() + "?mode=ro"
                if key is None:
                    with closing(sqlite3.connect(uri, uri=True, timeout=5)) as src:
                        _validate(src)
                        src.backup(dst)
                else:
                    dst.execute("ATTACH DATABASE ? AS original KEY ?", (uri, "" if encrypt else raw_key(key)))
                    with dst:
                        dst.execute("BEGIN")
                        version = dst.execute("PRAGMA original.user_version").fetchone()[0]
                        dst.execute("SELECT sqlcipher_export('main','original')").fetchone()
                        dst.execute(f"PRAGMA main.user_version={version}")
                    dst.execute("DETACH DATABASE original")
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


def daily_backup(source, directory, *, key=None):
    """Snapshot on first launch each UTC day, with atomic publication."""
    import hashlib
    import secrets
    from datetime import datetime, timezone
    directory = Path(directory).expanduser()
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    source = Path(source).expanduser().resolve(strict=True)
    tag = hashlib.sha256(os.fsencode(source)).hexdigest()[:16]
    date = datetime.now(timezone.utc).date()
    target = directory / f"orion-{tag}-{date}.sqlite3"
    if target.is_file():
        return target
    temp = directory / (secrets.token_hex(16) + ".sqlite3")
    snapshot(source, temp, key=key)
    try:
        try:
            os.link(temp, target)
        except FileExistsError:
            if not target.is_file():
                raise
    finally:
        temp.unlink()
    return target
