import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path
from orion.core import Core
from orion.memory import Memory
from orion.adapter import dispatch
from orion.backup import snapshot


class ExpansionTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"db.sqlite3"
        self.now=datetime(2027,1,1,tzinfo=timezone.utc)
        self.core=Core(Memory(self.path),clock=lambda:self.now)

    def approve(self,i=1):
        r=self.core.execute(f"queue-review {i}")
        return self.core.execute(f"queue-approve {i} "+r.text.split("Fingerprint: ")[-1])

    def test_scheduled_window(self):
        self.assertTrue(self.core.execute('queue-schedule 5 request_timed_001 2027-01-01T01:00:00Z 2027-01-01T02:00:00Z ["task-add Future"]').ok)
        self.assertTrue(self.approve().ok)
        self.core.execute("queue-resume --confirm")
        self.assertEqual(self.core.execute("queue-run").code,"idle")
        self.now+=timedelta(hours=1)
        self.assertEqual(self.core.execute("queue-run").code,"job_completed")
        self.assertIn("Future",self.core.execute("tasks").text)

    def test_expired_window(self):
        self.core.execute('queue-schedule 5 request_timed_001 2027-01-01T01:00:00Z 2027-01-01T02:00:00Z ["task-add Future"]')
        self.approve()
        self.core.execute("queue-resume --confirm")
        self.now+=timedelta(hours=2)
        self.assertEqual(self.core.execute("queue-run").code,"idle")
        self.assertIn("window_expired",self.core.execute("queue-list").text)
        self.assertEqual(self.core.execute("tasks").text,"(empty)")

    def test_immediate_approval_expiry(self):
        self.core.execute('queue-add 3 request_timed_002 ["task-add Future"]')
        self.approve()
        self.core.execute("queue-resume --confirm")
        self.now+=timedelta(hours=24)
        self.assertEqual(self.core.execute("queue-run").code,"idle")
        self.assertIn("approval_expired",self.core.execute("queue-list").text)
        self.assertTrue(self.approve().ok)
        self.assertEqual(self.core.execute("queue-run").code,"job_completed")

    def test_schedule_digest_binds_window(self):
        self.core.execute('queue-schedule 5 request_timed_001 2027-01-01T01:00:00Z 2027-01-01T02:00:00Z ["task-add Future"]')
        self.approve()
        self.core.execute("queue-resume --confirm")
        with self.core.memory.transaction() as store:
            store.db.execute("UPDATE agent_jobs SET not_before='2027-01-01T00:00:00+00:00'")
        self.assertEqual(self.core.execute("queue-run").code,"invalid_plan")

    def test_retry_requires_new_approval(self):
        self.core.execute('queue-add 3 request_timed_003 ["task-done 999"]')
        self.approve()
        self.core.execute("queue-resume --confirm")
        self.assertEqual(self.core.execute("queue-run").code,"job_failed")
        self.assertTrue(self.core.execute("queue-retry 1 request_timed_004").ok)
        self.assertEqual(self.core.execute("queue-run").code,"idle")
        self.assertIn("#2 [pending]",self.core.execute("queue-list").text)
        self.assertFalse(self.core.execute("queue-retry 2 request_timed_005").ok)

    def rpc(self,method,**data):
        return dispatch(self.core,json.dumps({"protocol":1,"method":method,**data}).encode())

    def test_rpc_exact_plan_without_replanning(self):
        result=self.rpc("prepare",text="add task RPC")
        plan=result["plan"]
        self.assertEqual(self.rpc("simulate",plan=plan)["code"],"simulated")
        self.assertEqual(self.rpc("execute",plan=plan)["code"],"approval_required")
        params={"plan":plan,"approval":plan["fingerprint"],"request_id":"request_rpc_0001"}
        self.assertEqual(self.rpc("execute",**params)["code"],"ok")
        self.assertEqual(self.rpc("execute",**params)["code"],"replayed")
        self.assertEqual(self.core.execute("tasks").text.count("RPC"),1)

    def test_rpc_policy_and_invalid(self):
        self.assertFalse(self.rpc("prepare",text="add task x",permissions=["write"])["ok"])
        for raw in (b'{"protocol":1,"protocol":1,"method":"tools"}',b"x"*65537,b'{"protocol":true,"method":"tools"}'):
            self.assertEqual(dispatch(self.core,raw)["code"],"invalid")
        reader=Core(self.core.memory,{"read"})
        result=dispatch(reader,b'{"protocol":1,"method":"tools"}')
        self.assertNotIn("task-add",result["tools"])

    def test_cli_rpc(self):
        r=subprocess.run([sys.executable,"-m","orion","--db",str(self.path),"--rpc"],
                         input='{"protocol":1,"method":"prepare","text":"show tasks"}',capture_output=True,
                         text=True,encoding="utf-8",env={**os.environ,"PYTHONUTF8":"1"},timeout=20)
        self.assertEqual(r.returncode,0,r.stderr)
        self.assertEqual(json.loads(r.stdout)["code"],"planned")

    def test_v7_migration_revokes_approval(self):
        self.core.execute('queue-add 3 request_timed_006 ["task-add Saved"]')
        self.approve()
        self.core.execute("queue-resume --confirm")
        with self.core.memory.transaction() as store:
            for table in ("runtime_state","runtime_services","devices","local_tools"):
                store.db.execute("DROP TABLE "+table)
            store.db.execute("ALTER TABLE agent_jobs DROP COLUMN not_before")
            store.db.execute("ALTER TABLE agent_jobs DROP COLUMN not_after")
            store.db.execute("ALTER TABLE agent_jobs DROP COLUMN approval_until")
            store.db.execute("PRAGMA user_version=7")
        fresh=Core(Memory(self.path))
        self.assertIn("stopped=1",fresh.execute("queue-status").text)
        self.assertIn("pending=1",fresh.execute("queue-status").text)
        self.assertIn("Saved",fresh.execute("queue-review 1").text)


if __name__=="__main__":
    unittest.main()
