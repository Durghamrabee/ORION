# ORION Desktop v0.2.2

A Tk desktop interface with dark cyan dashboard, request/response view,
exact-plan approval, simulation, task shortcuts and opt-in system metrics.
The cognitive engine remains the authority. An explicitly selected model
provider can propose plans but never call desktop, audio or screen actions.
There is no automatic speech execution; a recognized phrase is placed in the
input field for review and Send.

## Windows installation

In PowerShell at the repository root with Python 3.10 or 3.12 and Tk installed:

    python -m pip install -e ".[system,voice,vision]"
    python -m orion --gui --system --desktop --voice --vision

Voice: install/extract a compatible English or Arabic Vosk model from
https://alphacephei.com/vosk/models and pass --speech-model with its local path.
Audio is recorded for five seconds only on explicit confirmation. Vosk and
sounddevice operate locally. pyttsx3 uses installed system voices; Arabic
pronunciation depends on available voices. No audio files or automatic uploads.
OCR uses separately installed Tesseract and its eng/ara language data on PATH;
Python dependencies alone do not install the native OCR executable.
Capture/preview and pixel statistics work without Tesseract.

    python -m orion --gui --system --desktop --voice --vision --speech-model "C:/ORION/models/arabic"

Optional flags default off. The local configuration can deny desktop, voice or
vision independently. Desktop launches only Notepad and Calculator through fixed
System32 paths, explicit confirmation and write permission; no keyboard injection,
arbitrary shell, process termination, external window management or audio volume
control. Voice and vision require read permission and explicit click confirmation.
Screen capture is primary display, once per request, previewed in memory; OCR is
a separate explicit click. Screen content is never automatically passed to the
model. Sending recognized or copied text through an enabled cloud planner may
transmit that text; review it first. No screenshot or audio history is stored by
ORION. Local OS libraries may use temporary files (e.g. Tesseract).

Tk actions are serialized through one worker and completed on the UI thread.
The app is not a production kiosk, service or secure screen sandbox. Desktop
hardware, native speech, Arabic model accuracy and screen capture on the owner's
Windows computer still require acceptance testing. CI tests core, mocked adapters,
Pillow image analysis, and GUI construction under a Linux virtual display.

Schema v9 is unchanged. This release also fixes Windows workspace listing: full
Path.lstat provides link counts that Windows DirEntry.stat omits. See
https://docs.python.org/3.12/library/os.html#os.DirEntry.stat.
