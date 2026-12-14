import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from orion.core import Core
from orion.memory import Memory
from orion.adapter import dispatch
from orion.interaction import Interaction

class DesktopRPCTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.core=Core(Memory(Path(temp.name)/"db.sqlite3"),system_enabled=True)
    def call(self,method,interaction=None,**fields):
        return dispatch(self.core,json.dumps({"protocol":1,"method":method,**fields}).encode(),interaction=interaction)
    def test_confirm_and_policy(self):
        disabled=Interaction(self.core)
        self.assertEqual(self.call("desktop-launch",disabled,name="notepad")["code"],"approval_required")
        self.assertFalse(self.call("desktop-launch",disabled,name="notepad",confirmed=True)["ok"])
        self.assertFalse(self.call("desktop-launch",name="notepad",confirmed=True)["ok"])
    def test_exact_desktop_request(self):
        mock=Mock()
        mock.launch.return_value="Launch requested"
        self.assertTrue(self.call("desktop-launch",mock,name="notepad",confirmed=True)["ok"])
        mock.launch.assert_called_once_with("notepad",confirmed=True)
        self.assertFalse(self.call("desktop-launch",mock,name="notepad",confirmed=True,extra=True)["ok"])
    def test_readiness_requires_system_inspection(self):
        for core in (Core(self.core.memory), Core(self.core.memory,system_enabled=True,denied={"system"}),
                     Core(self.core.memory,{"write"},system_enabled=True)):
            interaction=Interaction(core)
            self.assertFalse(interaction.readiness_allowed())
            self.assertEqual(self.call("readiness",interaction)["code"],"permission_denied")
        self.assertTrue(self.call("readiness",Interaction(self.core))["ok"])

    @unittest.skipUnless(importlib.util.find_spec("PIL"),"optional Pillow")
    def test_screen_preview(self):
        from PIL import Image
        mock=Mock()
        mock.capture.return_value=Image.new("RGB",(40,20))
        mock.analyze.return_value="screen"
        self.assertFalse(self.call("screen-preview",mock,confirmed=False)["ok"])
        result=self.call("screen-preview",mock,confirmed=True)
        self.assertTrue(result["ok"])
        self.assertGreater(len(result["image"]),10)
        mock.ocr.assert_not_called()
    def test_metrics_read_gate(self):
        denied=Core(self.core.memory)
        raw=b'{"protocol":1,"method":"system-metrics"}'
        self.assertEqual(dispatch(denied,raw)["code"],"permission_denied")
        self.assertFalse(self.call("file-read",name="private.txt")["ok"])
    def test_bad_method_type(self):
        self.assertFalse(dispatch(self.core,b'{"protocol":1,"method":[]}')["ok"])
