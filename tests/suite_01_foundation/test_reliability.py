import sqlite3
import tempfile
import unittest
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from orion.core import Core
from orion.memory import Memory
from orion.backup import snapshot
from orion.scheduler import next_due


class ReliabilityTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root / "db.sqlite3"
        self.mem = Memory(self.path)
        self.now = datetime(2027, 1, 1, 12, tzinfo=timezone.utc)
        self.core = Core(self.mem, clock=lambda: self.now)

    def test_recurrence_skips_missed_occurrences(self):
        self.assertTrue(self.core.execute("remind-every 2027-01-01T09:00:00+03:00 3600 Test").ok)
        self.assertIn("Test", self.core.execute("due").text)
        self.assertTrue(self.core.execute("reminder-ack 1").ok)
        self.assertEqual(self.core.execute("due").text, "(empty)")
        self.assertIn("2027-01-01T13:00:00+00:00", self.core.execute("reminders").text)
        self.assertFalse(self.core.execute("reminder-ack 1").ok)
        fresh = Core(Memory(self.path), clock=lambda: datetime(2027,1,1,13,tzinfo=timezone.utc))
        self.assertIn("Test", fresh.execute("due").text)
        self.assertTrue(fresh.execute("reminder-ack 1").ok)

    def test_recurrence_validation(self):
        for cmd in ("remind-every 2027-01-01T00:00:00Z 59 Test",
                    "remind-every 2027-01-01T00:00:00Z 31536001 Test",
                    "remind-every bad 60 Test", "remind-every 2027-01-01T00:00:00Z 60"):
            self.assertFalse(self.core.execute(cmd).ok)
        self.assertEqual(Core(self.mem, plugins={"health"}).execute("remind-every 2027-01-01T00:00:00Z 60 Test").code,"plugin_disabled")
        self.assertEqual(Core(self.mem, {"read"}).execute("remind-every 2027-01-01T00:00:00Z 60 Test").code,"permission_denied")

    def test_next_due_arithmetic(self):
        self.assertEqual(next_due("2027-01-01T00:00:00+00:00", "2027-01-01T00:02:01+00:00", 60),
                         "2027-01-01T00:03:00+00:00")
        with self.assertRaises(ValueError):
            next_due("2027-01-01T00:00:00+00:00", "2027-01-01T00:00:00+00:00", 0)

    def test_pages(self):
        with self.mem.transaction() as store:
            for i in range(55):
                store.put(f"k{i:02}", "match")
                store.task_add(f"task{i:02}")
                store.reminder_add("2027-01-01T00:00:00+00:00", f"r{i:02}")
        for cmd, expected in (("list 2","k50"),("search-page 2 match","k50"),
                              ("tasks all 2","#51"),("reminders 2","#51"),("due 2","#51")):
            with self.subTest(cmd=cmd):
                result = self.core.execute(cmd)
                self.assertTrue(result.ok)
                self.assertTrue(result.text.startswith(expected))
                self.assertEqual(len(result.text.splitlines()),5)
        self.assertEqual(self.core.execute("list 3").text,"(empty)")
        for cmd in ("list 0","list 100001","list 1 2","search-page 0 match","tasks open -1","due a"):
            self.assertFalse(self.core.execute(cmd).ok)

    def test_task_edit_reopen(self):
        self.core.execute("task-add Original")
        self.assertTrue(self.core.execute("task-edit 1 Updated").ok)
        self.assertIn("Updated",self.core.execute("tasks").text)
        self.assertFalse(self.core.execute("task-reopen 1").ok)
        self.core.execute("task-done 1")
        self.assertTrue(self.core.execute("task-reopen 1").ok)
        self.assertIn("Updated",self.core.execute("tasks open").text)
        self.assertFalse(self.core.execute("task-edit 99 missing").ok)
        self.assertEqual(Core(self.mem, {"read"}).execute("task-edit 1 Blocked").code,"permission_denied")

    def test_audit_and_stats(self):
        self.core.execute("remember secret private_value")
        self.core.execute("task-add Example")
        audit = self.core.execute("audit 5").text
        self.assertIn("remember ok",audit)
        self.assertNotIn("private_value",audit)
        self.assertNotIn("secret",audit)
        self.assertIn("notes=1",self.core.execute("stats").text)
        self.assertIn("open_tasks=1",self.core.execute("stats").text)
        self.assertNotIn("pending_reminders",Core(self.mem, plugins=set()).execute("stats").text)
        self.assertFalse(self.core.execute("audit 101").ok)

    def test_v2_migration_and_snapshot(self):
        path = self.root / "legacy.sqlite3"
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("CREATE TABLE notes(key TEXT PRIMARY KEY,value TEXT NOT NULL)")
            db.execute("CREATE TABLE audit(id INTEGER PRIMARY KEY,at TEXT,action TEXT,outcome TEXT)")
            db.execute("CREATE TABLE tasks(id INTEGER PRIMARY KEY,title TEXT,done INTEGER)")
            db.execute("CREATE TABLE reminders(id INTEGER PRIMARY KEY,due TEXT,title TEXT,ack INTEGER)")
            db.execute("INSERT INTO reminders VALUES (1,'2027-01-01T00:00:00+00:00','old',0)")
            db.execute("PRAGMA user_version=2")
        copy = self.root / "copy.sqlite3"
        snapshot(path, copy)
        core = Core(Memory(copy),clock=lambda:self.now)
        self.assertIn("old",core.execute("due").text)
        self.assertTrue(core.execute("reminder-ack 1").ok)
        self.assertEqual(core.execute("due").text,"(empty)")
        with closing(sqlite3.connect(path)) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0],2)

    def test_corrupt_schema_rejected(self):
        broken = self.root / "broken.sqlite3"
        with closing(sqlite3.connect(broken)) as db, db:
            db.execute("CREATE TABLE notes(wrong TEXT)")
            db.execute("PRAGMA user_version=2")
        with self.assertRaises(sqlite3.DatabaseError):
            Memory(broken)
        with closing(sqlite3.connect(broken)) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0],2)

    def test_recurrence_rollback_on_audit_failure(self):
        self.core.execute("remind-every 2027-01-01T00:00:00Z 60 Test")
        with self.mem.transaction() as store:
            store.db.execute("CREATE TRIGGER reject_audit BEFORE INSERT ON audit BEGIN SELECT RAISE(ABORT,'test'); END")
        self.assertEqual(self.core.execute("reminder-ack 1").code,"storage_error")
        self.assertIn("2027-01-01T00:00:00+00:00",self.core.poll_due().text)


if __name__ == "__main__":
    unittest.main()
