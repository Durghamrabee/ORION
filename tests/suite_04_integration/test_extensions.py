from base64 import urlsafe_b64encode
from contextlib import closing
import hashlib
from importlib.util import find_spec
import json
import math
from pathlib import Path
import socket
import sqlite3
import ssl
import tempfile
from threading import Thread
from queue import Queue
import unittest
from unittest.mock import patch

from orion.adapter import dispatch
from orion.backup import snapshot, daily_backup
from orion.core import Core
from orion.engineering.analysis import pid, telemetry, report
from orion.interaction import Interaction
from orion.memory import Memory
from orion.mobile import view, serve
from orion.storage import key_from_file


class ExtensionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.file = self.root / "db.sqlite3"
        self.core = Core(Memory(self.file))

    def test_pid(self):
        design = pid(2, 4, kd=0.5, target=2)
        self.assertAlmostEqual(design["kp"], 1.25)
        self.assertAlmostEqual(design["ki"], 0.25)
        actual = pid(2, 4, 1.25, 0.25, 0.5)
        for t, y in zip(actual["time_s"], actual["response"], strict=True):
            self.assertAlmostEqual(y, 1 - math.exp(-t / 2), places=9)
        self.assertAlmostEqual(pid(1, 1, 1, 1)["response"][-1], 1 - math.exp(-8))
        self.assertGreater(pid(1, 1, 0, 4)["sampled_overshoot_percent"], 0)
        for bad in (True, 0, float("nan"), -1):
            with self.assertRaises(ValueError):
                pid(1, 1, target=bad)

    def test_export_gate(self):
        request = dict(
            protocol=1,
            method="engineering-analysis",
            tool="pid",
            inputs={"gain": 1, "tau": 1, "target": 1},
            pdf=True,
            confirmed=False,
        )
        self.assertEqual(dispatch(self.core, json.dumps(request).encode())["code"], "approval_required")
        request["confirmed"] = True
        for restricted in (
            Core(self.core.memory, {"read"}),
            Core(self.core.memory, denied={"reports"}),
        ):
            self.assertEqual(
                dispatch(restricted, json.dumps(request).encode())["code"], "permission_denied"
            )
        self.assertFalse((self.root / "reports").exists())

    @unittest.skipUnless(find_spec("reportlab") and find_spec("pypdf"), "optional PDF")
    def test_report(self):
        from pypdf import PdfReader

        path = report(self.root, pid(1, 1, 2, 1))
        page = PdfReader(path).pages[0]
        self.assertIn("PID unit step", page.extract_text())
        self.assertIn("Response", page.extract_text())

    def test_adc_sequence(self):
        rows = [
            json.dumps(dict(protocol=1, seq=n, uptime_ms=i * 100, adc_raw=i * 10))
            for i, n in enumerate([2**32 - 1, 0, 4])
        ]
        data = telemetry("\n".join(rows))
        self.assertEqual(data["sequence_discontinuities"], 1)
        self.assertEqual(data["mean"], 10)

    def test_voice_offline(self):
        import os

        actions = Interaction(self.core, voice=True)
        with (
            patch.dict(os.environ, ORION_WHISPER="model", ORION_PIPER="ar.onnx"),
            patch("orion.arabic_voice.transcribe", return_value="مرحبا") as listen,
            patch("orion.arabic_voice.speak", return_value="done") as speak,
        ):
            self.assertEqual(actions.listen(), "مرحبا")
            self.assertEqual(actions.speak("أهلا"), "done")
            listen.assert_called_once_with("model", 5)
            speak.assert_called_once_with("ar.onnx", "أهلا")

    def test_schema9_and_backup(self):
        self.core.execute("task-add Original")
        with closing(sqlite3.connect(self.file)) as db, db:
            db.execute("DROP TABLE library")
            db.execute("DROP TABLE conversation")
            db.execute("PRAGMA user_version=9")
        path = daily_backup(self.file, self.root / "backups")
        self.assertIn("Original", Core(Memory(self.file)).execute("tasks").text)
        self.core.execute("task-add Added")
        self.assertEqual(daily_backup(self.file, self.root / "backups"), path)
        self.assertNotIn("Added", Core(Memory(path)).execute("tasks").text)

    @unittest.skipUnless(find_spec("sqlcipher3"), "optional encryption")
    def test_cipher_migration_recovery(self):
        keyfile = self.root / "secret.key"
        keyfile.write_bytes(urlsafe_b64encode(b"a" * 32))
        key = key_from_file(keyfile)
        encrypted = self.root / "encrypted.sqlite3"
        self.core.execute("remember private original-secret")
        snapshot(self.file, encrypted, encrypt=True, key=key)
        self.assertEqual(self.core.memory.get("private"), "original-secret")
        self.assertNotIn(b"original-secret", encrypted.read_bytes())
        for wrong in (None, b"b" * 32):
            with self.assertRaises(sqlite3.DatabaseError):
                Memory(encrypted, key=wrong)
        secure = Core(Memory(encrypted, key=key))
        self.assertTrue(secure.execute("queue-resume --confirm").ok)
        self.assertTrue(secure.execute("remember private updated-secret").ok)
        backup = daily_backup(encrypted, self.root / "snapshots", key=key)
        self.assertNotIn(b"updated-secret", backup.read_bytes())
        target = self.root / "restored.sqlite3"
        snapshot(backup, target, key=key, recovery=True)
        new = Core(Memory(target, key=key))
        self.assertIn("stopped=1", new.execute("queue-status").text)
        self.assertEqual(new.memory.get("private"), "updated-secret")

    def test_mobile_task_import_requires_opt_in_and_replays_safely(self):
        request = {"token": "key", "view": "import-task", "title": "راجع المحاضرة", "id": "b"*32}
        self.assertFalse(view(self.core, request, "key")["ok"])
        for denied in ("task-add", "mobile", "workflow"):
            core = Core(self.core.memory, denied={denied})
            self.assertFalse(view(core, request, "key", accept_tasks=True)["ok"])
        for extra in ({"title": "hello\ntask-add another"}, {"token": "wrong"}, {"id": "x"},
                      {"title": ["test"]}, {"raw": "delete"}, {"title": "x"*201}):
            self.assertFalse(view(self.core, {**request, **extra}, "key", accept_tasks=True)["ok"])
        self.assertNotIn(request["title"], self.core.execute("tasks").text)
        self.assertTrue(view(self.core, request, "key", accept_tasks=True)["ok"])
        self.assertEqual(view(self.core, request, "key", accept_tasks=True)["text"], "replayed")
        changed = {**request, "title": "different"}
        self.assertFalse(view(self.core, changed, "key", accept_tasks=True)["ok"])
        self.assertEqual(self.core.execute("tasks").text.count(request["title"]), 1)

    def test_mobile_views(self):
        for body in (
            {"view": "tasks", "token": "wrong"},
            {"view": "task-add x", "token": "ok"},
            {"view": "tasks", "token": "ok", "confirmed": True},
        ):
            self.assertFalse(view(self.core, body, "ok")["ok"])
        self.assertFalse(
            view(Core(self.core.memory, denied={"tasks"}), {"view": "tasks", "token": "ok"}, "ok")["ok"]
        )
        with self.assertRaises(ValueError):
            serve(self.core, "0.0.0.0")

    @unittest.skipUnless(find_spec("cryptography"), "optional TLS")
    def test_pinned_session(self):
        self.core.execute("task-add Visible")
        channel = Queue()
        thread = Thread(
            target=serve,
            args=(self.core, "127.0.0.1"),
            kwargs={"announce": channel.put, "duration": 3, "port": 0},
            daemon=True,
        )
        thread.start()
        address, pin, token = channel.get(timeout=8).split()
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE
        with socket.create_connection(("127.0.0.1", int(address.split(":")[1])), timeout=4) as conn:
            with context.wrap_socket(conn) as tls:
                self.assertEqual(hashlib.sha256(tls.getpeercert(binary_form=True)).hexdigest(), pin)
                tls.sendall(json.dumps({"view": "tasks", "token": token}).encode() + b"\n")
                self.assertIn("Visible", json.loads(tls.recv(4096))["text"])
        thread.join(timeout=6)
        self.assertFalse(thread.is_alive())
