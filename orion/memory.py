"""SQLite persistence, schema migration and atomic command transactions."""
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

SCHEMA_VERSION = 2
AUDIT_LIMIT = 1000
PAGE_LIMIT = 50


class Store:
    """Operations on one active transaction; not shared across requests."""
    def __init__(self, db):
        self.db = db

    def put(self, key, value):
        self.db.execute("INSERT INTO notes(key,value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, value))

    def get(self, key):
        row = self.db.execute("SELECT value FROM notes WHERE key=?", (key,)).fetchone()
        return row[0] if row else None

    def keys(self, limit=PAGE_LIMIT + 1):
        return [r[0] for r in self.db.execute("SELECT key FROM notes ORDER BY key LIMIT ?", (limit,))]

    def search(self, query, limit=PAGE_LIMIT + 1):
        return [r[0] for r in self.db.execute(
            "SELECT key FROM notes WHERE instr(fold(key), ?) > 0 OR instr(fold(value), ?) > 0 ORDER BY key LIMIT ?",
            (query.casefold(), query.casefold(), limit))]

    def delete(self, key):
        return self.db.execute("DELETE FROM notes WHERE key=?", (key,)).rowcount == 1

    def task_add(self, title):
        return self.db.execute("INSERT INTO tasks(title) VALUES (?)", (title,)).lastrowid

    def tasks(self, state):
        if state == "all":
            return self.db.execute("SELECT id,title,done FROM tasks ORDER BY id LIMIT ?", (PAGE_LIMIT + 1,)).fetchall()
        return self.db.execute("SELECT id,title,done FROM tasks WHERE done=? ORDER BY id LIMIT ?", (int(state == "done"), PAGE_LIMIT + 1)).fetchall()

    def task_done(self, task_id):
        return self.db.execute("UPDATE tasks SET done=1 WHERE id=? AND done=0", (task_id,)).rowcount == 1

    def task_delete(self, task_id):
        return self.db.execute("DELETE FROM tasks WHERE id=?", (task_id,)).rowcount == 1

    def reminder_add(self, due, title):
        return self.db.execute("INSERT INTO reminders(due,title) VALUES (?,?)", (due,title)).lastrowid

    def reminders(self, due=None):
        if due is None:
            return self.db.execute("SELECT id,due,title,ack FROM reminders WHERE ack=0 ORDER BY due,id LIMIT ?", (PAGE_LIMIT+1,)).fetchall()
        return self.db.execute("SELECT id,due,title,ack FROM reminders WHERE ack=0 AND due<=? ORDER BY due,id LIMIT ?", (due,PAGE_LIMIT+1)).fetchall()

    def reminder_ack(self, i, now):
        return self.db.execute("UPDATE reminders SET ack=1 WHERE id=? AND ack=0 AND due<=?", (i,now)).rowcount == 1

    def reminder_delete(self, i):
        return self.db.execute("DELETE FROM reminders WHERE id=?", (i,)).rowcount == 1

    def health(self):
        return self.db.execute("PRAGMA quick_check").fetchall() == [("ok",)]

    def audit(self, action, outcome):
        self.db.execute("INSERT INTO audit(action,outcome) VALUES (?,?)", (action, outcome))
        self.db.execute("DELETE FROM audit WHERE id <= (SELECT id FROM audit ORDER BY id DESC LIMIT 1 OFFSET ?)", (AUDIT_LIMIT,))


class Memory:
    def __init__(self, path):
        self.path = Path(path).expanduser()
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with self.transaction() as store:
            db = store.db
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version > SCHEMA_VERSION:
                raise sqlite3.DatabaseError("Unsupported newer schema")
            if version == 0:
                db.execute("CREATE TABLE IF NOT EXISTS notes (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
                db.execute("CREATE TABLE IF NOT EXISTS audit (id INTEGER PRIMARY KEY, at TEXT DEFAULT CURRENT_TIMESTAMP, action TEXT NOT NULL, outcome TEXT NOT NULL)")
                db.execute("CREATE TABLE IF NOT EXISTS tasks (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, done INTEGER NOT NULL DEFAULT 0 CHECK(done IN (0,1)))")
                db.execute("PRAGMA user_version = 1")
            if version < 2:
                db.execute("CREATE TABLE IF NOT EXISTS reminders (id INTEGER PRIMARY KEY AUTOINCREMENT, due TEXT NOT NULL, title TEXT NOT NULL, ack INTEGER NOT NULL DEFAULT 0 CHECK(ack IN (0,1)))")
                db.execute("CREATE INDEX IF NOT EXISTS reminders_due ON reminders(ack,due,id)")
                db.execute("PRAGMA user_version = 2")

    def connect(self):
        db = sqlite3.connect(self.path, timeout=5)
        db.create_function("fold", 1, lambda value: value.casefold() if isinstance(value, str) else "")
        return db

    @contextmanager
    def transaction(self):
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            yield Store(db)

    @contextmanager
    def read_transaction(self):
        """Read snapshot for internal monitoring; enforce query-only on connection."""
        with closing(self.connect()) as db, db:
            db.execute("PRAGMA query_only=ON")
            db.execute("BEGIN")
            yield Store(db)

    # Compatibility helpers for local Python callers; Core is the policy boundary.
    def put(self, key, value):
        with self.transaction() as store:
            store.put(key, value)

    def get(self, key):
        with self.transaction() as store:
            return store.get(key)

    def keys(self):
        with self.transaction() as store:
            return store.keys(-1)

    def delete(self, key):
        with self.transaction() as store:
            return store.delete(key)

    def audit(self, action, outcome):
        with self.transaction() as store:
            store.audit(action, outcome)
