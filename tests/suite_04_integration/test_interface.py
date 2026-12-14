import importlib.util
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch,Mock
from orion.core import Core
from orion.memory import Memory
from orion.gui import Controller
from orion.interaction import Interaction,InteractionError
from orion.config import Settings
from orion.workspace import Workspace
from orion.cognition import CognitiveEngine


class InterfaceTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.core=Core(Memory(self.root/"db.sqlite3"))

    def test_preview_cancel_and_approve(self):
        c=Controller(self.core)
        plan=c.prepare("add task Review").plan
        self.assertEqual(c.execute(plan).code,"approval_required")
        self.assertEqual(c.simulate(plan).code,"simulated")
        self.assertIn("open_tasks=0",self.core.execute("stats").text)
        self.assertTrue(c.execute(plan,True).ok)
        self.assertIn("Review",self.core.execute("tasks").text)

    def test_read_and_policy(self):
        reader=Controller(Core(self.core.memory,{"read"}))
        self.assertTrue(reader.execute(reader.prepare("show tasks").plan).ok)
        self.assertEqual(reader.prepare("add task x").code,"permission_denied")

    def test_features_default_off(self):
        actions=Interaction(self.core)
        for feature in ("desktop","voice","vision"):
            self.assertFalse(actions.allowed(feature))
        for fn in (actions.capture,actions.listen,lambda:actions.launch("notepad",confirmed=True),lambda:actions.speak("hello")):
            with self.assertRaises(InteractionError):
                fn()

    def test_deny_and_readonly(self):
        denied=Interaction(Core(self.core.memory,denied={"voice","vision","desktop"}),voice=True,vision=True,desktop=True)
        self.assertFalse(denied.allowed("voice"))
        self.assertFalse(denied.allowed("vision"))
        self.assertFalse(denied.allowed("desktop","write"))
        reader=Interaction(Core(self.core.memory,{"read"}),desktop=True)
        self.assertFalse(reader.allowed("desktop","write"))

    def test_desktop_confirm_fixed_launch(self):
        actions=Interaction(self.core,desktop=True)
        with patch("orion.interaction.platform.system",return_value="Windows"),patch("orion.interaction.Path.is_file",return_value=True),patch("orion.interaction.subprocess.Popen") as launch:
            with self.assertRaises(InteractionError):
                actions.launch("notepad")
            with self.assertRaises(InteractionError):
                actions.launch("cmd",confirmed=True)
            self.assertFalse(launch.called)
            with patch.dict(os.environ,{"SystemRoot":str(self.root)}):
                self.assertIn("notepad",actions.launch("notepad",confirmed=True))
            args,kw=launch.call_args
            self.assertEqual(len(args[0]),1)
            self.assertTrue(args[0][0].endswith("notepad.exe"))
            self.assertFalse(kw["shell"])

    def test_voice_model_required(self):
        actions=Interaction(self.core,voice=True)
        with self.assertRaises(InteractionError):
            actions.listen()
        with self.assertRaises(InteractionError):
            actions.speak("x"*1501)

    def test_voice_offline_mock(self):
        import sys
        model_dir=self.root/"model"
        model_dir.mkdir()
        sd=Mock()
        sd.query_devices.return_value={"default_samplerate":16000}
        stream=Mock()
        stream.__enter__=Mock(return_value=stream)
        stream.__exit__=Mock(return_value=False)
        sd.RawInputStream.return_value=stream
        vosk=Mock()
        vosk.KaldiRecognizer.return_value.FinalResult.return_value='{"text":"show tasks"}'
        speaker=Mock()
        actions=Interaction(self.core,voice=True,speech_model=model_dir)
        with patch.dict(sys.modules,{"sounddevice":sd,"vosk":vosk,"pyttsx3":speaker}),patch("orion.interaction.time.monotonic",side_effect=[0,2]):
            self.assertEqual(actions.listen(seconds=1),"show tasks")
            self.assertEqual(actions.speak("hello"),"Speech finished.")
        vosk.Model.assert_called_once_with(str(model_dir.resolve()))
        speaker.init.return_value.say.assert_called_once_with("hello")

    @unittest.skipUnless(importlib.util.find_spec("PIL"),"optional Pillow")
    def test_vision_mock(self):
        from PIL import Image
        actions=Interaction(self.core,vision=True)
        image=Image.new("RGB",(64,32),(10,20,30))
        with patch("PIL.ImageGrab.grab",return_value=image) as grab:
            self.assertIs(actions.capture(),image)
            grab.assert_called_once_with(all_screens=False)
        self.assertIn("(10, 20, 30)",actions.analyze(image))
        image.close()

    @unittest.skipUnless(importlib.util.find_spec("pytesseract"),"optional OCR dependency")
    def test_ocr_mock(self):
        import pytesseract
        actions=Interaction(self.core,vision=True)
        image=Mock()
        with patch.object(pytesseract,"image_to_string",return_value="Read text") as ocr:
            self.assertEqual(actions.ocr(image,"ara"),"Read text")
            ocr.assert_called_once_with(image,lang="ara",timeout=15)
        with self.assertRaises(InteractionError):
            actions.ocr(image,"invalid")

    def test_external_features_not_model_tools(self):
        self.assertTrue({"desktop","voice","vision"}.isdisjoint(CognitiveEngine(self.core).available_tools()))
        path=self.root/"config.json"
        path.write_text('{"denied_commands":["desktop","voice","vision"]}',encoding="utf-8")
        self.assertEqual(Settings.load(path).denied,{"desktop","voice","vision"})

    def test_workspace_uses_full_stat(self):
        directory=self.root/"workspace"
        directory.mkdir()
        (directory/"Report.txt").write_text("hello")
        self.assertEqual(Workspace(directory).listing(),["Report.txt"])

    @unittest.skipUnless(os.environ.get("ORION_GUI_SMOKE")=="1","requires graphical display")
    def test_gui_constructs_and_closes(self):
        import tkinter as tk
        from orion.gui import Window
        root=tk.Tk()
        window=Window(root,self.core)
        root.update_idletasks()
        self.assertIn("ORION",root.title())
        # Exercise actual GUI workflow on the virtual display, not only construction.
        import time
        def wait():
            deadline=time.monotonic()+5
            while window.busy and time.monotonic()<deadline:
                root.update()
                time.sleep(0.01)
            self.assertFalse(window.busy)
        window.request("add task GUI release")
        wait()
        self.assertIsNotNone(window.pending)
        original=window.pending
        window.request("show tasks")
        self.assertIs(window.pending,original)
        self.assertFalse(window.busy)
        window.simulate()
        wait()
        self.assertNotIn("GUI release",self.core.execute("tasks").text)
        with patch.object(window.messagebox,"askyesno",return_value=True):
            window.approve()
            wait()
        self.assertIsNone(window.pending)
        self.assertIn("GUI release",self.core.execute("tasks").text)
        window.clear()
        window.close()


if __name__=="__main__":
    unittest.main()
