import importlib.util
import json
import math
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from orion.adapter import dispatch
from orion.core import Core
from orion.memory import Memory
from orion.engineering.plc import Timing,state_at,simulate
from orion.engineering.telemetry import parse_line
from orion.engineering.science import polynomial,step_response
from orion.engineering.spice import divider


class EngineeringTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.core=Core(Memory(Path(temp.name)/"db.sqlite3"))

    def rpc(self,method,**data):
        return dispatch(self.core,json.dumps({"protocol":1,"method":method,**data}).encode())

    def test_plc_boundaries(self):
        timing=Timing(10,3,2)
        for second,phase in [(0,"A_GREEN"),(9,"A_GREEN"),(10,"A_YELLOW"),
                (13,"ALL_RED_AB"),(15,"B_GREEN"),(25,"B_YELLOW"),
                (28,"ALL_RED_BA"),(30,"A_GREEN")]:
            self.assertEqual(state_at(second,timing)["phase"],phase)
        for g in (1,3,10,60):
            for y in (1,3,60):
                for r in (1,2,60):
                    trace=simulate(360,g,y,r)
                    self.assertTrue(trace["interlock_ok"])
                    self.assertFalse(trace["physical_io"])
        self.assertTrue(all(x["a"]==x["b"]=="red" for x in simulate(60,enabled=False)["trace"]))

    def test_plc_rpc_validation(self):
        fields=dict(seconds=35,green_s=10,yellow_s=3,all_red_s=2,enabled=True)
        self.assertTrue(self.rpc("engineering-plc",**fields)["analysis"]["interlock_ok"])
        for field,value in (("seconds",361),("green_s",0),("yellow_s",True),("enabled",1)):
            self.assertFalse(self.rpc("engineering-plc",**{**fields,field:value})["ok"])

    def test_telemetry(self):
        line='{"protocol":1,"seq":0,"uptime_ms":1000,"adc_raw":2048}'
        self.assertEqual(parse_line(line)["adc_raw"],2048)
        self.assertFalse(self.rpc("engineering-telemetry",line=line)["analysis"]["hardware_verified"])
        for bad in (line.replace("2048","4096"),line.replace('"seq":0','"seq":true'),
                    line.replace('"seq":0','"seq":0,"seq":1'),line[:-1]+',"command":"write"}'):
            self.assertFalse(self.rpc("engineering-telemetry",line=bad)["ok"])

    def test_symbolic_invalid_input(self):
        for coeff in ([0,1],["x",1],[1,2,3,4],[],[True,1]):
            self.assertFalse(self.rpc("engineering-symbolic",coefficients=coeff)["ok"])
        self.assertFalse(self.rpc("engineering-control",wn=0,zeta=1)["ok"])

    @unittest.skipUnless(importlib.util.find_spec("sympy"),"optional SymPy")
    def test_symbolic_exact(self):
        result=polynomial([1,-5,6])
        self.assertEqual(set(result["roots"]),{"2","3"})
        self.assertTrue(result["verified"])
        self.assertTrue(polynomial([1,0,1])["verified"])
        self.assertEqual(polynomial([2,-1])["roots"],["1/2"])

    @unittest.skipUnless(importlib.util.find_spec("control"),"optional control")
    def test_control_reference(self):
        result=step_response(10,0.5)
        self.assertTrue(result["stable"])
        self.assertAlmostEqual(result["dc_gain"],1)
        self.assertAlmostEqual(result["sampled_overshoot_percent"],100*math.exp(-math.pi*0.5/math.sqrt(.75)),delta=.2)
        self.assertEqual(len(result["response"]),101)
        self.assertAlmostEqual(result["response"][0],0)
        self.assertAlmostEqual(result["response"][-1],1,delta=.002)

    @unittest.skipUnless(shutil.which("ngspice"),"optional ngspice")
    def test_ngspice_divider(self):
        r=divider(12,1000,2000)
        self.assertTrue(r["verified"],r)
        self.assertAlmostEqual(r["output_v"],8,places=5)

    def test_ngspice_injection_rejected(self):
        with patch("orion.engineering.spice.shutil.which") as exe:
            with self.assertRaises(ValueError):
                divider("12\n.control",1000,2000)
            exe.assert_not_called()

    def test_lab_policy_consistent(self):
        self.core=Core(self.core.memory,denied={"lab"})
        self.assertEqual(self.rpc("engineering-symbolic",coefficients=[1,2])["code"],"permission_denied")
