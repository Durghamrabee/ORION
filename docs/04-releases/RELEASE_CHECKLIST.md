# First release candidate — 1.0.0rc1

Scope freeze: core, local cognitive planner, notes/tasks/goals/reminders, approval,
simulation, queue, supervisor, local system inspection, GUI, optional offline voice,
fixed Windows app launch, one-shot screen/OCR, backup and recovery.

## Automated gates
- Python 3.10 and 3.12 on Windows/Linux: existing regression suite and benchmarks.
- Linux virtual display: construct GUI, prepare a real plan, simulate, approve and clear.
- Windows packaging job: build wheel/sdist; fresh wheel installation outside source
  directory; version, health, dependency doctor; optional package install/import.
- No CI dependency on live API keys, microphone, OCR language packs or physical hardware.
- CI results must be checked at the actual release commit, not inferred from previous runs.
- Source distribution must preserve the repository documentation, scripts, Dart source and test suites.
- See [verified baseline](VERIFICATION.md) for immutable build evidence.

## Owner acceptance (not yet executed)
- Setup and both launchers on owner Windows computer, existing database backup.
- Arabic/English Vosk model load, microphone, TTS voice selection by OS.
- Native screen capture, Tesseract eng/ara, Notepad and Calculator launch.
- GUI scaling, Arabic mixed-direction text, persistence, recovery and local privacy.
- Optional Ollama/OpenAI live provider compatibility if explicitly chosen.

## Not in this release
No mobile GUI, arbitrary desktop automation, background always-listening assistant,
general image understanding, physical PLC/ESP32 connection, internet service or
production security certification. Models and Tesseract are not bundled.
The first version is a release candidate until manual acceptance completes.
