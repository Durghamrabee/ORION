# ORION Flutter desktop — first integration

English Material 3 command center with responsive layout, animated Omega orb,
real core plan review/simulation/approval, on-demand system metrics, dependency
readiness, and optional confirmed local audio/screen/application actions.
No sample status or metrics are presented as actual measurements.

## Windows
Run Setup-ORION.cmd first. Install Flutter SDK (CI uses 3.29.3) and Visual Studio 2022
with Desktop development with C++, then run flutter doctor -v.
Start-ORION-Flutter.cmd generates the native Windows runner with Flutter's official
template and runs the app. Use Start-ORION-Flutter.cmd full to enable local interaction.
For Vosk, set ORION_SPEECH_MODEL to an extracted local model directory in the
terminal before launching; install optional voice packages using setup.
Tesseract and both English/Arabic OCR language files are needed for Screen OCR.
Existing Tkinter remains supported.

Local process transport uses an installed Python package, ORION_PYTHON points to
the interpreter in .venv; no HTTP listener or network. Each request starts a new
python -m orion --rpc --system process, closes stdin, reads bounded JSON stdout.
No shell, arbitrary method, unreviewed model tool, or automatic microphone/screen.
The local UI and OS account are trusted, not a remote authorization boundary.
The rules planner is used; optional Ollama/OpenAI planner still available through
the original CLI/Tkinter. Mobile layout is responsive but Android/iOS connection
is intentionally disconnected: no mobile build, secure pairing or remote API yet.
Screenshot preview is a bounded in-memory JPEG and optional OCR of the same
capture; no cloud upload. Native device tests still required.
CI tests widgets, real Python round-trip, analyze and Windows release build.
Windows build artifacts require a separate Python installation with ORION package
and ORION_PYTHON environment variable. They are not self-contained installers.

## Build compatibility and distribution
CI uses Windows Server 2022 with Visual Studio 2022 (MSVC and CMake), rather than windows-latest, to match the pinned Flutter SDK. The executable and supporting DLL/data files are distributed together. Extract all files, set ORION_PYTHON to the absolute path of the Python interpreter with the ORION package installed, then use Launch-ORION.cmd. Optional ORION_FULL=1 and ORION_SPEECH_MODEL remain supported. This package does not bundle Python or native voice/OCR dependencies.
