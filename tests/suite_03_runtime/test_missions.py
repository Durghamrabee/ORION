import json
import tempfile
import unittest
from pathlib import Path
from orion.adapter import dispatch
from orion.core import Core
from orion.memory import Memory


class MissionTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.core=Core(Memory(Path(tmp.name)/"db.sqlite3"))

    def rpc(self,method,**fields):
        return dispatch(self.core,json.dumps({"protocol":1,"method":method,**fields}).encode())

    def stage(self,text="add task Mission",request_id="mission_test_0001"):
        plan=self.rpc("prepare",text=text)["plan"]
        return self.rpc("mission-stage",plan=plan,request_id=request_id,confirmed=True)

    def approve(self,i="1"):
        review=self.rpc("mission-review",id=i)
        self.assertTrue(review["ok"])
        return self.rpc("mission-approve",id=i,fingerprint=review["fingerprint"],confirmed=True)

    def test_full_lifecycle(self):
        r=self.stage()
        self.assertTrue(r["ok"],r)
        self.assertEqual(r["critic"]["state"],"passed")
        self.assertIn("pending=1",self.rpc("mission-status")["text"])
        self.assertEqual(self.core.execute("tasks").text,"(empty)")
        self.assertEqual(self.rpc("mission-run",confirmed=True)["code"],"stopped")
        self.assertTrue(self.approve()["ok"])
        self.assertTrue(self.rpc("mission-resume",confirmed=True)["ok"])
        self.assertEqual(self.rpc("mission-run",confirmed=True)["code"],"job_completed")
        self.assertIn("Mission",self.core.execute("tasks").text)
        self.assertIn("completed=1",self.rpc("mission-status")["text"])
        self.assertEqual(self.rpc("mission-run",confirmed=True)["code"],"idle")

    def test_stage_idempotent_and_no_auto_approval(self):
        self.assertTrue(self.stage()["ok"])
        self.assertEqual(self.stage()["code"],"replayed")
        self.assertIn("pending=1",self.rpc("mission-status")["text"])
        self.assertTrue(self.rpc("mission-resume",confirmed=True)["ok"])
        self.assertEqual(self.rpc("mission-run",confirmed=True)["code"],"idle")

    def test_stage_retry_after_execution(self):
        self.core.execute("task-add First")
        self.assertTrue(self.stage("complete task 1")["ok"])
        self.assertTrue(self.approve()["ok"])
        self.rpc("mission-resume",confirmed=True)
        self.assertEqual(self.rpc("mission-run",confirmed=True)["code"],"job_completed")
        self.assertEqual(self.stage("complete task 1")["code"],"replayed")
        self.assertEqual(self.stage("complete task 999")["code"],"conflict")
        self.assertIn("pending=0",self.rpc("mission-status")["text"])
        plan=self.rpc("prepare",text="complete task 1")["plan"]
        self.core=Core(self.core.memory,denied={"task-done"})
        retry=self.rpc("mission-stage",plan=plan,request_id="mission_test_0001",confirmed=True)
        self.assertEqual(retry["code"],"permission_denied")

    def test_review_displays_arabic_without_changing_fingerprint(self):
        self.assertTrue(self.stage("أضف مهمة مراجعة الملف")["ok"])
        review=self.rpc("mission-review",id="1")
        self.assertIn("مراجعة الملف",review["text"])
        self.assertTrue(self.approve()["ok"])

    def test_failed_critic_does_not_stage(self):
        r=self.stage("complete task 999")
        self.assertFalse(r["ok"])
        self.assertEqual(r["critic"]["state"],"rejected")
        self.assertIn("pending=0",self.rpc("mission-status")["text"])

    def test_changed_plan_and_confirmation(self):
        plan=self.rpc("prepare",text="add task Original")["plan"]
        args={"plan":plan,"request_id":"mission_test_0001"}
        self.assertEqual(self.rpc("mission-stage",**args,confirmed=False)["code"],"approval_required")
        plan["steps"][0]["args"]=["Changed"]
        self.assertFalse(self.rpc("mission-stage",**args,confirmed=True)["ok"])
        self.assertIn("pending=0",self.rpc("mission-status")["text"])

    def test_policy_and_unsupported_tools(self):
        plan=self.rpc("prepare",text="show tasks")["plan"]
        self.assertEqual(self.rpc("mission-stage",plan=plan,request_id="mission_test_0001",confirmed=True)["code"],"unsupported")
        self.core=Core(self.core.memory,denied={"queue-add"})
        self.assertEqual(self.stage()["code"],"permission_denied")

    def test_cancel_and_malformed_inputs(self):
        self.assertTrue(self.stage()["ok"])
        self.assertFalse(self.rpc("mission-approve",id="1",confirmed=True,fingerprint="0"*64)["ok"])
        self.assertFalse(self.rpc("mission-cancel",id="1",confirmed=False)["ok"])
        self.assertFalse(self.rpc("mission-review",id="1 --confirm")["ok"])
        self.assertTrue(self.rpc("mission-cancel",id="1",confirmed=True)["ok"])
        self.assertIn("cancelled=1",self.rpc("mission-status")["text"])
        self.assertFalse(self.approve()["ok"])

    def test_no_injected_command_or_permission_override(self):
        self.assertFalse(self.rpc("mission-run",confirmed=True,command="shell dir")["ok"])
        self.assertFalse(self.rpc("mission-resume",confirmed=1)["ok"])
        self.assertFalse(self.rpc("mission-list",permissions=["write"])["ok"])
        self.core=Core(self.core.memory,{"read"})
        self.assertEqual(self.rpc("mission-resume",confirmed=True)["code"],"permission_denied")
