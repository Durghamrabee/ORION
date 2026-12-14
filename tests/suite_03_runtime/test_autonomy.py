import json
import os
import re
import sqlite3
import stat
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path

from orion.core import Core, COMMANDS
from orion.memory import Memory
from orion.backup import snapshot
from orion.config import Settings
from orion.__main__ import printable
from orion.scheduler import parse_due


class AutonomyTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.mem=Memory(self.root/"db.sqlite3")
        self.core=Core(self.mem)

    def add(self,commands,priority=3,key="request_queue_001"):
        return self.core.execute(f"queue-add {priority} {key} "+json.dumps(commands,ensure_ascii=True))

    def approve(self,i=1):
        review=self.core.execute(f"queue-review {i}")
        digest=review.text.split("Fingerprint: ")[-1]
        return self.core.execute(f"queue-approve {i} {digest}")

    def resume(self):
        return self.core.execute("queue-resume --confirm")

    def test_stop_default_and_approval(self):
        self.assertIn("stopped=1",self.core.execute("queue-status").text)
        self.assertTrue(self.add(["task-add Review"]).ok)
        self.assertEqual(self.core.execute("queue-run").code,"stopped")
        self.resume()
        self.assertEqual(self.core.execute("queue-run").code,"idle")
        self.assertEqual(self.core.execute("queue-approve 1 "+"0"*64).code,"approval_required")
        self.assertTrue(self.approve().ok)
        self.assertEqual(self.core.execute("queue-run").code,"job_completed")
        self.assertIn("Review",self.core.execute("tasks").text)
        self.assertEqual(self.core.execute("queue-run").code,"idle")

    def test_priority_and_fifo(self):
        self.add(["task-add Low"],1)
        self.add(["task-add High first"],5,"request_queue_002")
        self.add(["task-add High second"],5,"request_queue_003")
        for i in (1,2,3):
            self.assertTrue(self.approve(i).ok)
        self.resume()
        for expected in (2,3,1):
            self.assertIn(f"Job #{expected} committed",self.core.execute("queue-run").text)

    def test_duplicate_request_conflict(self):
        self.assertTrue(self.add(["task-add A"]).ok)
        self.assertEqual(self.add(["task-add A"]).code,"replayed")
        self.assertEqual(self.add(["task-add B"]).code,"conflict")
        self.assertEqual(self.add(["task-add A"],5).code,"conflict")
        self.assertEqual(self.core.execute("queue-list").text.count("#"),1)

    def test_forbidden_and_malformed(self):
        for commands in (["forget x --confirm"],["vault-put x y"],["queue-run"],["shell x"],
                         ["task-add a\nb"],["task-add a\u202e"],[],["task-add x"]*9):
            self.assertFalse(self.add(commands).ok)
        self.assertFalse(self.core.execute("queue-add 3 request_queue_001 not-json").ok)
        self.assertFalse(self.core.execute("queue-add 3 request_queue_001 "+"["*1100+"]"*1100).ok)

    def test_changed_payload_fails_closed(self):
        self.add(["task-add Original"])
        self.approve()
        self.resume()
        with self.mem.transaction() as store:
            store.db.execute("UPDATE agent_jobs SET payload=? WHERE id=1",(json.dumps(["task-add Changed"]),))
        self.assertEqual(self.core.execute("queue-run").code,"invalid_plan")
        self.assertIn("failed=1",self.core.execute("queue-status").text)
        self.assertEqual(self.core.execute("tasks").text,"(empty)")

    def test_policy_rechecked_after_approval(self):
        self.add(["task-add A"])
        self.approve()
        self.resume()
        restricted=Core(self.mem,denied={"task-add"})
        self.assertEqual(restricted.execute("queue-run").code,"permission_denied")
        self.assertEqual(self.core.execute("tasks").text,"(empty)")
        self.assertIn("failed=1",self.core.execute("queue-status").text)

    def test_read_only_and_workflow_denied(self):
        self.add(["task-add A"])
        reader=Core(self.mem,{"read"})
        for cmd in ("queue-resume --confirm","queue-stop","queue-run","queue-cancel 1 --confirm","queue-approve 1 "+"0"*64):
            self.assertEqual(reader.execute(cmd).code,"permission_denied")
        self.assertEqual(Core(self.mem,denied={"workflow"}).execute('queue-add 3 request_queue_999 ["task-add A"]').code,"permission_denied")
        self.assertTrue(reader.execute("queue-review 1").ok)

    def test_stop_persists_cancel_and_restart(self):
        self.add(["task-add A"])
        self.approve()
        self.resume()
        self.core.execute("queue-stop")
        fresh=Core(Memory(self.mem.path))
        self.assertEqual(fresh.execute("queue-run").code,"stopped")
        self.assertTrue(fresh.execute("queue-cancel 1 --confirm").ok)
        fresh.execute("queue-resume --confirm")
        self.assertEqual(fresh.execute("queue-run").code,"idle")

    def test_failure_rollback_no_retry(self):
        self.add(["task-add Transient","task-done 999"])
        self.approve()
        self.resume()
        self.assertEqual(self.core.execute("queue-run").code,"job_failed")
        self.assertEqual(self.core.execute("tasks").text,"(empty)")
        self.assertIn("failed=1",self.core.execute("queue-status").text)
        self.assertEqual(self.core.execute("queue-run").code,"idle")
        self.assertIn("#1",self.core.execute("task-add Real").text)

    def test_atomic_audit_failure(self):
        self.add(["task-add A"])
        self.approve()
        self.resume()
        with self.mem.transaction() as store:
            store.db.execute("CREATE TRIGGER reject_audit BEFORE INSERT ON audit WHEN NEW.action='queue-run' BEGIN SELECT RAISE(ABORT,'test'); END")
        self.assertEqual(self.core.execute("queue-run").code,"storage_error")
        with self.mem.read_transaction() as store:
            self.assertEqual(store.tasks("all"),[])
            self.assertEqual(store.db.execute("SELECT state FROM agent_jobs").fetchone()[0],"approved")

    def test_concurrent_workers_once(self):
        self.add(["task-add Once"])
        self.approve()
        self.resume()
        with ThreadPoolExecutor(max_workers=4) as pool:
            results=list(pool.map(lambda _:self.core.execute("queue-run"),range(8)))
        self.assertEqual(sum(r.code=="job_completed" for r in results),1)
        self.assertEqual(sum(r.code=="idle" for r in results),7)
        self.assertEqual(self.core.execute("tasks").text.count("Once"),1)

    def test_event_after_commit_and_metadata(self):
        self.add(["task-add private_value"])
        self.approve()
        self.resume()
        seen=[]
        def listener(event):
            with self.mem.read_transaction() as store:
                seen.append((event,store.db.execute("SELECT state FROM agent_jobs").fetchone()[0]))
        self.core.events.subscribe(listener)
        self.core.execute("queue-run")
        self.assertEqual(len(seen),1)
        self.assertEqual(seen[0][1],"completed")
        self.assertNotIn("private_value",repr(seen[0][0]))

    def test_recovery_revokes_approval(self):
        self.add(["task-add A"])
        self.approve()
        self.resume()
        backup=self.root/"backup.sqlite3"
        recovery=self.root/"recovery.sqlite3"
        snapshot(self.mem.path,backup)
        snapshot(backup,recovery,recovery=True)
        restored=Core(Memory(recovery))
        self.assertIn("stopped=1",restored.execute("queue-status").text)
        self.assertIn("pending=1",restored.execute("queue-status").text)
        self.assertIn("approved=1",self.core.execute("queue-status").text)

    def test_foreground_worker(self):
        self.add(["task-add Worker"])
        self.approve()
        self.resume()
        result=subprocess.run([sys.executable,"-m","orion","--db",str(self.mem.path),"--queue-worker"],capture_output=True,text=True,encoding="utf-8",env={**os.environ,"PYTHONUTF8":"1"},timeout=20)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertIn("Job #1 committed",result.stdout)
        self.assertIn("No approved jobs",result.stdout)

    def test_registry_handler_integrity(self):
        self.assertEqual(len(COMMANDS),95)
        for command in COMMANDS.values():
            self.assertTrue(callable(getattr(self.core,command.handler,None)))

    def test_v6_migration(self):
        self.core.execute("task-add Preserved")
        path=self.root/"legacy.sqlite3"
        snapshot(self.mem.path,path)
        with closing(sqlite3.connect(path)) as db,db:
            for table in ("runtime_state","runtime_services","devices","local_tools"):
                db.execute("DROP TABLE "+table)
            db.execute("DROP TABLE agent_jobs")
            db.execute("DROP TABLE agent_control")
            db.execute("PRAGMA user_version=6")
        core=Core(Memory(path))
        self.assertIn("Preserved",core.execute("tasks").text)
        self.assertIn("stopped=1",core.execute("queue-status").text)
        self.assertIn("schema=9",core.execute("health").text)

    def test_unrelated_database_refused(self):
        path=self.root/"other.sqlite3"
        with closing(sqlite3.connect(path)) as db,db:
            db.execute("CREATE TABLE unrelated(x)")
        with self.assertRaises(sqlite3.DatabaseError):
            Memory(path)
        with closing(sqlite3.connect(path)) as db:
            self.assertEqual(db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall(),[("unrelated",)])

    @unittest.skipIf(os.name=="nt","POSIX mode semantics")
    def test_private_database_mode(self):
        self.assertEqual(stat.S_IMODE(self.mem.path.stat().st_mode),0o600)

    def test_time_conversion_does_not_truncate_or_normalize_invalid_offsets(self):
        self.assertEqual(parse_due("2027-01-01T00:15:00+03:00"),"2026-12-31T21:15:00+00:00")
        for suffix in (".0000001Z",",0000001Z","+03:00:00.5","+01:60","-02:10:60"):
            with self.subTest(suffix=suffix), self.assertRaises(ValueError):
                parse_due("2027-01-01T00:00:00"+suffix)

    def test_fractional_timestamp_rejected(self):
        with self.assertRaises(ValueError):
            parse_due("2027-01-01T00:00:00.500Z")
        self.assertFalse(self.core.execute("remind 2027-01-01T00:00:00.500Z Example").ok)

    def test_deep_config_and_terminal_controls(self):
        path=self.root/"config.json"
        path.write_text("["*1500+"]"*1500,encoding="utf-8")
        with self.assertRaises(ValueError):
            Settings.load(path)
        self.assertNotIn("\u202e",printable("a\u202eb"))
        self.assertNotIn("\u2028",printable("a\u2028b"))

    def test_restricted_uptime_preserved(self):
        self.core.started-=100
        child=self.core.restricted(self.core.policy)
        self.assertEqual(child.started,self.core.started)


if __name__=="__main__":
    unittest.main()
