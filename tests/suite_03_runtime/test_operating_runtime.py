import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime,timezone,timedelta
from pathlib import Path
from orion.core import Core
from orion.memory import Memory
from orion.runtime import Supervisor, probe_process
from orion.backup import snapshot
from orion.adapter import dispatch


class OperatingRuntimeTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"db.sqlite3"
        self.now=datetime(2027,1,1,tzinfo=timezone.utc)
        self.core=Core(Memory(self.path),clock=lambda:self.now)

    def ready(self):
        self.core.execute('queue-add 3 request_runtime_01 ["task-add Runtime"]')
        digest=self.core.execute("queue-review 1").text.split("Fingerprint: ")[-1]
        self.assertTrue(self.core.execute("queue-approve 1 "+digest).ok)
        self.core.execute("queue-resume --confirm")
        self.core.execute("service-set queue on")

    def test_default_services_disabled(self):
        self.assertIn("enabled=(none)",self.core.execute("runtime-status").text)
        self.assertEqual(Supervisor(self.core).acquire().code,"blocked")

    def test_supervisor_queue_and_exclusive_ownership(self):
        self.ready()
        a,b=Supervisor(self.core),Supervisor(self.core)
        self.assertTrue(a.acquire().ok)
        self.assertEqual(b.acquire().code,"busy")
        self.assertTrue(a.tick().ok)
        self.assertTrue(a.tick().ok)
        self.assertIn("jobs_committed=1",self.core.execute("telemetry").text)
        self.assertEqual(self.core.execute("tasks").text.count("Runtime"),1)
        a.release()
        self.assertTrue(b.acquire().ok)
        b.release()

    def test_watchdog_and_fencing(self):
        self.ready()
        a=Supervisor(self.core)
        a.acquire()
        self.assertEqual(self.core.execute("runtime-recover --confirm").code,"blocked")
        self.now+=timedelta(seconds=60)
        self.assertIn("runtime=stale",self.core.execute("runtime-status").text)
        self.assertEqual(a.tick().code,"ownership_lost")
        self.assertTrue(self.core.execute("runtime-recover --confirm").ok)
        self.assertIn("stopped=1",self.core.execute("queue-status").text)
        self.assertIn("pending=1",self.core.execute("queue-status").text)
        self.core.execute("service-set probe on")
        b=Supervisor(self.core,probe=lambda:True)
        self.assertTrue(b.acquire().ok)
        a.release()
        self.assertTrue(b.tick().ok)
        b.release()
        self.assertEqual(self.core.execute("tasks").text,"(empty)")

    def test_expired_release_requires_recovery(self):
        self.ready()
        a=Supervisor(self.core)
        self.assertTrue(a.acquire().ok)
        self.now+=timedelta(seconds=60)
        self.assertEqual(a.tick().code,"ownership_lost")
        a.release()
        self.assertIn("runtime=stale",self.core.execute("runtime-status").text)
        self.assertEqual(Supervisor(self.core).acquire().code,"busy")
        self.assertTrue(self.core.execute("runtime-recover --confirm").ok)
        self.assertIn("pending=1",self.core.execute("queue-status").text)

    def test_probe_failure_blocks_queue(self):
        self.ready()
        self.core.execute("service-set probe on")
        a=Supervisor(self.core,probe=lambda:False)
        a.acquire()
        self.assertEqual(a.tick().code,"service_error")
        a.release()
        self.assertEqual(self.core.execute("tasks").text,"(empty)")
        self.assertIn("errors=2",self.core.execute("telemetry").text)

    def test_runtime_policy(self):
        self.ready()
        reader=Core(self.core.memory,{"read"})
        self.assertEqual(Supervisor(reader).acquire().code,"permission_denied")
        self.assertEqual(Supervisor(Core(self.core.memory,denied={"runtime"})).acquire().code,"permission_denied")
        denied=Core(self.core.memory,denied={"queue-run"})
        self.assertEqual(denied.execute("service-set queue on").code,"permission_denied")
        a=Supervisor(denied)
        a.acquire()
        self.assertEqual(a.tick().code,"service_error")
        a.release()

    def test_device_inventory(self):
        self.assertTrue(self.core.execute("device-add plc status,telemetry Test PLC").ok)
        self.assertIn("connection=unverified",self.core.execute("device-show plc").text)
        self.assertIn("status,telemetry",self.core.execute("devices").text)
        self.assertFalse(self.core.execute("device-add plc status Duplicate").ok)
        self.assertFalse(self.core.execute("device-add bad shell X").ok)
        self.assertFalse(self.core.execute("device-remove plc").ok)
        self.assertTrue(self.core.execute("device-remove plc --confirm").ok)

    def test_tools_paginate_after_policy_filter(self):
        with self.core.memory.transaction() as store:
            store.db.execute("INSERT INTO local_tools VALUES ('hidden','health')")
            store.db.executemany("INSERT INTO local_tools VALUES (?, 'status')",
                                 [(f"tool{i:02}",) for i in range(51)])
        restricted=Core(self.core.memory,denied={"health"})
        self.assertIn("tool49 -> status",restricted.execute("tools-local").text)
        self.assertEqual(restricted.execute("tools-local 2").text,"tool50 -> status")
        self.assertEqual(restricted.execute("tools-local 3").text,"(empty)")
        self.assertFalse(restricted.execute("tools-local 0").ok)

    def test_tool_registry_policy(self):
        self.assertTrue(self.core.execute("tool-register check health").ok)
        self.assertIn("check -> health",self.core.execute("tools-local").text)
        self.assertTrue(self.core.execute("tool-call check").ok)
        for cmd in ("tool-register shell queue-run","tool-register status health","tool-register nested tool-call"):
            self.assertFalse(self.core.execute(cmd).ok)
        denied=Core(self.core.memory,denied={"health"})
        self.assertEqual(denied.execute("tool-call check").code,"permission_denied")
        self.assertEqual(denied.execute("tools-local").text,"(empty)")
        self.assertTrue(self.core.execute("tool-remove check --confirm").ok)

    def test_ipc_probe_and_rpc(self):
        self.assertTrue(probe_process())
        response=dispatch(self.core,b'{"protocol":1,"method":"runtime-status"}')
        self.assertTrue(response["ok"])
        self.assertIn("runtime=idle",response["text"])
        self.assertFalse(dispatch(self.core,b'{"protocol":1,"method":"service-set"}')["ok"])

    def test_cli_foreground_runtime(self):
        self.core.execute("service-set probe on")
        result=subprocess.run([sys.executable,"-m","orion","--db",str(self.path),"--runtime","--cycles","1"],
                              capture_output=True,text=True,encoding="utf-8",env={**os.environ,"PYTHONUTF8":"1"},timeout=20)
        self.assertEqual(result.returncode,0,result.stderr+result.stdout)
        self.assertIn("probe=ok",result.stdout)
        self.assertIn("runtime=idle",self.core.execute("runtime-status").text)

    def test_recovery_disables_services_and_owner(self):
        self.ready()
        a=Supervisor(self.core)
        a.acquire()
        backup=self.path.parent/"backup.sqlite3"
        recovered=self.path.parent/"recovered.sqlite3"
        snapshot(self.path,backup)
        snapshot(backup,recovered,recovery=True)
        core=Core(Memory(recovered))
        self.assertIn("runtime=idle",core.execute("runtime-status").text)
        self.assertIn("enabled=(none)",core.execute("runtime-status").text)
        self.assertIn("stopped=1",core.execute("queue-status").text)
        a.release()

    def test_schema8_migration(self):
        self.core.execute("remember x preserved")
        with self.core.memory.transaction() as store:
            for table in ("runtime_state","runtime_services","devices","local_tools"):
                store.db.execute("DROP TABLE "+table)
            store.db.execute("PRAGMA user_version=8")
        fresh=Core(Memory(self.path))
        self.assertEqual(fresh.execute("recall x").text,"preserved")
        self.assertIn("schema=9",fresh.execute("health").text)
        self.assertIn("enabled=(none)",fresh.execute("runtime-status").text)


if __name__=="__main__":
    unittest.main()
