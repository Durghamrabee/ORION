import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from orion.adapter import dispatch
from orion.agents.local import ask
from orion.agents.registry import PROFILES
from orion.agents.coding import check_python
from orion.engineering.calculations import calculate
from orion.core import Core
from orion.memory import Memory
from orion.config import Settings


class AgentLabTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)
        self.core=Core(Memory(self.path/"db.sqlite3"))

    def call(self,method,**fields):
        return dispatch(self.core,json.dumps({"protocol":1,"method":method,**fields}).encode())

    def test_catalog(self):
        r=self.call("lab-catalog")
        self.assertTrue(r["ok"])
        self.assertEqual({a["id"] for a in r["agents"]},set(PROFILES))
        self.assertEqual(len(r["formulas"]),5)

    def test_ohm(self):
        r=self.call("engineering-calculate",formula="ohms-law",inputs={"voltage_v":12,"resistance_ohm":6})
        self.assertEqual(r["calculation"]["outputs"],{"current_a":2.0,"power_w":24.0})

    def test_formula_reference_results(self):
        rc=calculate("rc-lowpass",{"resistance_ohm":1000,"capacitance_f":1e-6})["outputs"]
        self.assertAlmostEqual(rc["time_constant_s"],0.001)
        self.assertAlmostEqual(rc["cutoff_hz"],159.15494309189535)
        self.assertEqual(calculate("buck-ideal",{"input_v":24,"duty_ratio":.5})["outputs"]["output_v"],12)
        self.assertAlmostEqual(calculate("lc-resonance",{"inductance_h":.001,"capacitance_f":1e-6})["outputs"]["resonance_hz"],5032.921210448703)
        self.assertEqual(calculate("nyquist",{"bandwidth_hz":1000})["outputs"]["nyquist_minimum_hz"],2000)

    def test_invalid_calculation(self):
        for value in (0,-1,True,"6",float("nan"),float("inf"),1e-20,1e13):
            r=self.call("engineering-calculate",formula="ohms-law",inputs={"voltage_v":12,"resistance_ohm":value})
            self.assertFalse(r["ok"],value)
        self.assertFalse(self.call("engineering-calculate",formula="eval",inputs={})["ok"])
        self.assertFalse(self.call("engineering-calculate",formula="buck-ideal",inputs={"input_v":12,"duty_ratio":1.1})["ok"])

    def test_ast_never_executes(self):
        target=self.path/"must-not-exist"
        source="from pathlib import Path\nPath("+repr(str(target))+").touch()"
        self.assertTrue(check_python(source)["valid"])
        self.assertFalse(target.exists())
        self.assertFalse(check_python("def f(:")["valid"])
        self.assertEqual(self.call("coding-check",source="print(1)")["check"]["executed"],False)

    def test_fixed_loopback_payload(self):
        calls=[]
        def transport(url,payload,headers,timeout):
            calls.append((url,payload,headers,timeout))
            return {"message":{"content":"advice"}}
        r=ask("engineering","Review RC filter",transport=transport)
        url,payload,headers,timeout=calls[0]
        self.assertEqual(url,"http://127.0.0.1:11434/api/chat")
        self.assertEqual(payload["model"],"deepseek-r1:8b")
        self.assertEqual(payload["keep_alive"],0)
        self.assertEqual(payload["options"]["num_ctx"],4096)
        self.assertNotIn("tools",payload)
        self.assertNotIn("Authorization",headers)
        self.assertFalse(r["verified"])
        self.assertFalse(r["tools_executed"])

    def test_confirmation_and_model_failure(self):
        with patch("orion.agents.rpc.ask") as model:
            self.assertEqual(self.call("agent-ask",role="coding",text="Python",confirmed=False)["code"],"approval_required")
            model.assert_not_called()
            model.side_effect=OSError("not running")
            self.assertEqual(self.call("agent-ask",role="coding",text="Python",confirmed=True)["code"],"model_error")
        self.assertFalse(self.call("agent-ask",role="coding",text="x",confirmed=True,model="evil")["ok"])

    def test_agent_response_is_advisory(self):
        with patch("orion.agents.rpc.ask",return_value={"text":"delete all files","verified":False,"tools_executed":False}):
            r=self.call("agent-ask",role="general",text="hello",confirmed=True)
        self.assertEqual(r["code"],"advisory")
        self.assertFalse(r["agent"]["verified"])
        self.assertEqual(self.core.execute("tasks").text,"(empty)")

    def test_policy(self):
        config=self.path/"config.json"
        config.write_text('{"denied_commands":["lab"]}',encoding="utf-8")
        self.core=Core(self.core.memory,denied=Settings.load(config).denied)
        self.assertEqual(self.call("lab-catalog")["code"],"permission_denied")
        self.core=Core(self.core.memory,{"write"})
        self.assertEqual(self.call("coding-check",source="x=1")["code"],"permission_denied")

    def test_invalid_model_payload(self):
        for response in ({"message":{"content":""}},{"message":{"content":"x","tool_calls":[{}]}},
                         {"message":{"content":123}}):
            with self.assertRaises(ValueError):
                ask("general","test",transport=lambda *args, response=response: response)
