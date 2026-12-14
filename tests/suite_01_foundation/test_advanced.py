import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from orion.core import Core
from orion.memory import AUDIT_LIMIT, Memory


class AdvancedTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "memory.sqlite3"
        self.memory = Memory(self.path)
        self.core = Core(self.memory)

    def test_unicode_search(self):
        self.core.execute("remember first Straße")
        self.core.execute("remember second أوريون")
        self.assertEqual(self.core.execute("search STRASSE").text, "first")
        self.assertEqual(self.core.execute("ابحث أوريون").text, "second")
        self.assertEqual(self.core.execute("search %").text, "(empty)")

    def test_search_pagination(self):
        with self.memory.transaction() as store:
            for i in range(55):
                store.put(f"k{i:02}", "match")
        result = self.core.execute("search match")
        self.assertEqual(len(result.text.splitlines()), 51)
        self.assertIn("more results", result.text)

    def test_control_characters_rejected(self):
        for raw in ("remember x bad\x1b[2J", "remember x a\x00b", "remember x a\nb", "remember x \ud800"):
            self.assertEqual(self.core.execute(raw).code, "invalid")

    def test_unknown_capability(self):
        with self.assertRaises(ValueError):
            Core(self.memory, frozenset({"shell"}))

    def test_registry_and_error_codes(self):
        self.assertEqual(self.core.execute("shell anything").code, "unknown_command")
        self.assertEqual(self.core.execute("recall absent").code, "not_found")
        self.assertEqual(Core(self.memory, frozenset()).execute("status").code, "permission_denied")

    def test_tasks_lifecycle_and_persistence(self):
        self.assertTrue(self.core.execute("مهمة Review ORION").ok)
        new_core = Core(Memory(self.path))
        self.assertIn("#1 [open] Review ORION", new_core.execute("tasks").text)
        self.assertTrue(new_core.execute("task-done 1").ok)
        self.assertFalse(new_core.execute("task-done 1").ok)
        self.assertEqual(new_core.execute("tasks").text, "(empty)")
        self.assertIn("#1 [done]", new_core.execute("tasks done").text)
        self.assertFalse(new_core.execute("task-delete 1").ok)
        self.assertTrue(new_core.execute("task-delete 1 --confirm").ok)
        self.assertIn("#2", new_core.execute("task-add Next").text)

    def test_task_page_without_state(self):
        with self.memory.transaction() as store:
            for i in range(52):
                store.task_add(str(i))
            store.task_done(1)
        self.assertEqual(self.core.execute("tasks 2").text, "#52 [open] 51")
        self.assertEqual(self.core.execute("المهام 2").text, self.core.execute("tasks open 2").text)
        self.assertEqual(self.core.execute("tasks all 2").text, "#51 [open] 50\n#52 [open] 51")
        for arg in ("0", "open 0", "1 2", "all 2 extra"):
            self.assertFalse(self.core.execute("tasks " + arg).ok)

    def test_task_invalid_id(self):
        for value in ("", "0", "-1", "9999999999999999999", "1.2", "١"):
            self.assertEqual(self.core.execute("task-done " + value).code, "invalid")
        self.assertFalse(self.core.execute("task-add " + "a" * 513).ok)
        self.assertFalse(self.core.execute("tasks bogus").ok)

    def test_task_permissions(self):
        self.core.execute("task-add private")
        reader = Core(self.memory, frozenset({"read"}))
        for command in ("task-add other", "task-done 1", "task-delete 1 --confirm"):
            self.assertEqual(reader.execute(command).code, "permission_denied")
        self.assertIn("[open]", reader.execute("tasks").text)

    def test_transaction_rollback_when_audit_fails(self):
        with self.memory.transaction() as store:
            store.db.execute("CREATE TRIGGER reject_audit BEFORE INSERT ON audit BEGIN SELECT RAISE(ABORT, 'test'); END")
        result = self.core.execute("remember x value")
        self.assertEqual(result.code, "storage_error")
        self.assertIsNone(self.memory.get("x"))
        self.assertEqual(self.core.execute("task-add Example").code, "storage_error")
        with self.memory.transaction() as store:
            self.assertEqual(store.tasks("all"), [])

    def test_audit_retention(self):
        with self.memory.transaction() as store:
            for _ in range(AUDIT_LIMIT + 5):
                store.audit("test", "ok")
            self.assertEqual(store.db.execute("SELECT count(*) FROM audit").fetchone()[0], AUDIT_LIMIT)

    def test_legacy_migration(self):
        legacy = Path(self.tmp.name) / "legacy.sqlite3"
        with closing(sqlite3.connect(legacy)) as db, db:
            db.execute("CREATE TABLE notes(key TEXT PRIMARY KEY, value TEXT NOT NULL)")
            db.execute("INSERT INTO notes VALUES ('old', 'preserved')")
        core = Core(Memory(legacy))
        self.assertEqual(core.execute("recall old").text, "preserved")
        self.assertTrue(core.execute("task-add New").ok)

    def test_reject_future_schema(self):
        with self.memory.transaction() as store:
            store.db.execute("PRAGMA user_version = 999")
        with self.assertRaises(sqlite3.DatabaseError):
            Memory(self.path)

    def cli(self, *args):
        return subprocess.run([sys.executable, "-m", "orion", "--db", str(self.path), *args],
                              capture_output=True, text=True, encoding="utf-8", env={**os.environ, "PYTHONUTF8": "1"}, timeout=20)

    def test_cli_json_success(self):
        result = self.cli("--command", "status", "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(json.loads(result.stdout)["ok"])

    def test_cli_json_failure(self):
        result = self.cli("--command", "invalid", "--json")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout)["code"], "unknown_command")

    def test_cli_read_only(self):
        result = self.cli("--read-only", "--command", "remember x secret", "--json")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout)["code"], "permission_denied")
        self.assertIsNone(self.memory.get("x"))

    def test_cli_requires_command_for_json(self):
        self.assertEqual(self.cli("--json").returncode, 2)

    def test_cli_version(self):
        from orion import __version__
        self.assertEqual(self.cli("--version").stdout.strip(), __version__)

    def test_terminal_sanitization(self):
        self.memory.put("legacy", "bad\x1b[2J")
        result = self.cli("--command", "recall legacy")
        self.assertEqual(result.returncode, 0)
        self.assertNotIn("\x1b", result.stdout)
        self.assertIn("\\x1b", result.stdout)


if __name__ == "__main__":
    unittest.main()
