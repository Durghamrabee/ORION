import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch,Mock
from orion.adapter import dispatch
from orion.core import Core
from orion.memory import Memory
from orion.cognition import CognitiveEngine, Proposal, Step
from orion.brain import RoutedPlanner
from orion.risk import classify, catalog, review_plan


class BrainRiskTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.core=Core(Memory(Path(temp.name)/"db.sqlite3"))

    def call(self,method,**fields):
        return dispatch(self.core,json.dumps({"protocol":1,"method":method,**fields}).encode())

    def test_catalog_four_levels_and_policy(self):
        engine=CognitiveEngine(self.core)
        allowed=engine.available_tools()
        self.assertEqual(classify("time",allowed),"safe")
        self.assertEqual(classify("search",allowed),"monitor")
        self.assertEqual(classify("remember",allowed),"ask")
        self.assertEqual(classify("shell",allowed),"block")
        read=Core(self.core.memory,{"read"},denied={"search"})
        levels={row["tool"]:row["risk"] for row in catalog(CognitiveEngine(read))}
        self.assertEqual(levels["task-add"],"block")
        self.assertEqual(levels["search"],"block")

    def test_risk_metadata_does_not_grant_approval(self):
        r=self.call("prepare",text="add task Test")
        self.assertEqual(r["route"],"rules")
        self.assertEqual(r["risk"]["level"],"ask")
        self.assertEqual(r["risk"]["fingerprint"],r["plan"]["fingerprint"])
        self.assertEqual(self.call("execute",plan=r["plan"])["code"],"approval_required")
        self.assertEqual(self.call("execute",plan=r["plan"],risk="safe")["code"],"invalid")
        self.assertEqual(self.core.execute("tasks").text,"(empty)")

    def test_rules_take_priority(self):
        model=Mock()
        router=RoutedPlanner(self.core,"local:3b",model_factory=lambda *a:model)
        self.assertTrue(CognitiveEngine(self.core,router).prepare("show tasks").ok)
        self.assertEqual(router.route,"rules")
        model.propose.assert_not_called()

    def test_model_fallback_cannot_escape_tool_gate(self):
        model=Mock()
        model.propose.return_value=Proposal("bad",(Step("shell",("dir",)),))
        router=RoutedPlanner(self.core,"local:3b",model_factory=lambda *a:model)
        result=CognitiveEngine(self.core,router).prepare("unmatched input")
        self.assertFalse(result.ok)
        self.assertEqual(router.route,"ollama")
        self.assertEqual(result.code,"invalid_plan")

    def test_model_fallback_exact_approval(self):
        model=Mock()
        model.propose.return_value=Proposal("task",(Step("task-add",("Local proposal",)),))
        with patch("orion.adapter.RoutedPlanner",side_effect=lambda core,name: RoutedPlanner(core,name,model_factory=lambda *a:model)):
            r=self.call("prepare",text="unmatched request",local_model="local:3b")
        self.assertEqual(r["route"],"ollama")
        self.assertEqual(r["risk"]["level"],"ask")
        self.assertEqual(self.call("execute",plan=r["plan"])["code"],"approval_required")
        self.assertTrue(self.call("execute",plan=r["plan"],approval=r["plan"]["fingerprint"],request_id="model_test_0000001")["ok"])

    def test_malformed_model_and_catalog(self):
        for name in (None,"https://evil host",{},123,"x"*129):
            self.assertEqual(self.call("prepare",text="show tasks",local_model=name)["code"],"invalid")
        self.assertTrue(self.call("risk-catalog")["ok"])
        self.assertFalse(self.call("risk-catalog",extra=True)["ok"])

    def test_denied_cognition_no_model_call(self):
        model=Mock()
        denied=Core(self.core.memory,denied={"cognitive"})
        router=RoutedPlanner(denied,"local:3b",model_factory=lambda *a:model)
        self.assertFalse(CognitiveEngine(denied,router).prepare("unknown").ok)
        model.propose.assert_not_called()

    def test_provider_failure_no_write(self):
        model=Mock()
        model.propose.side_effect=OSError("not running")
        router=RoutedPlanner(self.core,"local:3b",model_factory=lambda *a:model)
        result=CognitiveEngine(self.core,router).prepare("unknown")
        self.assertEqual(result.code,"planner_error")
        self.assertEqual(self.core.execute("tasks").text,"(empty)")
