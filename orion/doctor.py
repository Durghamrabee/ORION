"""Non-invasive first-run dependency report. Does not open the user's database."""
import argparse
import importlib.util
import json
import platform
import shutil
import sys
from pathlib import Path
from . import __version__


def installed(name):
    try:
        return importlib.util.find_spec(name) is not None
    except (ValueError, ImportError, AttributeError):
        return False


def model_ready(path):
    if path is None:
        return False
    try:
        folder=Path(path).expanduser()
        return folder.is_dir() and (folder/"am"/"final.mdl").is_file() and (folder/"conf").is_dir()
    except (OSError, ValueError):
        return False


def report(model=None):
    return {
        "version":__version__,
        "platform":platform.system(),
        "python":platform.python_version(),
        "checks":{
            "python_supported":sys.version_info >= (3,10),
            "tkinter":installed("tkinter") and installed("_tkinter"),
            "metrics":installed("psutil"),
            "gpu_nvml":installed("pynvml"),
            "database_encryption":installed("sqlcipher3"),
            "semantic_search":installed("faiss") and installed("numpy"),
            "document_readers":all(installed(n) for n in ("pypdf","docx","openpyxl")),
            "pdf_export":installed("reportlab"),
            "whisper":installed("faster_whisper"),
            "piper":installed("piper"),
            "vault":installed("cryptography"),
            "voice_input_packages":installed("vosk") and installed("sounddevice"),
            "voice_model_files":model_ready(model),
            "voice_output_package":installed("pyttsx3"),
            "screen_package":installed("PIL"),
            "ocr_packages":installed("pytesseract"),
            "ocr_executable_on_path":shutil.which("tesseract") is not None,
        },
        "native_devices_tested":False,
    }


def main(argv=None):
    parser=argparse.ArgumentParser(description="Inspect ORION installation without accessing user data")
    parser.add_argument("--speech-model",type=Path)
    parser.add_argument("--json",action="store_true")
    args=parser.parse_args(argv)
    data=report(args.speech_model)
    if args.json:
        print(json.dumps(data,ensure_ascii=True))
    else:
        print("ORION "+data["version"]+" / "+data["platform"]+" / Python "+data["python"])
        for name,ok in data["checks"].items():
            print(f"{name}: {'available' if ok else 'missing or not configured'}")
        print("Native microphone, audio, screen and OCR language data require manual verification.")
    return 0 if data["checks"]["python_supported"] and data["checks"]["tkinter"] else 1


if __name__=="__main__":
    raise SystemExit(main())
