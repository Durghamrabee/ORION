"""Optional SQLCipher. Never open a keyed database through plain SQLite."""

import base64
from contextlib import contextmanager
from pathlib import Path
import sqlite3


def key_from_file(path):
    if path is None:
        return None
    with Path(path).expanduser().open("rb") as stream:
        encoded = stream.read(129).strip()
    if len(encoded) != 44:
        raise ValueError("Expected a 32-byte base64 key")
    raw = base64.b64decode(encoded, altchars=b"-_", validate=True)
    if len(raw) != 32:
        raise ValueError("Invalid database key")
    return raw


@contextmanager
def database_errors(key):
    if key is None:
        yield
        return
    try:
        from sqlcipher3 import dbapi2 as cipher
    except ImportError:
        raise sqlite3.DatabaseError("Install the encryption extra") from None
    try:
        yield
    except cipher.Error as exc:
        raise sqlite3.DatabaseError("Encrypted database operation failed") from exc


def raw_key(key):
    if not isinstance(key, bytes) or len(key) != 32:
        raise ValueError("Invalid database key")
    return "x'" + key.hex() + "'"


def connect(path, key=None):
    if key is None:
        return sqlite3.connect(path, timeout=5)
    with database_errors(key):
        from sqlcipher3 import dbapi2 as cipher

        db = cipher.connect(Path(path).resolve().as_uri(), timeout=5, uri=True)
        try:
            if not db.execute("PRAGMA cipher_version").fetchone():
                raise sqlite3.DatabaseError("Missing encryption provider")
            db.execute(f'PRAGMA key="{raw_key(key)}"')
            db.execute("PRAGMA temp_store=MEMORY")
            db.execute("SELECT count(*) FROM sqlite_master").fetchone()
            return db
        except BaseException:
            db.close()
            raise
