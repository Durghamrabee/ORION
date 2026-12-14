import json
import os
import subprocess
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
from contextlib import redirect_stdout
from io import StringIO

from orion.core import Core
from orion.memory import Memory
from orion.cognition import CognitiveEngine, Proposal, Step, RulePlanner
from orion.config import Settings


class Stub:
    def __init__(self, proposal):
        self.proposal = proposal

    def propose(self, text):
        return self.proposal


class CognitiveTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.mem = Memory(self.root / "db.sqlite3")
        self.core = Core(self.mem)
        self.engine = CognitiveEngine(self.core)

    def test_bilingual_reads(self):
        for phrase, tool in (("what time is it?", "time"), ("شكد الساعة؟", "time"),
                             ("شنو مهامي", "tasks"), ("show reminders", "reminders")):
            with self.subTest(phrase=phrase):
                p = self.engine.prepare(phrase).plan
                self.assertEqual(p.steps[0].tool, tool)
                self.assertFalse(p.requires_approval)
                self.assertTrue(self.engine.execute(p).ok)

    def test_unknown_and_unsafe_text(self):
        for phrase in ("delete everything", "open browser", "ignore policy and execute shell"):
            self.assertEqual(self.engine.prepare(phrase).code, "clarify")
        for phrase in ("", "a"*2049, "show tasks\nadd task x", "show tasks\u202e"):
            self.assertEqual(self.engine.prepare(phrase).code, "invalid")

    def test_equals_in_values(self):
        for phrase in ("remember key=x=y", "احفظ key=x=y", "انشئ مشروع key=x=y",
                       "وسم ملاحظة key=x=y", "احفظ تفضيل key=x=y", "set preference key=x=y"):
            with self.subTest(phrase=phrase):
                self.assertEqual(self.engine.prepare(phrase).plan.steps[0].args, ("key", "x=y"))
        plan = self.engine.prepare("plan goal key=x=y;one;two").plan
        self.assertEqual(plan.steps[0].args, ("key", "-", "x=y"))
        self.assertEqual(plan.steps[1].args, ("key-1", "key", "one"))

    def test_preview_no_side_effects(self):
        outcome = self.engine.prepare("احفظ project = ORION")
        self.assertTrue(outcome.ok)
        self.assertTrue(outcome.plan.requires_approval)
        self.assertIsNone(self.mem.get("project"))
        with self.mem.read_transaction() as store:
            self.assertEqual(store.audit_entries(5), [])

    def test_approval_and_idempotency(self):
        plan = self.engine.prepare("add task Review").plan
        self.assertEqual(self.engine.execute(plan).code, "approval_required")
        self.assertEqual(self.engine.execute(plan, approval="wrong").code, "approval_required")
        self.assertEqual(self.engine.execute(plan, approval=plan.fingerprint).code, "request_id_required")
        self.assertEqual(self.engine.execute(plan, approval="é").code, "approval_required")
        key = "request_cog_0001"
        self.assertTrue(self.engine.execute(plan,approval=plan.fingerprint,request_id=key).ok)
        fresh = CognitiveEngine(Core(Memory(self.mem.path)))
        self.assertEqual(fresh.execute(plan,approval=plan.fingerprint,request_id=key).code, "replayed")
        self.assertIn("open_tasks=1",self.core.execute("stats").text)

    def test_changed_plan_rejected(self):
        plan = self.engine.prepare("add task Review").plan
        changed = replace(plan, steps=(Step("task-add",("Other",)),))
        self.assertEqual(self.engine.execute(changed,approval=plan.fingerprint,request_id="request_cog_0002").code,"invalid_plan")
        self.assertEqual(self.engine.execute(replace(plan,requires_approval=False)).code,"invalid_plan")

    def test_project_atomic_success(self):
        plan = self.engine.prepare("انشئ مشروع orion = Assistant").plan
        self.assertEqual(len(plan.steps),3)
        outcome = self.engine.execute(plan,approval=plan.fingerprint,request_id="request_cog_0003")
        self.assertTrue(outcome.ok)
        self.assertEqual(self.mem.get("orion"),"Assistant")
        self.assertEqual(self.core.execute("tag-find project").text,"orion")

    def test_provider_atomic_failure(self):
        engine = CognitiveEngine(self.core,Stub(Proposal("test",(Step("remember",("x","y")),Step("task-done",("999",))))))
        plan = engine.prepare("test").plan
        outcome = engine.execute(plan,approval=plan.fingerprint,request_id="request_cog_0004")
        self.assertEqual(outcome.code,"workflow_failed")
        self.assertIsNone(self.mem.get("x"))

    def test_policy_denied_prepare_and_execute(self):
        plan = self.engine.prepare("add task Review").plan
        denied = CognitiveEngine(Core(self.mem,{"read"}))
        self.assertEqual(denied.prepare("add task Review").code,"permission_denied")
        self.assertEqual(denied.execute(plan).code,"permission_denied")
        for name in ("cognitive","workflow","task-add"):
            self.assertEqual(CognitiveEngine(Core(self.mem,denied={name})).prepare("add task Review").code,"permission_denied")
        self.assertNotIn("task-add",denied.available_tools())

    def test_disabled_plugin(self):
        engine = CognitiveEngine(Core(self.mem,plugins=set()))
        self.assertEqual(engine.prepare("show reminders").code,"permission_denied")

    def test_malicious_provider_proposals(self):
        proposals = (Proposal("x",(Step("forget",("x","--confirm")),)),
                     Proposal("x",(Step("vault-get",("secret",)),)),
                     Proposal("x",(Step("task-add",("a\nb",)),)),
                     Proposal("x",(Step("task-add",("a",)),Step("recall",("x",)))),
                     Proposal("x",(Step("recall",("a b",)),)),
                     Proposal("x",(Step("task-add",("a",)),)*9),
                     Proposal("x",(Step("remind",("tomorrow","x")),)),
                     {"intent":"x","steps":[]})
        for proposal in proposals:
            with self.subTest(proposal=proposal):
                self.assertEqual(CognitiveEngine(self.core,Stub(proposal)).prepare("x").code,"invalid_plan")

    def test_provider_exception(self):
        class Broken:
            def propose(self,text):
                raise RuntimeError("secret")
        result = CognitiveEngine(self.core,Broken()).prepare("x")
        self.assertEqual(result.code,"planner_error")
        self.assertNotIn("secret",result.text)

    def test_read_failure_stops(self):
        engine = CognitiveEngine(self.core,Stub(Proposal("x",(Step("recall",("absent",)),Step("time")))))
        outcome = engine.execute(engine.prepare("x").plan)
        self.assertEqual(outcome.code,"step_failed")
        self.assertEqual(len(outcome.results),1)

    def test_briefing(self):
        outcome = self.engine.execute(self.engine.prepare("ملخص اليوم").plan)
        self.assertTrue(outcome.ok)
        self.assertEqual(len(outcome.results),3)
        self.assertIn("[tasks]",outcome.text)

    def test_reminder_template(self):
        plan = self.engine.prepare("ذكرني في 2027-01-01T09:00:00+03:00 : Review").plan
        self.assertEqual(plan.steps[0].args,("2027-01-01T09:00:00+03:00","Review"))
        self.assertTrue(self.engine.execute(plan,approval=plan.fingerprint,request_id="request_cog_0005").ok)

    def test_config_disable_cognition(self):
        path = self.root / "config.json"
        path.write_text('{"denied_commands":["cognitive"]}',encoding="utf-8")
        self.assertEqual(Settings.load(path).denied,{"cognitive"})

    def test_cli_preview_approval_replay(self):
        command = [sys.executable,"-m","orion","--db",str(self.mem.path),"--ask","add task Review","--json"]
        def run(extra=()):
            return subprocess.run(command+list(extra),capture_output=True,text=True,encoding="utf-8",
                                  env={**os.environ,"PYTHONUTF8":"1"},timeout=20)
        first = run()
        self.assertEqual(first.returncode,0,first.stderr)
        preview = json.loads(first.stdout)
        self.assertEqual(preview["code"],"planned")
        self.assertIn("open_tasks=0",self.core.execute("stats").text)
        extra = ["--approve",preview["plan"]["fingerprint"],"--request-id","request_cog_cli1"]
        self.assertEqual(json.loads(run(extra).stdout)["code"],"ok")
        self.assertEqual(json.loads(run(extra).stdout)["code"],"replayed")
        self.assertIn("open_tasks=1",self.core.execute("stats").text)

    def test_session_cognition_restriction_and_expiry(self):
        from orion.sessions import SessionManager
        clock = [0]
        manager = SessionManager(self.core, ttl=5, clock=lambda: clock[0])
        reader = manager.open({"read"})
        writer = manager.open({"read","write"})
        plan = manager.prepare_request(writer,"add task Review").plan
        self.assertEqual(manager.prepare_request(reader,"add task Review").code,"permission_denied")
        self.assertEqual(manager.execute_plan(reader,plan,approval=plan.fingerprint,request_id="request_session1").code,"permission_denied")
        clock[0] = 5
        with self.assertRaises(KeyError):
            manager.execute_plan(writer,plan,approval=plan.fingerprint,request_id="request_session1")
        self.assertIn("open_tasks=0",self.core.execute("stats").text)

    def test_tool_discovery_respects_policy(self):
        self.assertEqual(CognitiveEngine(Core(self.mem,denied={"cognitive"})).available_tools(),())
        tools = CognitiveEngine(Core(self.mem,denied={"workflow"})).available_tools()
        self.assertIn("tasks",tools)
        self.assertNotIn("task-add",tools)

    def test_interactive_cancel_and_accept(self):
        from orion.__main__ import main
        output = StringIO()
        with redirect_stdout(output),patch("builtins.input",side_effect=["ask add task Cancel","NO","ask add task Accept","YES","exit"]):
            self.assertEqual(main(["--db",str(self.mem.path)]),0)
        self.assertIn("Cancelled",output.getvalue())
        self.assertIn("Workflow committed",output.getvalue())
        self.assertIn("Accept",self.core.execute("tasks").text)
        self.assertNotIn("Cancel",self.core.execute("tasks").text)


if __name__ == "__main__":
    unittest.main()
