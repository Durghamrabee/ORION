import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime,timezone
from pathlib import Path
from unittest.mock import patch

from orion.core import Core, COMMANDS
from orion.memory import Memory
from orion.workspace import Workspace, MAX_BYTES
from orion.cognition import CognitiveEngine
from orion.adapter import dispatch
from orion.config import Settings
from orion.system import SYSTEM_COMMANDS, SystemUnavailable


class SystemTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.mem=Memory(self.root/"data.sqlite3")
        self.folder=self.root/"workspace"
        self.folder.mkdir()
        self.workspace=Workspace(self.folder)
        self.core=Core(self.mem,system_enabled=True,workspace=self.workspace,
                       clock=lambda:datetime(2027,1,1,tzinfo=timezone.utc))

    def test_system_off_by_default(self):
        core=Core(self.mem)
        for name in SYSTEM_COMMANDS:
            self.assertEqual(core.execute(name).code,"permission_denied")
            self.assertNotIn(COMMANDS[name].usage,core.execute("help").text.splitlines())

    def test_system_policy_and_restriction(self):
        denied=Core(self.mem,system_enabled=True,denied={"system"})
        self.assertEqual(denied.execute("system-info").code,"permission_denied")
        self.assertEqual(Core(self.mem,system_enabled=True,denied={"file-read"},workspace=self.workspace).execute("file-read x.txt").code,"permission_denied")
        child=self.core.restricted(self.core.policy.restrict({"read"},{"system"}))
        self.assertEqual(child.execute("system-info").code,"permission_denied")
        child=self.core.restricted(self.core.policy.restrict({"read"}))
        self.assertTrue(child.execute("system-info").ok)

    def test_platform_and_hardware(self):
        result=self.core.execute("system-info")
        self.assertTrue(result.ok)
        self.assertIn("os=",result.text)
        if sys.platform=="win32":
            self.assertIn("windows_version=",result.text)
        self.assertIn("logical_cpus=",self.core.execute("hardware-info").text)
        self.assertFalse(self.core.execute("system-info extra").ok)

    @unittest.skipUnless(importlib.util.find_spec("psutil"),"optional system dependency")
    def test_real_metrics_and_passive_network(self):
        result=self.core.execute("system-metrics")
        self.assertTrue(result.ok,result.text)
        values=dict(line.split("=",1) for line in result.text.splitlines())
        self.assertTrue(0<=float(values["cpu_percent"])<=100)
        self.assertTrue(0<=float(values["ram_percent"])<=100)
        self.assertGreater(int(values["ram_total_bytes"]),0)
        network=self.core.execute("network-status")
        self.assertTrue(network.ok)
        self.assertIn("internet_reachability=not_tested",network.text)

    def test_optional_dependency_error(self):
        with patch("orion.system.psutil_backend",side_effect=SystemUnavailable("Missing dependency")):
            self.assertEqual(self.core.execute("system-metrics").code,"dependency_missing")
            self.assertEqual(self.core.execute("network-status").code,"dependency_missing")
            self.assertTrue(self.core.execute("hardware-info").ok)

    @unittest.skipUnless(importlib.util.find_spec("psutil"),"optional system dependency")
    def test_probe_error_is_not_storage_error(self):
        import psutil
        with patch("orion.system.psutil_backend",return_value=psutil):
            with patch.object(psutil,"cpu_percent",side_effect=psutil.AccessDenied()):
                self.assertEqual(self.core.execute("system-metrics").code,"probe_error")
            with patch.object(psutil,"net_if_stats",side_effect=OSError("test")):
                self.assertEqual(self.core.execute("network-status").code,"probe_error")
            with patch.object(psutil,"virtual_memory",side_effect=psutil.AccessDenied()):
                self.assertEqual(self.core.execute("hardware-info").code,"probe_error")

    def test_application_catalog_no_launch(self):
        with patch("orion.system.shutil.which",return_value="trusted-test") as which:
            self.assertIn("found_on_path=true",self.core.execute("app-check git").text)
            self.assertIn("launched=false",self.core.execute("app-check git").text)
            self.assertFalse(self.core.execute("app-check arbitrary.exe").ok)
            self.assertTrue(which.called)
        self.assertIn("python:",self.core.execute("applications").text)

    def test_workspace_listing_and_utf8(self):
        (self.folder/"Report 1.txt").write_text("أوريون",encoding="utf-8")
        (self.folder/"private.key").write_text("hidden",encoding="utf-8")
        (self.folder/"nested").mkdir()
        self.assertEqual(self.core.execute("files").text,"Report 1.txt")
        self.assertEqual(self.core.execute("file-read Report 1.txt").text,"أوريون")
        self.assertIn("bytes=",self.core.execute("file-info Report 1.txt").text)
        self.assertEqual(self.core.execute("file-read private.key").code,"file_error")
        self.assertEqual(Core(self.mem,system_enabled=True).execute("files").code,"workspace_required")

    def test_workspace_traversal_and_reserved(self):
        (self.root/"secret.txt").write_text("private",encoding="utf-8")
        for name in ("../secret.txt","..\\secret.txt","C:\\secret.txt","/secret.txt","CON.txt","file.txt:stream","a/b.txt"):
            self.assertEqual(self.core.execute("file-read "+name).code,"file_error")
        with self.assertRaises(ValueError):
            Workspace(Path("relative"))

    def test_symlink_and_hardlink_refused(self):
        outside=self.root/"outside.txt"
        outside.write_text("outside",encoding="utf-8")
        link=self.folder/"link.txt"
        try:
            link.symlink_to(outside)
        except (OSError,NotImplementedError):
            pass
        else:
            self.assertEqual(self.core.execute("file-read link.txt").code,"file_error")
            self.assertNotIn("link.txt",self.core.execute("files").text.splitlines())
        hard=self.folder/"hard.txt"
        try:
            os.link(outside,hard)
        except (OSError,NotImplementedError):
            pass
        else:
            self.assertEqual(self.core.execute("file-read hard.txt").code,"file_error")

    def test_read_bounds_and_encoding(self):
        (self.folder/"large.txt").write_bytes(b"a"*(MAX_BYTES+1))
        (self.folder/"binary.txt").write_bytes(b"\xff")
        (self.folder/"null.txt").write_bytes(b"x\x00")
        for name in ("large.txt","binary.txt","null.txt"):
            self.assertEqual(self.core.execute("file-read "+name).code,"file_error")

    def test_notifications_respect_policy(self):
        self.core.execute("remind 2027-01-01T00:00:00Z Review")
        self.assertIn("Review",self.core.execute("notifications").text)
        restricted=Core(self.mem,system_enabled=True,denied={"due"})
        self.assertEqual(restricted.execute("notifications").code,"permission_denied")

    def test_hardware_simulation(self):
        self.core.execute("device-add plc status,telemetry Test PLC")
        result=self.core.execute("hardware-check plc")
        self.assertTrue(result.ok)
        self.assertIn("mode=simulation",result.text)
        self.assertIn("connected=false",result.text)
        self.assertEqual(self.core.execute("hardware-check unknown").code,"not_found")
        denied=Core(self.mem,system_enabled=True,denied={"device-show"})
        self.assertEqual(denied.execute("hardware-check plc").code,"permission_denied")

    def test_excluded_from_automation_and_rpc(self):
        self.assertFalse(SYSTEM_COMMANDS & set(CognitiveEngine(self.core).available_tools()))
        self.assertEqual(self.core.execute_workflow(["file-read x.txt"]).code,"permission_denied")
        self.assertFalse(self.core.execute('queue-add 3 request_system_01 ["system-info"]').ok)
        self.assertFalse(dispatch(self.core,b'{"protocol":1,"method":"file-read"}')["ok"])

    def test_cli_opt_in_and_workspace(self):
        (self.folder/"test.txt").write_text("local content",encoding="utf-8")
        cmd=[sys.executable,"-m","orion","--db",str(self.mem.path)]
        def run(*args):
            return subprocess.run(cmd+list(args),capture_output=True,text=True,encoding="utf-8",
                                  env={**os.environ,"PYTHONUTF8":"1"},timeout=20)
        self.assertEqual(run("--command","system-info").returncode,1)
        self.assertEqual(run("--workspace",str(self.folder),"--command","files").returncode,2)
        result=run("--system","--workspace",str(self.folder),"--command","file-read test.txt","--json")
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(json.loads(result.stdout)["text"],"local content")

    def test_config_system_deny(self):
        path=self.root/"config.json"
        path.write_text('{"denied_commands":["system"]}',encoding="utf-8")
        self.assertEqual(Settings.load(path).denied,{"system"})


if __name__=="__main__":
    unittest.main()
