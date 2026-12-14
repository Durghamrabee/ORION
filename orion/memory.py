"""SQLite persistence, schema migration and atomic command transactions."""
import sqlite3
import os
from contextlib import closing, contextmanager
from pathlib import Path

from .schema import SCHEMA_VERSION, validate_schema, validate_database
from .scheduler import next_due
from .storage import connect, database_errors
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

    def keys(self, limit=PAGE_LIMIT + 1, offset=0):
        return [r[0] for r in self.db.execute("SELECT key FROM notes ORDER BY key LIMIT ? OFFSET ?", (limit, offset))]

    def search(self, query, limit=PAGE_LIMIT + 1, offset=0):
        return [r[0] for r in self.db.execute(
            "SELECT key FROM notes WHERE instr(fold(key), ?) > 0 OR instr(fold(value), ?) > 0 ORDER BY key LIMIT ? OFFSET ?",
            (query.casefold(), query.casefold(), limit, offset))]

    def delete(self, key):
        return self.db.execute("DELETE FROM notes WHERE key=?", (key,)).rowcount == 1

    def task_add(self, title):
        return self.db.execute("INSERT INTO tasks(title) VALUES (?)", (title,)).lastrowid

    def tasks(self, state, offset=0):
        if state == "all":
            return self.db.execute("SELECT id,title,done FROM tasks ORDER BY id LIMIT ? OFFSET ?", (PAGE_LIMIT + 1, offset)).fetchall()
        return self.db.execute("SELECT id,title,done FROM tasks WHERE done=? ORDER BY id LIMIT ? OFFSET ?", (int(state == "done"), PAGE_LIMIT + 1, offset)).fetchall()

    def task_edit(self, i, title):
        return self.db.execute("UPDATE tasks SET title=? WHERE id=?", (title,i)).rowcount == 1

    def task_reopen(self, i):
        return self.db.execute("UPDATE tasks SET done=0 WHERE id=? AND done=1", (i,)).rowcount == 1

    def task_done(self, task_id):
        return self.db.execute("UPDATE tasks SET done=1 WHERE id=? AND done=0", (task_id,)).rowcount == 1

    def task_delete(self, task_id):
        return self.db.execute("DELETE FROM tasks WHERE id=?", (task_id,)).rowcount == 1

    def reminder_add(self, due, title, repeat_seconds=0):
        return self.db.execute("INSERT INTO reminders(due,title,repeat_seconds) VALUES (?,?,?)", (due,title,repeat_seconds)).lastrowid

    def reminders(self, due=None, offset=0):
        if due is None:
            return self.db.execute("SELECT id,due,title,ack,repeat_seconds FROM reminders WHERE ack=0 ORDER BY due,id LIMIT ? OFFSET ?", (PAGE_LIMIT+1,offset)).fetchall()
        return self.db.execute("SELECT id,due,title,ack,repeat_seconds FROM reminders WHERE ack=0 AND due<=? ORDER BY due,id LIMIT ? OFFSET ?", (due,PAGE_LIMIT+1,offset)).fetchall()

    def reminder_ack(self, i, now):
        row = self.db.execute("SELECT due,repeat_seconds FROM reminders WHERE id=? AND ack=0 AND due<=?", (i,now)).fetchone()
        if not row:
            return False
        due, interval = row
        if interval:
            try:
                future = next_due(due, now, interval)
            except (ValueError, OverflowError):
                return False
            self.db.execute("UPDATE reminders SET due=? WHERE id=?", (future,i))
        else:
            self.db.execute("UPDATE reminders SET ack=1 WHERE id=?", (i,))
        return True

    def goal(self, key):
        return self.db.execute("SELECT key,parent,title,done FROM goals WHERE key=?",(key,)).fetchone()

    def tag_add(self, key, tag):
        if self.get(key) is None:
            return False
        self.db.execute("INSERT OR IGNORE INTO note_tags(note_key,tag) VALUES (?,?)", (key,tag))
        return True

    def tag_remove(self, key, tag):
        return self.db.execute("DELETE FROM note_tags WHERE note_key=? AND tag=?", (key,tag)).rowcount == 1

    def tag_find(self, tag, offset=0):
        return [r[0] for r in self.db.execute("SELECT note_key FROM note_tags WHERE tag=? ORDER BY note_key LIMIT ? OFFSET ?", (tag,PAGE_LIMIT+1,offset))]

    def receipt(self, request_id):
        return self.db.execute("SELECT digest,step_count FROM workflow_receipts WHERE request_id=?", (request_id,)).fetchone()

    def save_receipt(self, request_id, digest, count):
        # Fail closed at capacity rather than silently forgetting idempotency.
        if self.db.execute("SELECT count(*) FROM workflow_receipts").fetchone()[0] >= 10000:
            raise sqlite3.DatabaseError("Receipt capacity reached")
        self.db.execute("INSERT INTO workflow_receipts VALUES (?,?,?)", (request_id,digest,count))

    def vault_put(self, name, token):
        self.db.execute("INSERT INTO vault_notes VALUES (?,?) ON CONFLICT(name) DO UPDATE SET ciphertext=excluded.ciphertext", (name,token))

    def vault_get(self, name):
        row = self.db.execute("SELECT ciphertext FROM vault_notes WHERE name=?", (name,)).fetchone()
        return row[0] if row else None

    def vault_delete(self, name):
        return self.db.execute("DELETE FROM vault_notes WHERE name=?", (name,)).rowcount == 1

    def audit_entries(self, limit):
        return self.db.execute("SELECT id,at,action,outcome FROM audit ORDER BY id DESC LIMIT ?", (limit,)).fetchall()

    def stats(self):
        queries = {"notes": "SELECT count(*) FROM notes",
                   "open_tasks": "SELECT count(*) FROM tasks WHERE done=0",
                   "done_tasks": "SELECT count(*) FROM tasks WHERE done=1",
                   "pending_reminders": "SELECT count(*) FROM reminders WHERE ack=0",
                   "audit_entries": "SELECT count(*) FROM audit"}
        return {key: self.db.execute(query).fetchone()[0] for key,query in queries.items()}

    def reminder_delete(self, i):
        return self.db.execute("DELETE FROM reminders WHERE id=?", (i,)).rowcount == 1

    def health(self):
        try:
            return validate_database(self.db) == SCHEMA_VERSION
        except sqlite3.DatabaseError:
            return False

    def audit(self, action, outcome):
        self.db.execute("INSERT INTO audit(action,outcome) VALUES (?,?)", (action, outcome))
        self.db.execute("DELETE FROM audit WHERE id <= (SELECT id FROM audit ORDER BY id DESC LIMIT 1 OFFSET ?)", (AUDIT_LIMIT,))


