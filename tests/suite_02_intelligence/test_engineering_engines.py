import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from orion.adapter import dispatch
from orion.core import Core
from orion.memory import Memory
from orion.engineering.engines.registry import run,catalog


def program(inputs,blocks,outputs,interlocks=None):
    return dict(inputs=inputs,blocks=blocks,outputs=outputs,interlocks=interlocks or [])


class GeneralEngineTests(unittest.TestCase):
    def test_motor_latch_multiple_scans(self):
        model=program(["start","stop"],[{"id":"motor","op":"SR","args":["start","stop"]}],["motor"])
        scans=[dict(start=True,stop=False),dict(start=False,stop=False),
               dict(start=True,stop=True),dict(start=False,stop=False)]
        r=run("plc-scan",dict(program=model,scans=scans,scan_ms=100))
        self.assertEqual([s["outputs"]["motor"] for s in r["trace"]],[True,True,False,False])
        self.assertFalse(r["physical_io"])

    def test_pump_timer_counter(self):
        model=program(["level","reset"],[
            {"id":"delay","op":"TON","args":["level"],"preset":200},
            {"id":"count","op":"CTU","args":["level","reset"],"preset":2},
            {"id":"pulse","op":"RISING","args":["level"]}],["delay","count","pulse"])
        scans=[dict(level=v,reset=r) for v,r in [(True,False),(True,False),(False,False),(True,False),(True,True)]]
        trace=run("plc-scan",dict(program=model,scans=scans,scan_ms=100))["trace"]
        self.assertEqual([x["outputs"]["delay"] for x in trace],[False,True,False,False,True])
        self.assertEqual([x["outputs"]["count"] for x in trace],[False,False,False,True,False])
        self.assertEqual([x["outputs"]["pulse"] for x in trace],[True,False,False,True,False])

    def test_interlock_violation_is_reported_not_hidden(self):
        model=program(["a","b"],[{"id":"forward","op":"NOT","args":["a"]},
            {"id":"reverse","op":"NOT","args":["b"]}],["forward","reverse"],[["forward","reverse"]])
        r=run("plc-scan",dict(program=model,scans=[{"a":False,"b":False}],scan_ms=10))
        self.assertFalse(r["interlock_ok"])
        self.assertEqual(r["violations"][0]["pairs"],[["forward","reverse"]])

    def test_plc_rejects_cycles_and_unknown_ops(self):
        for op,args in [("AND",["x","y"]),("EXEC",["x"]),("NOT",["y"])]:
            model=program(["x"],[{"id":"y","op":op,"args":args}],["y"])
            with self.assertRaises(ValueError):
                run("plc-scan",dict(program=model,scans=[{"x":True}],scan_ms=100))

    def test_exact_linear_and_singular(self):
        r=run("linear-solve",dict(matrix=[[2,1],[1,-1]],rhs=[5,1]))
        self.assertEqual(r["solution"],["2","1"])
        self.assertTrue(r["residual_zero"])
        self.assertEqual(run("linear-solve",dict(matrix=[[3]],rhs=[1]))["solution"],["1/3"])
        with self.assertRaises(ValueError):
            run("linear-solve",dict(matrix=[[1,2],[2,4]],rhs=[1,2]))

    def test_general_dc_bridge_network(self):
        r=run("dc-network",dict(nodes=["V","G","X","Y"],fixed_mv={"V":12000,"G":0},
             resistors=[{"a":"V","b":"X","ohm":1000},{"a":"X","b":"G","ohm":1000},
                        {"a":"V","b":"Y","ohm":2000},{"a":"Y","b":"G","ohm":2000},
                        {"a":"X","b":"Y","ohm":3000}]))
        self.assertEqual(r["voltage_v"]["X"],"6")
        self.assertEqual(r["voltage_v"]["Y"],"6")
        self.assertEqual(r["branches"][-1]["current_a"],"0")
        self.assertTrue(r["kcl_verified"])
        with self.assertRaises(ValueError):
            run("dc-network",dict(nodes=["V","G","X","Y"],fixed_mv={"V":1000,"G":0},
                resistors=[{"a":"X","b":"Y","ohm":1000}]))

    def test_signal_spectrum(self):
        r=run("signal-spectrum",dict(samples=[0,1,0,-1,0,1,0,-1],sample_hz=800))
        peak=max(r["bins"],key=lambda v:v["amplitude"])
        self.assertEqual(peak["hz"],200)
        self.assertAlmostEqual(peak["amplitude"],1)

    @unittest.skipUnless(importlib.util.find_spec("control"),"optional scientific packages")
    def test_general_transfer_function(self):
        r=run("control-transfer",dict(numerator=[2],denominator=[1,2],duration_s=4,samples=101))
        self.assertTrue(r["stable"])
        self.assertAlmostEqual(r["response"][-1],1,delta=.001)
        r=run("control-transfer",dict(numerator=[1],denominator=[1,-1],duration_s=1,samples=21))
        self.assertFalse(r["stable"])

    def test_embedded_schema_is_not_board_specific(self):
        schema={"temperature":{"type":"float","min":-40,"max":125},"ready":{"type":"bool"}}
        r=run("embedded-packet",dict(schema=schema,line='{"temperature":25.5,"ready":true}'))
        self.assertFalse(r["hardware_verified"])
        self.assertEqual(r["data"]["temperature"],25.5)
        for bad in ('{"temperature":126,"ready":true}','{"temperature":1,"ready":1}',
                    '{"temperature":1,"ready":true,"command":"write"}'):
            with self.assertRaises(ValueError):
                run("embedded-packet",dict(schema=schema,line=bad))

    def test_equivalence_and_counterexample(self):
        left=program(["A","B"],[{"id":"Y","op":"AND","args":["A","B"]}],["Y"])
        right=program(["A","B"],[{"id":"N1","op":"NOT","args":["A"]},
            {"id":"N2","op":"NOT","args":["B"]},{"id":"N3","op":"OR","args":["N1","N2"]},
            {"id":"Y","op":"NOT","args":["N3"]}],["Y"])
        r=run("logic-equivalence",dict(left=left,right=right))
        self.assertTrue(r["equivalent"])
        self.assertEqual(r["assignments_checked"],4)
        right["blocks"]=[{"id":"Y","op":"OR","args":["A","B"]}]
        r=run("logic-equivalence",dict(left=left,right=right))
        self.assertFalse(r["equivalent"])
        self.assertIsNotNone(r["counterexample"])

    def test_rpc_policy_catalog_and_no_unknown_dispatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            mem=Memory(Path(tmp)/"db.sqlite3")
            core=Core(mem)
            def call(core,method,**kwargs):
                return dispatch(core,json.dumps(dict(protocol=1,method=method,**kwargs)).encode())
            self.assertEqual(len(call(core,"lab-catalog")["engines"]),len(catalog()))
            fields=dict(operation="linear-solve",inputs=dict(matrix=[[2]],rhs=[1]))
            self.assertEqual(call(core,"engineering-engine",**fields)["analysis"]["solution"],["1/2"])
            self.assertEqual(call(Core(mem,denied={"lab"}),"engineering-engine",**fields)["code"],"permission_denied")
            self.assertFalse(call(core,"engineering-engine",operation="shell",inputs={})["ok"])
            self.assertFalse(call(core,"engineering-engine",operation="linear-solve",inputs={"matrix":[[1]],"rhs":[1],"exec":"x"})["ok"])
