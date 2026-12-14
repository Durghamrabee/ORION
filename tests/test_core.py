import sqlite3
from contextlib import closing
import tempfile
import unittest
from pathlib import Path

from orion.core import Core
from orion.memory import Memory


class CoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "memory.sqlite3"
        self.memory = Memory(self.path)
        self.core = Core(self.memory)

    def test_help(self):
        self.assertIn("remember", self.core.execute("help").text)

    def test_status(self):
        self.assertTrue(self.core.execute("status").ok)

    def test_time(self):
        from datetime import datetime
        self.assertIsNotNone(datetime.fromisoformat(self.core.execute("time").text).tzinfo)

    def test_persistent_memory(self):
        self.assertTrue(self.core.execute("remember project ORION Core").ok)
        self.assertEqual(Core(Memory(self.path)).execute("recall project").text, "ORION Core")

    def test_update(self):
        self.core.execute("remember x first")
        self.core.execute("remember x second")
        self.assertEqual(self.core.execute("recall x").text, "second")

    def test_arabic_alias_and_unicode(self):
        self.assertTrue(self.core.execute("تذكر مشروع أوريون").ok)
        self.assertEqual(self.core.execute("استرجع مشروع").text, "أوريون")

    def test_missing(self):
        self.assertFalse(self.core.execute("recall unknown").ok)

    def test_sorted_keys(self):
        self.core.execute("remember z last")
        self.core.execute("remember a first")
        self.assertEqual(self.core.execute("list").text.splitlines(), ["a", "z"])

    def test_delete_requires_confirmation(self):
        self.core.execute("remember x value")
        self.assertFalse(self.core.execute("forget x").ok)
        self.assertTrue(self.core.execute("recall x").ok)
        self.assertTrue(self.core.execute("forget x --confirm").ok)
        self.assertFalse(self.core.execute("recall x").ok)

    def test_read_only(self):
        self.core.execute("remember x value")
        reader = Core(self.memory, frozenset({"read"}))
        self.assertFalse(reader.execute("remember x other").ok)
        self.assertFalse(reader.execute("forget x --confirm").ok)
        self.assertEqual(reader.execute("recall x").text, "value")
        self.assertNotIn("remember", reader.execute("help").text)

    def test_default_deny_unknown(self):
        self.assertFalse(self.core.execute("powershell Get-Process").ok)
        self.assertFalse(Core(self.memory, frozenset()).execute("status").ok)

    def test_invalid_arguments(self):
        for raw in ("", " ", "remember x", "recall", "recall x y", "status extra", "x" * 4097, None):
            with self.subTest(raw=raw):
                self.assertFalse(self.core.execute(raw).ok)

    def test_sql_injection_is_data(self):
        value = "'); DROP TABLE notes; --"
        self.assertTrue(self.core.execute("remember x " + value).ok)
        self.assertEqual(self.core.execute("recall x").text, value)

    def test_audit_no_note_content(self):
        self.core.execute("remember x secret_value")
        self.core.execute("bad secret_value")
        with closing(sqlite3.connect(self.path)) as db:
            rows = db.execute("SELECT action, outcome FROM audit ORDER BY id").fetchall()
        self.assertEqual(rows, [("remember", "ok"), ("unknown", "rejected")])

    def test_repeated_delete(self):
        self.core.execute("remember x value")
        self.assertTrue(self.core.execute("forget x --confirm").ok)
        self.assertFalse(self.core.execute("forget x --confirm").ok)


if __name__ == "__main__":
    unittest.main()
