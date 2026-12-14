import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path
from dataclasses import replace
from contextlib import closing

from orion.core import Core
from orion.memory import Memory
from orion.cognition import CognitiveEngine
from orion.sessions import SessionManager
from orion.backup import snapshot
from orion.reflection import reflect
from benchmarks.cognitive_benchmark import evaluate


class ExecutiveTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.mem=Memory(self.root/"data.sqlite3")
        self.now=datetime(2027,1,1,6,tzinfo=timezone.utc)
        self.core=Core(self.mem,clock=lambda:self.now)
        self.engine=CognitiveEngine(self.core)

    def tasks(self):
        for title in ("First","Second","Third"):
            self.core.execute("task-add "+title)

    def test_priority_and_ready(self):
        self.tasks()
        self.assertTrue(self.core.execute("task-priority 2 5").ok)
        self.assertTrue(self.core.execute("task-priority 3 4").ok)
        self.assertTrue(self.core.execute("task-depend 2 1").ok)
        self.assertTrue(self.core.execute("next-tasks").text.startswith("#3"))
        self.assertNotIn("#2 ",self.core.execute("next-tasks").text)
        self.assertTrue(self.core.execute("task-done 1").ok)
        self.assertTrue(self.core.execute("next-tasks").text.startswith("#2"))

    def test_dependency_invariants(self):
        self.tasks()
        self.assertTrue(self.core.execute("task-depend 2 1").ok)
        self.assertTrue(self.core.execute("task-depend 3 2").ok)
        self.assertEqual(self.core.execute("task-depend 1 3").code,"conflict")
        self.assertEqual(self.core.execute("task-done 2").code,"blocked")
        self.assertEqual(self.core.execute("task-delete 1 --confirm").code,"blocked")
        self.assertTrue(self.core.execute("task-done 1").ok)
        self.assertTrue(self.core.execute("task-done 2").ok)
        self.assertEqual(self.core.execute("task-reopen 1").code,"blocked")
        self.assertTrue(self.core.execute("task-reopen 2").ok)
        self.assertTrue(self.core.execute("task-reopen 1").ok)
        self.assertIn("First",self.core.execute("task-deps 2").text)

    def test_dependency_removal_and_validation(self):
        self.tasks()
        for cmd in ("task-priority 1 6","task-depend 1 1","task-depend 1 99","task-deps 99"):
            self.assertFalse(self.core.execute(cmd).ok)
        self.core.execute("task-depend 2 1")
        self.assertFalse(self.core.execute("task-undepend 2 1").ok)
        self.assertTrue(self.core.execute("task-undepend 2 1 --confirm").ok)
        self.assertTrue(self.core.execute("task-delete 1 --confirm").ok)

    def test_episode_lifecycle(self):
        self.assertTrue(self.core.execute("episode-add 2027-01-01T09:00:00+03:00 Reviewed PLC").ok)
        self.assertTrue(self.core.execute("episode-add 2027-01-02T00:00:00Z Second").ok)
        fresh=Core(Memory(self.mem.path))
        self.assertTrue(fresh.execute("episodes").text.startswith("#2"))
        self.assertIn("2027-01-01T06:00:00+00:00",fresh.execute("episode-find plc").text)
        self.assertFalse(fresh.execute("episode-add 2027-01-01 Missing zone").ok)
        self.assertFalse(fresh.execute("episode-delete 1").ok)
        self.assertTrue(fresh.execute("episode-delete 1 --confirm").ok)
        self.assertEqual(fresh.execute("episode-find plc").text,"(empty)")

    def test_concept_retrieval(self):
        self.core.execute("remember a PLC engineering")
        self.core.execute("remember b PLC only")
        self.core.execute("remember c unrelated")
        result=self.core.execute("concept-find plc engineering").text
        self.assertEqual(result.splitlines(),["a [matched=2/2]","b [matched=1/2]"])
        self.assertEqual(self.core.execute("concept-find %").text,"(empty)")

    def test_graph_multihop_cycle(self):
        for k in ("a","b","c","d","e"):
            self.core.execute("remember "+k+" note")
        for a,b in (("a","b"),("b","c"),("c","a"),("c","d"),("d","e")):
            self.core.execute(f"link-add {a} connects {b}")
        result=self.core.execute("graph-path a e")
        self.assertTrue(result.ok)
        self.assertIn("a -[connects]-> b -[connects]-> c -[connects]-> d -[connects]-> e",result.text)
        self.assertFalse(self.core.execute("graph-path e a").ok)

    def test_graph_budget(self):
        with self.mem.transaction() as store:
            store.put("source","note")
            store.put("target","note")
            for i in range(513):
                name=f"n{i:04}"
                store.put(name,"note")
                store.db.execute("INSERT INTO knowledge_edges VALUES ('source','edge',?)",(name,))
        self.assertEqual(self.core.execute("graph-path source target").code,"limit")

    def test_world_and_attention(self):
        self.tasks()
        self.assertTrue(self.core.execute("observe router 60 online").ok)
        self.assertIn("fresh",self.core.execute("world").text)
        self.core.execute("remind 2027-01-01T06:00:00Z Review")
        self.now+=timedelta(seconds=60)
        self.assertIn("stale",self.core.execute("world").text)
        result=self.core.execute("attention").text
        self.assertIn("ready_tasks=3",result)
        self.assertIn("due_reminders=1",result)
        self.assertIn("stale_observations=1",result)
        restricted=Core(self.mem,denied={"world","next-tasks","due"},clock=lambda:self.now)
        self.assertEqual(restricted.execute("attention").text,"(no permitted signals)")
        self.assertFalse(self.core.execute("observe router 0 online").ok)
        self.assertTrue(self.core.execute("world-forget router --confirm").ok)

    def test_simulate_success_no_side_effects(self):
        events=[]
        self.core.events.subscribe(events.append)
        commands=["task-add First","task-add Second","task-depend 2 1","task-priority 2 5"]
        result=self.core.simulate_workflow(commands)
        self.assertEqual(result.code,"simulated")
        self.assertEqual(events,[])
        with self.mem.read_transaction() as store:
            self.assertEqual(store.tasks("all"),[])
            self.assertEqual(store.audit_entries(10),[])
            self.assertEqual(store.db.execute("SELECT count(*) FROM workflow_receipts").fetchone()[0],0)
        self.assertIn("#1",self.core.execute("task-add Real").text)

    def test_simulate_failure_and_policy(self):
        result=self.core.simulate_workflow(["task-add First","task-done 99"])
        self.assertEqual(result.code,"simulation_failed")
        self.assertIn("open_tasks=0",self.core.execute("stats").text)
        self.assertEqual(Core(self.mem,{"read"}).simulate_workflow(["task-add x"]).code,"permission_denied")
        self.assertEqual(self.core.simulate_workflow(["forget x --confirm"]).code,"permission_denied")

    def test_cognitive_simulation(self):
        plan=self.engine.prepare("add task Review").plan
        outcome=self.engine.simulate(plan)
        self.assertEqual(outcome.code,"simulated")
        self.assertEqual(reflect(outcome).state,"simulated")
        self.assertEqual(self.engine.simulate(replace(plan,fingerprint="changed")).code,"invalid_plan")
        self.assertEqual(self.engine.execute(plan).code,"approval_required")
        self.assertTrue(self.engine.execute(plan,approval=plan.fingerprint,request_id="request_exec_001").ok)

    def test_working_memory_bounded_and_isolated(self):
        manager=SessionManager(self.core)
        a=manager.open({"read","write"})
        b=manager.open({"read","write"})
        for _ in range(15):
            manager.prepare_request(a,"show tasks")
        self.assertEqual(len(manager.working_memory(a)),12)
        self.assertEqual(manager.working_memory(b),())
        copy=manager.working_memory(a)
        copy[0]["code"]="changed"
        self.assertEqual(manager.working_memory(a)[0]["code"],"planned")
        manager.close(a)
        with self.assertRaises(KeyError):
            manager.working_memory(a)

    def test_cognitive_templates_and_corpus(self):
        passed,total,_=evaluate(self.engine)
        self.assertEqual(passed,total)
        self.assertEqual(len(self.engine.prepare("task 2 depends on 1").plan.steps),1)

    def test_cli_dry_run(self):
        r=subprocess.run([sys.executable,"-m","orion","--db",str(self.mem.path),
                          "--ask","add task Review","--dry-run","--json"],capture_output=True,
                         text=True,encoding="utf-8",env={**os.environ,"PYTHONUTF8":"1"},timeout=20)
        self.assertEqual(r.returncode,0,r.stderr)
        self.assertEqual(json.loads(r.stdout)["code"],"simulated")
        self.assertIn("open_tasks=0",self.core.execute("stats").text)

    def test_v5_migration(self):
        self.core.execute("task-add Existing")
        self.core.execute("remember saved value")
        path=self.root/"legacy.sqlite3"
        snapshot(self.mem.path,path)
        # Reconstruct a v5 schema using original task column layout.
        with closing(sqlite3.connect(path)) as db,db:
            for table in ("runtime_state","runtime_services","devices","local_tools"):
                db.execute("DROP TABLE "+table)
            db.execute("DROP TABLE agent_jobs")
            db.execute("DROP TABLE agent_control")
            db.execute("DROP TABLE task_dependencies")
            db.execute("DROP TABLE episodes")
            db.execute("DROP TABLE observations")
            db.execute("CREATE TABLE tasks_v5(id INTEGER PRIMARY KEY AUTOINCREMENT,title TEXT NOT NULL,done INTEGER NOT NULL DEFAULT 0)")
            db.execute("INSERT INTO tasks_v5 SELECT id,title,done FROM tasks")
            db.execute("DROP TABLE tasks")
            db.execute("ALTER TABLE tasks_v5 RENAME TO tasks")
            db.execute("PRAGMA user_version=5")
        fresh=Core(Memory(path))
        self.assertIn("priority=3",fresh.execute("next-tasks").text)
        self.assertEqual(fresh.execute("recall saved").text,"value")
        self.assertIn("schema=10",fresh.execute("health").text)


if __name__=="__main__":
    unittest.main()
