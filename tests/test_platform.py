import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from orion.backup import snapshot
from orion.config import Settings
from orion.core import Core
from orion.events import EventBus
from orion.memory import Memory


class PlatformTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root / "data.sqlite3"
        self.memory = Memory(self.path)
        self.now = datetime(2027, 1, 1, 6, tzinfo=timezone.utc)
        self.core = Core(self.memory, clock=lambda: self.now)

    def test_event_after_commit(self):
        seen = []
        self.core.events.subscribe(lambda event: seen.append((event, self.memory.get("x"))))
        self.assertTrue(self.core.execute("remember x private").ok)
        event, value = seen[0]
        self.assertEqual(value, "private")
        self.assertEqual(event.action, "remember")
        self.assertNotIn("private", repr(event))

    def test_subscriber_failure_isolated(self):
        def broken(event):
            raise RuntimeError("subscriber failed")
        seen = []
        self.core.events.subscribe(broken)
        self.core.events.subscribe(seen.append)
        self.assertTrue(self.core.execute("remember x value").ok)
        self.assertEqual(len(seen), 1)
        self.assertEqual(self.core.events.failures, 1)

    def test_no_event_after_rollback(self):
        seen = []
        self.core.events.subscribe(seen.append)
        with self.memory.transaction() as store:
            store.db.execute("CREATE TRIGGER reject_audit BEFORE INSERT ON audit BEGIN SELECT RAISE(ABORT, 'test'); END")
        self.assertEqual(self.core.execute("remember x v").code, "storage_error")
        self.assertEqual(seen, [])
        self.assertIsNone(self.memory.get("x"))

    def test_plugin_disable(self):
        core = Core(self.memory, plugins={"health"})
        self.assertEqual(core.execute("due").code, "plugin_disabled")
        self.assertNotIn("remind ISO", core.execute("help").text)
        self.assertEqual(core.execute("plugins").text, "health")
        self.assertTrue(core.execute("health").ok)

    def test_invalid_plugin(self):
        with self.assertRaises(ValueError):
            Core(self.memory, plugins={"os.system"})

    def test_configuration(self):
        path = self.root / "config.json"
        path.write_text('{"permissions":["read"],"plugins":[],"poll_seconds":2}', encoding="utf-8")
        cfg = Settings.load(path)
        self.assertEqual(cfg.permissions, {"read"})
        self.assertEqual(cfg.plugins, set())
        self.assertEqual(cfg.poll_seconds, 2)
        for raw in ('{"permissions":["shell"]}', '{"poll_seconds":true}', '{"poll_seconds":0}', '{"plugins":"health"}', '{"unknown":1}', '{"plugins":[],"plugins":["health"]}'):
            path.write_text(raw, encoding="utf-8")
            with self.assertRaises(ValueError):
                Settings.load(path)

    def test_due_timezone_and_ack(self):
        self.assertTrue(self.core.execute("remind 2027-01-01T09:00:00+03:00 First").ok)
        self.assertTrue(self.core.execute("remind 2027-01-01T09:00:01+03:00 Second").ok)
        fresh = Core(Memory(self.path), clock=lambda: self.now)
        self.assertIn("First", fresh.execute("due").text)
        self.assertNotIn("Second", fresh.execute("due").text)
        self.assertFalse(fresh.execute("reminder-ack 2").ok)
        self.assertTrue(fresh.execute("reminder-ack 1").ok)
        self.assertFalse(fresh.execute("reminder-ack 1").ok)
        self.assertEqual(fresh.execute("due").text, "(empty)")
        self.assertIn("Second", fresh.execute("reminders").text)

    def test_reminder_validation_and_permissions(self):
        for command in ("remind 2027-01-01T09:00 First", "remind nonsense First", "remind 2027-01-01T09:00:00Z", "reminder-ack 0", "reminder-delete 1"):
            self.assertFalse(self.core.execute(command).ok)
        self.core.execute("remind 2027-01-01T09:00:00Z First")
        reader = Core(self.memory, frozenset({"read"}))
        self.assertEqual(reader.execute("reminder-delete 1 --confirm").code, "permission_denied")
        self.assertEqual(reader.execute("reminder-ack 1").code, "permission_denied")
        self.assertTrue(self.core.execute("reminder-delete 1 --confirm").ok)

    def test_watcher_poll_is_read_only(self):
        self.core.execute("remind 2027-01-01T06:00:00Z First")
        seen = []
        self.core.events.subscribe(seen.append)
        with self.memory.transaction() as store:
            before = store.db.execute("SELECT count(*) FROM audit").fetchone()[0]
        for _ in range(3):
            self.assertIn("First", self.core.poll_due().text)
        with self.memory.transaction() as store:
            self.assertEqual(store.db.execute("SELECT count(*) FROM audit").fetchone()[0], before)
        self.assertEqual(seen, [])
        self.assertEqual(Core(self.memory, frozenset()).poll_due().code, "permission_denied")
        self.assertEqual(Core(self.memory, plugins=set()).poll_due().code, "plugin_disabled")

    def test_read_transaction_enforced(self):
        with self.assertRaises(sqlite3.OperationalError):
            with self.memory.read_transaction() as store:
                store.put("x", "forbidden")
        self.assertIsNone(self.memory.get("x"))

    def test_backup_rejects_wrong_columns(self):
        bad = self.root / "wrong.sqlite3"
        with closing(sqlite3.connect(bad)) as db, db:
            db.execute("CREATE TABLE notes(wrong TEXT)")
            db.execute("CREATE TABLE audit(wrong TEXT)")
        destination = self.root / "new.sqlite3"
        with self.assertRaises(sqlite3.DatabaseError):
            snapshot(bad, destination)
        self.assertFalse(destination.exists())

    def test_watch_foreground_loop(self):
        from contextlib import redirect_stdout
        from io import StringIO
        from unittest.mock import patch
        from orion.__main__ import main
        self.core.execute("remind 2000-01-01T00:00:00Z Old reminder")
        output = StringIO()
        with redirect_stdout(output), patch("orion.__main__.time.sleep", side_effect=[None, KeyboardInterrupt]):
            self.assertEqual(main(["--db", str(self.path), "--watch"]), 0)
        self.assertEqual(output.getvalue().count("Old reminder"), 1)
        self.assertIn("Old reminder", Core(self.memory).execute("due").text)

    def test_health(self):
        self.assertIn("database=ok schema=3", self.core.execute("health").text)

    def test_v1_migration(self):
        path = self.root / "legacy.sqlite3"
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("CREATE TABLE notes(key TEXT PRIMARY KEY,value TEXT NOT NULL)")
            db.execute("INSERT INTO notes VALUES ('old','saved')")
            db.execute("CREATE TABLE audit(id INTEGER PRIMARY KEY, at TEXT DEFAULT CURRENT_TIMESTAMP, action TEXT NOT NULL,outcome TEXT NOT NULL)")
            db.execute("CREATE TABLE tasks(id INTEGER PRIMARY KEY AUTOINCREMENT,title TEXT NOT NULL,done INTEGER NOT NULL DEFAULT 0)")
            db.execute("INSERT INTO tasks(title) VALUES ('old task')")
            db.execute("PRAGMA user_version=1")
        core = Core(Memory(path))
        self.assertEqual(core.execute("recall old").text, "saved")
        self.assertIn("old task", core.execute("tasks").text)
        self.assertTrue(core.execute("remind 2027-01-01T09:00:00Z New").ok)

    def test_backup_and_recovery(self):
        self.core.execute("remember x retained")
        self.core.execute("task-add task")
        self.core.execute("remind 2027-01-01T09:00:00Z reminder")
        backup = self.root / "backup.sqlite3"
        recovered = self.root / "recovered.sqlite3"
        snapshot(self.path, backup)
        self.core.execute("remember x changed")
        snapshot(backup, recovered)
        core = Core(Memory(recovered))
        self.assertEqual(core.execute("recall x").text, "retained")
        self.assertIn("task", core.execute("tasks").text)
        self.assertIn("reminder", core.execute("reminders").text)
        with self.assertRaises(FileExistsError):
            snapshot(backup, self.path)
        self.assertEqual(self.core.execute("recall x").text, "changed")

    def test_invalid_backup(self):
        invalid = self.root / "bad.sqlite3"
        invalid.write_bytes(b"not sqlite")
        destination = self.root / "new.sqlite3"
        with self.assertRaises(sqlite3.DatabaseError):
            snapshot(invalid, destination)
        self.assertFalse(destination.exists())

    def cli(self, *args):
        return subprocess.run([sys.executable, "-m", "orion", *map(str,args)],
                              capture_output=True, text=True, encoding="utf-8",
                              env={**os.environ, "PYTHONUTF8":"1"}, timeout=20)

    def test_cli_config_restricts(self):
        config = self.root / "config.json"
        config.write_text('{"permissions":["read"],"plugins":[]}', encoding="utf-8")
        r = self.cli("--db", self.path, "--config", config, "--command", "remember x value", "--json")
        self.assertEqual(r.returncode, 1)
        self.assertEqual(json.loads(r.stdout)["code"], "permission_denied")

    def test_cli_backup_recovery(self):
        backup = self.root / "backup.sqlite3"
        recovered = self.root / "recovered.sqlite3"
        self.core.execute("remember x retained")
        self.assertEqual(self.cli("--db", self.path, "--backup", backup).returncode, 0)
        self.assertEqual(self.cli("--db", recovered, "--recover-from", backup).returncode, 0)
        self.assertEqual(self.cli("--db", recovered, "--recover-from", backup).returncode, 1)
        self.assertEqual(self.cli("--db", recovered, "--command", "recall x").stdout.strip(), "retained")

    def test_watch_rejects_disabled_plugin(self):
        config = self.root / "config.json"
        config.write_text('{"plugins":[]}', encoding="utf-8")
        result = self.cli("--db", self.path, "--config", config, "--watch")
        self.assertEqual(result.returncode, 1)
        self.assertIn("Plugin disabled", result.stdout)


if __name__ == "__main__":
    unittest.main()
