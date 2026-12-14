"""Explicit local desktop, voice and screen actions; never model tools."""
import json
import os
import platform
import queue
import subprocess
import time
from pathlib import Path
from types import MappingProxyType

WINDOWS_APPS = MappingProxyType({"notepad":"notepad.exe","calculator":"calc.exe"})


class InteractionError(ValueError):
    pass


class Interaction:
    def __init__(self, core, *, desktop=False, voice=False, vision=False, speech_model=None):
        self.core=core
        self.flags={"desktop":desktop is True,"voice":voice is True,"vision":vision is True}
        self.speech_model=Path(speech_model).expanduser().resolve() if speech_model else None

    def readiness_allowed(self):
        return self.core.system_enabled and self.core.policy.allows("system","read")

    def select_model(self,path):
        self.require("voice")
        from .doctor import model_ready
        folder=Path(path).expanduser().resolve()
        if not model_ready(folder):
            raise InteractionError("Select an extracted Vosk model containing am/final.mdl and conf.")
        self.speech_model=folder

    def allowed(self, feature, permission="read"):
        return self.flags.get(feature,False) and self.core.policy.allows(feature,permission)

    def require(self, feature, permission="read"):
        if not self.allowed(feature,permission):
            raise InteractionError("Feature disabled or denied.")

    def launch(self, name, *, confirmed=False):
        self.require("desktop","write")
        if confirmed is not True or name not in WINDOWS_APPS:
            raise InteractionError("Choose an approved application and confirm.")
        if platform.system()!="Windows":
            raise InteractionError("Application launch is supported on Windows only.")
        root=Path(os.environ.get("SystemRoot","C:/Windows"))
        path=root/"System32"/WINDOWS_APPS[name]
        if not path.is_absolute() or not path.is_file():
            raise InteractionError("System application not available.")
        # No arbitrary path, args, shell or command text.
        subprocess.Popen([str(path)],shell=False,cwd=str(path.parent))
        return "Launch requested: "+name

    def listen(self, *, seconds=5):
        self.require("voice")
        if type(seconds) is not int or not 1<=seconds<=10:
            raise InteractionError("Recording length must be 1–10 seconds.")
        if os.environ.get("ORION_WHISPER"):
            from .arabic_voice import transcribe
            return transcribe(os.environ["ORION_WHISPER"],seconds)
        if self.speech_model is None or not self.speech_model.is_dir():
            raise InteractionError("Select an extracted local Vosk model first.")
        try:
            import sounddevice as sd
            from vosk import Model, KaldiRecognizer
        except ImportError as exc:
            raise InteractionError("Install the optional voice dependencies.") from exc
        # Explicit path: no implicit model download or cloud speech service.
        model=Model(str(self.speech_model))
        rate=int(sd.query_devices(kind="input")["default_samplerate"])
        recognizer=KaldiRecognizer(model,rate)
        chunks=queue.Queue(maxsize=32)
        overflow=[False]
        def callback(indata,frames,timing,status):
            if status:
                overflow[0]=True
            try:
                chunks.put_nowait(bytes(indata))
            except queue.Full:
                overflow[0]=True
        texts=[]
        with sd.RawInputStream(samplerate=rate,blocksize=max(1,rate//10),
                               dtype="int16",channels=1,callback=callback):
            deadline=time.monotonic()+seconds
            while time.monotonic()<deadline:
                try:
                    block=chunks.get(timeout=min(0.2,max(0.001,deadline-time.monotonic())))
                except queue.Empty:
                    continue
                if recognizer.AcceptWaveform(block):
                    texts.append(json.loads(recognizer.Result()).get("text",""))
        texts.append(json.loads(recognizer.FinalResult()).get("text",""))
        if overflow[0]:
            raise InteractionError("Audio input overflow; try recording again.")
        text=" ".join(t for t in texts if t).strip()
        if not text:
            raise InteractionError("No speech recognized.")
        return text[:2048]

    def speak(self,text):
        self.require("voice")
        if not isinstance(text,str) or not text.strip() or len(text)>1500:
            raise InteractionError("Select a non-empty response of at most 1500 characters.")
        if os.environ.get("ORION_PIPER"):
            from .arabic_voice import speak
            return speak(os.environ["ORION_PIPER"],text)
        try:
            import pyttsx3
        except ImportError as exc:
            raise InteractionError("Install the optional voice dependencies.") from exc
        engine=pyttsx3.init()
        try:
            engine.say(text)
            engine.runAndWait()
        finally:
            engine.stop()
        return "Speech finished."

    def capture(self):
        self.require("vision")
        try:
            from PIL import ImageGrab
        except ImportError as exc:
            raise InteractionError("Install the optional vision dependencies.") from exc
        # One explicit capture, primary display, no persistence or provider upload.
        image=ImageGrab.grab(all_screens=False)
        if image.width*image.height>40_000_000:
            image.close()
            raise InteractionError("Screen exceeds the supported pixel limit.")
        return image

    def analyze(self,image):
        self.require("vision")
        from PIL import ImageStat
        small=image.convert("RGB")
        try:
            small.thumbnail((256,256))
            rgb=tuple(round(v) for v in ImageStat.Stat(small).mean)
        finally:
            small.close()
        return f"Screen: {image.width} × {image.height} pixels\nMean RGB (sampled): {rgb}\nLocal pixel analysis; no scene interpretation."

    def ocr(self,image,language="eng"):
        self.require("vision")
        if language not in {"eng","ara","eng+ara"}:
            raise InteractionError("Unsupported OCR language.")
        try:
            import pytesseract
        except ImportError as exc:
            raise InteractionError("Install OCR dependencies and Tesseract locally.") from exc
        # Tesseract is an explicitly installed local executable, never a model provider.
        return pytesseract.image_to_string(image,lang=language,timeout=15).strip()[:4096] or "(no text recognized)"
