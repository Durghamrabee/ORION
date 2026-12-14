import json
import tempfile
import unittest
from pathlib import Path
from dataclasses import replace

from orion.core import Core
from orion.memory import Memory
from orion.cognition import CognitiveEngine
from orion.gateway import ModelPlanner, decode_proposal, ENDPOINTS
from orion.planning import Orchestrator
from orion.reflection import reflect
from orion.backup import snapshot


class StrategyTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.mem=Memory(self.root/"db.sqlite3")
        self.core=Core(self.mem)
        self.engine=CognitiveEngine(self.core)

    def commit(self,text,key="request_strategy1"):
        plan=self.engine.prepare(text).plan
        return self.engine.execute(plan,approval=plan.fingerprint,request_id=key)

    def test_hierarchy(self):
        self.assertTrue(self.commit("خطط لهدف project = Build ORION; Design; Test").ok)
        self.assertIn("milestones=0/2",self.core.execute("goal-show project").text)
        self.assertEqual(self.core.execute("goal-done project").code,"blocked")
        self.assertTrue(self.core.execute("goal-done project-1").ok)
        self.assertTrue(self.core.execute("goal-done project-2").ok)
        self.assertTrue(self.core.execute("goal-done project").ok)
        self.assertEqual(self.core.execute("goal-reopen project-1").code,"blocked")
        self.assertTrue(self.core.execute("goal-reopen project").ok)
        self.assertTrue(self.core.execute("goal-reopen project-1").ok)
        self.assertIn("milestones=1/2",Core(Memory(self.mem.path)).execute("goal-show project").text)

    def test_hierarchy_atomic_conflict(self):
        self.core.execute("goal-add project-2 - Existing")
        result=self.commit("plan goal project = Work; First; Second")
        self.assertEqual(result.code,"workflow_failed")
        self.assertEqual(self.core.execute("goal-show project").code,"not_found")
        self.assertEqual(self.core.execute("goal-show project-1").code,"not_found")
        self.assertEqual(reflect(result).state,"rolled_back")

    def test_parent_and_cycle_protection(self):
        self.assertFalse(self.core.execute("goal-add x x X").ok)
        self.assertFalse(self.core.execute("goal-add x missing X").ok)
        self.core.execute("goal-add x - X")
        self.core.execute("goal-done x")
        self.assertFalse(self.core.execute("goal-add child x Child").ok)
        self.assertFalse(self.core.execute("goal-add x - Replacement").ok)

    def test_preference_explicit_update_and_delete(self):
        self.assertTrue(self.commit("احفظ تفضيل language = Arabic").ok)
        self.assertEqual(self.core.execute("pref-get language").text,"Arabic")
        self.assertTrue(self.core.execute("pref-set language English").ok)
        self.assertEqual(self.core.execute("pref-get language").text,"English")
        self.assertFalse(self.core.execute("pref-delete language").ok)
        self.assertTrue(self.core.execute("pref-delete language --confirm").ok)
        self.assertEqual(self.core.execute("pref-get language").code,"not_found")

    def test_evidence_path_and_cascade(self):
        for k in ("a","b","c"):
            self.core.execute("remember "+k+" Note")
        self.assertTrue(self.core.execute("link-add a depends b").ok)
        self.assertTrue(self.core.execute("link-add b uses c").ok)
        result=self.core.execute("reason a c")
        self.assertIn("a -[depends]-> b -[uses]-> c",result.text)
        self.assertFalse(self.core.execute("reason c a").ok)
        self.core.execute("forget b --confirm")
        self.assertEqual(self.core.execute("reason a c").code,"not_found")

    def test_direct_relationship_and_remove(self):
        self.core.execute("remember a Note")
        self.core.execute("remember b Note")
        self.assertFalse(self.core.execute("link-add a self a").ok)
        self.assertFalse(self.core.execute("link-add a needs missing").ok)
        self.core.execute("link-add a needs b")
        self.assertIn("Direct evidence",self.core.execute("reason a b").text)
        self.assertTrue(self.core.execute("link-remove a needs b --confirm").ok)
        self.assertEqual(self.core.execute("links a").text,"(empty)")

    def test_policy(self):
        reader=Core(self.mem,{"read"})
        self.assertEqual(reader.execute("goal-add x - X").code,"permission_denied")
        self.assertEqual(CognitiveEngine(reader).prepare("plan goal x = X").code,"permission_denied")
        self.assertEqual(CognitiveEngine(Core(self.mem,denied={"pref-set"})).prepare("set preference x = y").code,"permission_denied")

    def test_reflection(self):
        preview=self.engine.prepare("plan goal x = X")
        self.assertEqual(reflect(preview).state,"pending")
        self.assertEqual(reflect(self.engine.prepare("unknown")).state,"unclear")
        self.assertEqual(reflect(self.engine.execute(self.engine.prepare("show goals").plan)).state,"completed")

    def test_gateway_ollama_and_no_implicit_execution(self):
        seen=[]
        def transport(url,payload,headers,timeout):
            seen.append((url,payload,headers))
            return {"message":{"content":json.dumps({"intent":"goal","steps":[{"tool":"goal-add","args":["x","-","X"]}]})}}
        gateway=ModelPlanner("ollama","test:local",self.engine.available_tools(),transport=transport)
        engine=CognitiveEngine(self.core,Orchestrator(gateway))
        self.assertTrue(engine.prepare("show goals").ok)
        self.assertEqual(seen,[])
        plan=engine.prepare("make a new long term objective").plan
        self.assertEqual(seen[0][0],ENDPOINTS["ollama"])
        self.assertEqual(seen[0][1]["messages"][1]["content"],"make a new long term objective")
        self.assertNotIn("Authorization",seen[0][2])
        self.assertTrue(plan.requires_approval)
        self.assertEqual(self.core.execute("goal-show x").code,"not_found")

    def test_gateway_openai_and_invalid_tool(self):
        def transport(url,payload,headers,timeout):
            self.assertEqual(url,ENDPOINTS["openai"])
            self.assertEqual(headers["Authorization"],"Bearer test-key")
            self.assertFalse(payload["store"])
            return {"choices":[{"message":{"content":'{"intent":"x","steps":[{"tool":"vault-get","args":["x"]}]}'}}]}
        gateway=ModelPlanner("openai","test",self.engine.available_tools(),api_key="test-key",transport=transport)
        self.assertEqual(CognitiveEngine(self.core,gateway).prepare("unknown").code,"planner_error")

    def test_decode_strict(self):
        for raw in ('{"intent":"x","intent":"y","steps":[]}',
                    '{"intent":"x","steps":[{"tool":"tasks","args":[],"extra":1}]}',
                    '{"intent":"x","steps":[{"tool":"tasks","args":[1]}]}'):
            with self.assertRaises(ValueError):
                decode_proposal(raw)
        self.assertIsNone(decode_proposal('{"intent":"clarify","steps":[]}'))

    def test_provider_error_and_policy(self):
        def transport(*args):
            raise TimeoutError("private error")
        gateway=ModelPlanner("ollama","test",self.engine.available_tools(),transport=transport)
        outcome=CognitiveEngine(self.core,gateway).prepare("unknown")
        self.assertEqual(outcome.code,"planner_error")
        self.assertNotIn("private error",outcome.text)
        self.assertEqual(CognitiveEngine(Core(self.mem,denied={"cognitive"}),gateway).prepare("unknown").code,"permission_denied")

    def test_backup_new_tables(self):
        self.core.execute("goal-add x - X")
        self.core.execute("pref-set language Arabic")
        target=self.root/"backup.sqlite3"
        snapshot(self.mem.path,target)
        restored=Core(Memory(target))
        self.assertIn("X",restored.execute("goal-show x").text)
        self.assertEqual(restored.execute("pref-get language").text,"Arabic")


if __name__=="__main__":
    unittest.main()