class Memory:
    def __init__(self, path, *, key=None):
        self._key = key
        self.path = Path(path).expanduser()
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        # New local data files are private by default on POSIX. Existing file
        # permissions are deliberately not changed; Windows relies on directory ACLs.
        try:
            fd=os.open(self.path,os.O_WRONLY | os.O_CREAT | os.O_EXCL,0o600)
        except FileExistsError:
            pass
        else:
            os.close(fd)
        with self.transaction() as store:
            db = store.db
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version > SCHEMA_VERSION:
                raise sqlite3.DatabaseError("Unsupported newer schema")
            if version > 0:
                validate_schema(db, version)
            if version == 0:
                tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
                if not tables <= {"notes","audit","tasks"}:
                    raise sqlite3.DatabaseError("Unrecognized legacy database")
                db.execute("CREATE TABLE IF NOT EXISTS notes (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
                db.execute("CREATE TABLE IF NOT EXISTS audit (id INTEGER PRIMARY KEY, at TEXT DEFAULT CURRENT_TIMESTAMP, action TEXT NOT NULL, outcome TEXT NOT NULL)")
                db.execute("CREATE TABLE IF NOT EXISTS tasks (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, done INTEGER NOT NULL DEFAULT 0 CHECK(done IN (0,1)))")
                db.execute("PRAGMA user_version = 1")
            if version < 2:
                db.execute("CREATE TABLE IF NOT EXISTS reminders (id INTEGER PRIMARY KEY AUTOINCREMENT, due TEXT NOT NULL, title TEXT NOT NULL, ack INTEGER NOT NULL DEFAULT 0 CHECK(ack IN (0,1)))")
                db.execute("CREATE INDEX IF NOT EXISTS reminders_due ON reminders(ack,due,id)")
                db.execute("PRAGMA user_version = 2")
            if version < 3:
                db.execute("ALTER TABLE reminders ADD COLUMN repeat_seconds INTEGER NOT NULL DEFAULT 0 CHECK(repeat_seconds BETWEEN 0 AND 31536000)")
                db.execute("PRAGMA user_version = 3")
            if version < 4:
                db.execute("CREATE TABLE note_tags (note_key TEXT NOT NULL REFERENCES notes(key) ON DELETE CASCADE, tag TEXT NOT NULL, PRIMARY KEY(note_key,tag))")
                db.execute("CREATE INDEX note_tags_lookup ON note_tags(tag,note_key)")
                db.execute("CREATE TABLE workflow_receipts (request_id TEXT PRIMARY KEY, digest TEXT NOT NULL, step_count INTEGER NOT NULL)")
                db.execute("CREATE TABLE vault_notes (name TEXT PRIMARY KEY, ciphertext BLOB NOT NULL)")
                db.execute("PRAGMA user_version = 4")
            if version < 5:
                db.execute("CREATE TABLE goals (key TEXT PRIMARY KEY, parent TEXT REFERENCES goals(key) ON DELETE RESTRICT, title TEXT NOT NULL, done INTEGER NOT NULL DEFAULT 0 CHECK(done IN (0,1)), CHECK(parent IS NULL OR parent<>key))")
                db.execute("CREATE INDEX goals_parent ON goals(parent,done)")
                db.execute("CREATE TABLE preferences (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
                db.execute("CREATE TABLE knowledge_edges (source TEXT NOT NULL REFERENCES notes(key) ON DELETE CASCADE, relation TEXT NOT NULL, target TEXT NOT NULL REFERENCES notes(key) ON DELETE CASCADE, PRIMARY KEY(source,relation,target), CHECK(source<>target))")
                db.execute("CREATE INDEX knowledge_target ON knowledge_edges(target,source)")
                db.execute("CREATE INDEX knowledge_path ON knowledge_edges(source,target)")
                db.execute("PRAGMA user_version = 5")
            if version < 6:
                db.execute("ALTER TABLE tasks ADD COLUMN priority INTEGER NOT NULL DEFAULT 3 CHECK(priority BETWEEN 1 AND 5)")
                db.execute("CREATE TABLE task_dependencies (task INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE, prerequisite INTEGER NOT NULL REFERENCES tasks(id) ON DELETE RESTRICT, PRIMARY KEY(task,prerequisite), CHECK(task<>prerequisite))")
                db.execute("CREATE INDEX task_prerequisite ON task_dependencies(prerequisite,task)")
                db.execute("CREATE TABLE episodes (id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, body TEXT NOT NULL)")
                db.execute("CREATE INDEX episodes_time ON episodes(at,id)")
                db.execute("CREATE TABLE observations (key TEXT PRIMARY KEY, value TEXT NOT NULL, at TEXT NOT NULL, expires TEXT NOT NULL)")
                db.execute("CREATE INDEX observations_expiry ON observations(expires)")
                db.execute("PRAGMA user_version = 6")
            if version < 7:
                db.execute("CREATE TABLE agent_jobs (id INTEGER PRIMARY KEY AUTOINCREMENT, request_id TEXT NOT NULL UNIQUE, priority INTEGER NOT NULL CHECK(priority BETWEEN 1 AND 5), payload TEXT NOT NULL, digest TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'pending' CHECK(state IN ('pending','approved','completed','failed','cancelled')), code TEXT NOT NULL DEFAULT 'pending')")
                db.execute("CREATE INDEX agent_jobs_ready ON agent_jobs(state,priority DESC,id)")
                db.execute("CREATE TABLE agent_control (id INTEGER PRIMARY KEY CHECK(id=1), stopped INTEGER NOT NULL CHECK(stopped IN (0,1)))")
                db.execute("INSERT INTO agent_control VALUES (1,1)")
                db.execute("PRAGMA user_version = 7")
            if version < 8:
                db.execute("ALTER TABLE agent_jobs ADD COLUMN not_before TEXT NOT NULL DEFAULT ''")
                db.execute("ALTER TABLE agent_jobs ADD COLUMN not_after TEXT NOT NULL DEFAULT ''")
                db.execute("ALTER TABLE agent_jobs ADD COLUMN approval_until TEXT NOT NULL DEFAULT ''")
                db.execute("UPDATE agent_jobs SET state='pending',code='reapproval_required' WHERE state='approved'")
                db.execute("UPDATE agent_control SET stopped=1")
                db.execute("PRAGMA user_version = 8")
            if version < 9:
                db.execute("CREATE TABLE runtime_state (id INTEGER PRIMARY KEY CHECK(id=1), owner TEXT NOT NULL DEFAULT '', pid INTEGER NOT NULL DEFAULT 0, heartbeat TEXT NOT NULL DEFAULT '', ticks INTEGER NOT NULL DEFAULT 0, jobs INTEGER NOT NULL DEFAULT 0, errors INTEGER NOT NULL DEFAULT 0)")
                db.execute("INSERT INTO runtime_state(id) VALUES (1)")
                db.execute("CREATE TABLE runtime_services (name TEXT PRIMARY KEY, enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN (0,1)))")
                db.executemany("INSERT INTO runtime_services(name) VALUES (?)",[(n,) for n in ('queue','reminders','probe')])
                db.execute("CREATE TABLE devices (name TEXT PRIMARY KEY, capabilities TEXT NOT NULL, label TEXT NOT NULL)")
                db.execute("CREATE TABLE local_tools (name TEXT PRIMARY KEY, target TEXT NOT NULL)")
                db.execute("PRAGMA user_version = 9")
            if version < 10:
                db.execute("""CREATE TABLE IF NOT EXISTS library (
                    name TEXT NOT NULL, seq INTEGER NOT NULL, location TEXT NOT NULL,
                    body TEXT NOT NULL, model TEXT NOT NULL, vector BLOB,
                    PRIMARY KEY(name,seq))""")
                db.execute("""CREATE TABLE IF NOT EXISTS conversation (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT DEFAULT CURRENT_TIMESTAMP,
                    speaker TEXT NOT NULL, body TEXT NOT NULL)""")
                db.execute("PRAGMA user_version=10")
            validate_schema(db, SCHEMA_VERSION)

    def connect(self):
        db = connect(self.path, self._key)
        db.execute("PRAGMA foreign_keys=ON")
        db.create_function("fold", 1, lambda value: value.casefold() if isinstance(value, str) else "")
        return db

    @contextmanager
    def transaction(self):
        with database_errors(self._key), closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            yield Store(db)

    @contextmanager
    def read_transaction(self):
        """Read snapshot for internal monitoring; enforce query-only on connection."""
        with database_errors(self._key), closing(self.connect()) as db, db:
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
