# ORION / Ω — Personal Intelligence System

**1.0.0 RC1** · Flutter/Dart desktop · Python core · SQLite · Local-first

ORION is a personal desktop assistant with an offline rule-based planner, memory,
tasks, goals, reminders, approved execution, local system inspection, and opt-in
voice, screen and desktop adapters. The current Windows x64 Flutter build passed
automated analysis, widget/IPC tests and release packaging. Native device acceptance
on the owner's computer is still pending.

## 01 · Start here

| Step | Action |
| --- | --- |
| 1 | Install Python 3.10 or 3.12 with pip and Tcl/Tk. |
| 2 | Download/clone this private repository with your authorized GitHub account. |
| 3 | Run [Setup-ORION.cmd](Setup-ORION.cmd). |
| 4 | Run [Start-ORION.cmd](Start-ORION.cmd) for the Tk fallback, or [Start-ORION-Flutter.cmd](Start-ORION-Flutter.cmd) for Flutter development. |
| 5 | Run [Check-ORION.cmd](Check-ORION.cmd) to check optional dependencies. |

For the compiled Flutter executable, download the **ORION-Flutter-Windows**
artifact from [the verified build](https://github.com/Durghamrabee/ORION/actions/runs/49263248938).
Extract the entire archive, set ORION_PYTHON to an absolute path to the Python
interpreter with ORION installed, then run Launch-ORION.cmd in the extracted folder.
It is not a standalone installer. See [Flutter setup](docs/01-getting-started/FLUTTER.md).
For Arabic instructions: [دليل التشغيل](docs/01-getting-started/START_AR.md).

See [Windows installer RC1](docs/01-getting-started/INSTALLER.md) for the bundled installer workflow and verification requirements.

## 02 · Repository map

```text
ORION/
├── orion/          Python package (core, storage, cognition, adapters)
├── flutter_app/    Dart UI, process transport and Flutter tests
├── scripts/        Windows setup, launch and distribution utilities
├── installer/      Bundled Windows installer and acceptance scripts
├── tests/          Ordered Python regression suites
├── benchmarks/     Core and cognitive measurements
├── docs/           Numbered documentation and release history
├── .github/        CI workflows
├── *.cmd           Backward-compatible Windows entry points
├── pyproject.toml  Python package metadata and dependencies
├── MANIFEST.in     Source distribution contents
└── config.example.json
```

## 03 · Documentation in reading order

| Section | Contents |
| --- | --- |
| [01 — Getting started](docs/README.md#01--getting-started) | Installation, voice, Flutter and Tk |
| [02 — Architecture](docs/README.md#02--architecture) | Core, memory, planning, runtime, system |
| [03 — Development](docs/README.md#03--development) | Commands, module map, tests and reviews |
| [04 — Releases](docs/README.md#04--releases) | Changelog, verification and acceptance |

## 04 · Development and verification

```sh
python -m pip install -e ".[vault,system,vision]"
python -m unittest discover -s tests -v
python -m benchmarks.core_benchmark --iterations 20
python -m benchmarks.cognitive_benchmark
```

- [Python module map](docs/03-development/MODULE_MAP.md)
- [Regression suite map](tests/README.md)
- [Command reference](docs/03-development/command-reference.md)
- [Core CI](.github/workflows/ci.yml) / [Flutter CI](.github/workflows/flutter.yml)
- [Verified repository baseline and release assets](docs/04-releases/VERIFICATION.md)

## 05 · Boundaries

No mandatory paid API. Local rules mode is the default. Flutter Intelligence
settings can opt into local Ollama for unmatched requests; OpenAI remains an
optional CLI/Tk integration. See [Intelligence architecture](docs/02-architecture/intelligence.md). Voice models and Tesseract are not bundled.
No remote mobile connection, always-listening mode, or physical PLC/ESP32 control.
The local OS account is the trust boundary; ordinary SQLite data is not encrypted.
Back up the database before upgrades. Do not store passwords in ordinary notes.

[Changelog](docs/04-releases/CHANGELOG.md) · [Acceptance checklist](docs/04-releases/RELEASE_CHECKLIST.md)

[Mission staging and review](docs/02-architecture/missions.md): prepare, rehearse, stage, review, approve and run one local job explicitly.

[Engineering & AI Lab](lab/README.md) — separate development area for local model profiles, deterministic engineering tools and model sanity checks.

[General-purpose engineering framework](docs/02-architecture/general-engineering.md) — reusable engines; projects are examples and regression fixtures.
