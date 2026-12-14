import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from orion import __version__
from orion.doctor import report,model_ready
from orion.core import Core
from orion.memory import Memory
from orion.interaction import Interaction,InteractionError


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)

    def test_doctor_does_not_create_database(self):
        result=report(self.root/"missing")
        self.assertEqual(result["version"],__version__)
        self.assertFalse(result["native_devices_tested"])
        self.assertFalse(result["checks"]["voice_model_files"])
        self.assertEqual(list(self.root.iterdir()),[])

    def test_model_selection_requires_permission_and_files(self):
        folder=self.root/"model"
        folder.mkdir()
        core=Core(Memory(self.root/"db.sqlite3"))
        voice=Interaction(core,voice=True)
        with self.assertRaises(InteractionError):
            voice.select_model(folder)
        (folder/"am").mkdir()
        (folder/"am"/"final.mdl").touch()
        (folder/"conf").mkdir()
        self.assertTrue(model_ready(folder))
        voice.select_model(folder)
        self.assertEqual(voice.speech_model,folder.resolve())
        with self.assertRaises(InteractionError):
            Interaction(core).select_model(folder)

    def test_doctor_json_cli(self):
        result=subprocess.run([sys.executable,"-m","orion.doctor","--json"],
                              capture_output=True,text=True,encoding="utf-8",timeout=15)
        data=json.loads(result.stdout)
        self.assertEqual(data["version"],__version__)
        self.assertIn("tkinter",data["checks"])
        self.assertFalse(data["native_devices_tested"])

    def test_missing_optional_dependencies_are_reported(self):
        with patch("orion.doctor.installed",return_value=False),patch("orion.doctor.shutil.which",return_value=None):
            data=report()
        self.assertFalse(data["checks"]["voice_input_packages"])
        self.assertFalse(data["checks"]["ocr_executable_on_path"])
