"""Persistent local memory. No network access."""
import sqlite3
from contextlib import closing
from pathlib import Path


class Memory:
    def __init__(self, path):
        self.path = Path(path).expanduser()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self.connect()) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS notes (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS audit (id INTEGER PRIMARY KEY, at TEXT DEFAULT CURRENT_TIMESTAMP, action TEXT NOT NULL, outcome TEXT NOT NULL)")

    def connect(self):
        return sqlite3.connect(self.path, timeout=5)

    def put(self, key, value):
        with closing(self.connect()) as db, db:
            db.execute("INSERT INTO notes VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, value))

    def get(self, key):
        with closing(self.connect()) as db:
            row = db.execute("SELECT value FROM notes WHERE key=?", (key,)).fetchone()
            return row[0] if row else None

    def keys(self):
        with closing(self.connect()) as db:
            return [row[0] for row in db.execute("SELECT key FROM notes ORDER BY key")]

    def delete(self, key):
        with closing(self.connect()) as db, db:
            return db.execute("DELETE FROM notes WHERE key=?", (key,)).rowcount == 1

    def audit(self, action, outcome):
        with closing(self.connect()) as db, db:
            db.execute("INSERT INTO audit(action, outcome) VALUES (?, ?)", (action, outcome))
