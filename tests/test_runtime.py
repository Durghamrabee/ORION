import importlib.util
import json
import os
import subprocess
import sys
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from orion.core import Core
from orion.memory import Memory
from orion.config import Settings
from orion.sessions import SessionManager
from orion.vault import Vault, generate_key


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.mem = Memory(self.root / "data.sqlite3")
        self.core = Core(self.mem)

    def test_policy_alias_and_help(self):
        core = Core(self.mem, denied={"remember", "due"})
        self.assertEqual(core.execute("تذكر x value").code,"permission_denied")
        self.assertNotIn("remember",core.execute("help").text)
        self.assertEqual(core.poll_due().code,"permission_denied")

    def test_config_deny(self):
        path = self.root / "config.json"
        path.write_text('{"denied_commands":["remember"]}', encoding="utf-8")
        self.assertEqual(Settings.load(path).denied, {"remember"})
        path.write_text('{"denied_commands":["unknown"]}', encoding="utf-8")
        with self.assertRaises(ValueError):
            Settings.load(path)

    def test_session_context_isolated(self):
        manager = SessionManager(self.core)
        a = manager.open({"read","write"})
        b = manager.open({"read","write"})
        manager.set_context(a,"project","one")
        manager.set_context(b,"project","two")
        snapshot = manager.context(a)
        snapshot["project"] = "changed"
        self.assertEqual(manager.context(a),{"project":"one"})
        self.assertEqual(manager.context(b),{"project":"two"})
        self.assertTrue(manager.close(a))
        with self.assertRaises(KeyError):
            manager.context(a)

    def test_session_expiry_and_capacity(self):
        clock = [0]
        manager = SessionManager(self.core,ttl=5,capacity=1,clock=lambda:clock[0])
        a = manager.open({"read"})
        with self.assertRaises(ValueError):
            manager.open({"read"})
        clock[0] = 5
        with self.assertRaises(KeyError):
            manager.execute(a,"status")
        self.assertTrue(manager.open({"read"}))

    def test_session_cannot_escalate(self):
        manager = SessionManager(Core(self.mem,{"read"},denied={"recall"}))
        sid = manager.open({"read","write","delete"})
        self.assertEqual(manager.execute(sid,"remember x value").code,"permission_denied")
        self.assertEqual(manager.execute(sid,"recall x").code,"permission_denied")
        with self.assertRaises(PermissionError):
            manager.set_context(sid,"x","value")

    def test_workflow_success_and_replay(self):
        commands = ["remember project ORION","tag-add project engineering","task-add Review"]
        key = "request_000000001"
        self.assertTrue(self.core.execute_workflow(commands,key).ok)
        fresh = Core(Memory(self.mem.path))
        self.assertEqual(fresh.execute_workflow(commands,key).code,"replayed")
        self.assertEqual(fresh.execute_workflow(["task-add Different"],key).code,"conflict")
        self.assertIn("open_tasks=1",fresh.execute("stats").text)
        self.assertEqual(fresh.execute("tag-find ENGINEERING").text,"project")

    def test_workflow_rollback(self):
        result = self.core.execute_workflow(["remember x value","task-done 999"],"request_000000002")
        self.assertEqual(result.code,"workflow_failed")
        self.assertIsNone(self.mem.get("x"))
        with self.mem.read_transaction() as store:
            self.assertIsNone(store.receipt("request_000000002"))
            self.assertEqual(store.audit_entries(5),[])

    def test_workflow_rejects_read_delete_and_policy_bypass(self):
        for cmd in ("recall x","forget x --confirm","vault-put x value","shell run"):
            self.assertEqual(self.core.execute_workflow([cmd]).code,"permission_denied")
        key = "request_000000003"
        self.assertTrue(self.core.execute_workflow(["task-add Task"],key).ok)
        restricted = Core(self.mem,{"read"})
        self.assertEqual(restricted.execute_workflow(["task-add Task"],key).code,"permission_denied")
        self.assertEqual(Core(self.mem,denied={"workflow"}).execute_workflow(["task-add Task"]).code,"permission_denied")

    def test_concurrent_idempotency(self):
        key = "request_000000004"
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(lambda _: self.core.execute_workflow(["task-add Once"],key), range(8)))
        self.assertEqual(sum(r.code == "ok" for r in results),1)
        self.assertEqual(sum(r.code == "replayed" for r in results),7)
        self.assertIn("open_tasks=1",self.core.execute("stats").text)

    def test_workflow_validation(self):
        for commands,key in (([],None),(["task-add x"]*21,None),(["task-add x"],"short"),([None],None)):
            self.assertFalse(self.core.execute_workflow(commands,key).ok)

    def test_tag_cascade_and_lookup(self):
        self.core.execute("remember x value")
        self.assertTrue(self.core.execute("tag-add x Engineering").ok)
        self.assertEqual(self.core.execute("tag-find engineering").text,"x")
        self.assertTrue(self.core.execute("tag-remove x ENGINEERING").ok)
        self.core.execute("tag-add x engineering")
        self.core.execute("forget x --confirm")
        self.assertEqual(self.core.execute("tag-find engineering").text,"(empty)")
        self.assertFalse(self.core.execute("tag-add x engineering").ok)

    def test_cli_workflow_replay(self):
        path = self.root / "workflow.json"
        path.write_text(json.dumps(["task-add CLI"]),encoding="utf-8")
        command = [sys.executable,"-m","orion","--db",str(self.mem.path),
                   "--workflow",str(path),"--request-id","request_cli_00001","--json"]
        results = [subprocess.run(command,capture_output=True,text=True,encoding="utf-8",
                    env={**os.environ,"PYTHONUTF8":"1"},timeout=20) for _ in range(2)]
        self.assertEqual([r.returncode for r in results],[0,0])
        self.assertEqual([json.loads(r.stdout)["code"] for r in results],["ok","replayed"])
        self.assertIn("open_tasks=1",self.core.execute("stats").text)

    def test_cli_context_and_exit(self):
        result = subprocess.run([sys.executable,"-m","orion","--db",str(self.mem.path)],
                  input="context-set project ORION\ncontext-read\nexit\n",capture_output=True,
                  text=True,encoding="utf-8",env={**os.environ,"PYTHONUTF8":"1"},timeout=20)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertIn('"project": "ORION"',result.stdout)
        self.assertIsNone(self.mem.get("project"))

    def test_context_control_rejected(self):
        manager = SessionManager(self.core)
        sid = manager.open({"read","write"})
        with self.assertRaises(ValueError):
            manager.set_context(sid,"x","a\x00b")

    @unittest.skipUnless(importlib.util.find_spec("cryptography"),"optional vault dependency")
    def test_masked_vault_input(self):
        from contextlib import redirect_stdout
        from io import StringIO
        from unittest.mock import patch
        from orion.__main__ import main
        key = self.root / "mask.key"
        generate_key(key)
        output = StringIO()
        with redirect_stdout(output), patch("builtins.input",side_effect=["vault-put x","exit"]), patch("orion.__main__.getpass.getpass",return_value="hidden_value"):
            self.assertEqual(main(["--db",str(self.mem.path),"--vault-key-file",str(key)]),0)
        self.assertNotIn("hidden_value",output.getvalue())
        self.assertEqual(Core(self.mem,vault=Vault.from_file(key)).execute("vault-get x").text,"hidden_value")

    def test_resources_and_diagnose(self):
        self.assertIn("disk_free_bytes=",self.core.execute("resources").text)
        self.assertIn("registry=ok database=ok schema=4",self.core.execute("diagnose").text)

    def test_vault_unconfigured(self):
        self.assertEqual(self.core.execute("vault-put x private").code,"vault_unavailable")

    @unittest.skipUnless(importlib.util.find_spec("cryptography"),"optional vault dependency")
    def test_vault_ciphertext_and_wrong_key(self):
        a = self.root / "a.key"
        b = self.root / "b.key"
        generate_key(a)
        generate_key(b)
        with self.assertRaises(FileExistsError):
            generate_key(a)
        core = Core(self.mem,vault=Vault.from_file(a))
        self.assertTrue(core.execute("vault-put x very_private_value").ok)
        self.assertEqual(core.execute("vault-get x").text,"very_private_value")
        with self.mem.read_transaction() as store:
            self.assertNotIn(b"very_private_value",store.vault_get("x"))
            self.assertIsNone(store.get("x"))
        self.assertNotIn(b"very_private_value",self.mem.path.read_bytes())
        wrong = Core(self.mem,vault=Vault.from_file(b))
        self.assertEqual(wrong.execute("vault-get x").code,"vault_error")
        self.assertEqual(wrong.execute("vault-put x replacement").code,"vault_error")
        self.assertEqual(core.execute("vault-get x").text,"very_private_value")
        self.assertTrue(core.execute("vault-delete x --confirm").ok)

    @unittest.skipUnless(importlib.util.find_spec("cryptography"),"optional vault dependency")
    def test_vault_swapped_ciphertext_rejected(self):
        key = self.root / "a.key"
        generate_key(key)
        core = Core(self.mem,vault=Vault.from_file(key))
        core.execute("vault-put x private")
        with self.mem.transaction() as store:
            store.vault_put("y",store.vault_get("x"))
        self.assertEqual(core.execute("vault-get y").code,"vault_error")


if __name__ == "__main__":
    unittest.main()
