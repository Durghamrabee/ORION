# ORION · Personal desktop assistant

**1.0.0 RC1** · Windows desktop · Flutter and Dart · Python · SQLite

ORION turns a request into a plan you can inspect before it changes local data. Its built-in rules handle notes, tasks, reminders and goals offline. Voice, screen capture and language models are optional.

[Windows setup](#01--start-here) · [دليل التشغيل](docs/01-getting-started/START_AR.md) · [Architecture](docs/02-architecture/architecture.md) · [Test record](docs/04-releases/VERIFICATION.md)

## A task from request to review

Try **اضف مهمة مراجعة أوريون** in the command center. The example asks ORION to add a task. The preview should show what will be written before the user approves it.

```mermaid
flowchart TD
  A["Desktop request"] --> B["Python planner"]
  B --> C["Review proposed changes"]
  C --> D["Simulate and roll back"]
  D --> E{"Approve this plan?"}
  E -->|No| F["Leave the task list unchanged"]
  E -->|Yes| G["Recheck permissions and apply the change"]
  G --> H["Review the saved task in SQLite"]
```

For the separate [Missions queue](docs/02-architecture/missions.md), staging creates a pending job after a successful rehearsal. The user reviews and approves the queued job separately. **Run one** processes the next eligible approved job in queue order. Check the queue before running it.

| Component | What to inspect |
| --- | --- |
| [Flutter interface](flutter_app/README.md) | Command entry, plan review and communication with the local Python process |
| [Python core](orion/README.md) | Request routing, permissions and command handling |
| [Storage](orion/memory.py) | SQLite transactions and persistence |
| [Regression tests](tests/README.md) | Suites covering the core, planning, runtime and integration |

The [documented RC1 baseline](docs/04-releases/VERIFICATION.md) passed Python and Flutter automation and Windows packaging. Microphone, speech, screen capture and application launch checks on the target PC remain pending.

## 01 · Start here

| Step | Action |
| --- | --- |
| 1 | Install Python 3.10 or 3.12 with pip and Tcl/Tk. |
| 2 | Clone the [public repository](https://github.com/Durghamrabee/ORION) or extract its source ZIP. |
| 3 | Run [Setup-ORION.cmd](Setup-ORION.cmd). |
| 4 | Run [Start-ORION.cmd](Start-ORION.cmd) for the Tk fallback, or [Start-ORION-Flutter.cmd](Start-ORION-Flutter.cmd) for Flutter development after installing the [Flutter and Visual Studio prerequisites](docs/01-getting-started/FLUTTER.md). |
| 5 | Run [Check-ORION.cmd](Check-ORION.cmd) to check optional dependencies. |

The [reference build](https://github.com/Durghamrabee/ORION/actions/runs/49263248938) lists the **ORION-Flutter-Windows** artifact. GitHub requires sign-in for artifact downloads, and availability is time-limited.
Extract the entire archive, set ORION_PYTHON to an absolute path to the Python
interpreter with ORION installed, then run Launch-ORION.cmd in the extracted folder.
This archive requires a separate Python core. See [Flutter setup](docs/01-getting-started/FLUTTER.md).
For Arabic instructions, see [دليل التشغيل](docs/01-getting-started/START_AR.md).

See [Windows installer RC1](docs/01-getting-started/INSTALLER.md) for the bundled installer workflow and verification requirements.

## 02 · Repository map

| Location | Contents |
| --- | --- |
| [orion](orion/) and [flutter_app](flutter_app/) | Python package and Dart desktop client |
| [scripts](scripts/) and [installer](installer/) | Setup, launch, distribution and installer checks |
| [tests](tests/) and [benchmarks](benchmarks/) | Regression tests and performance measurements |
| [docs](docs/) and [workflows](.github/workflows/) | Guides, version history and continuous integration |
| [pyproject.toml](pyproject.toml) and [config.example.json](config.example.json) | Package metadata, dependencies and sample settings |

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

[Engineering & AI Lab](lab/README.md) — separate development area for local model profiles, deterministic engineering tools and model sanity checks.

[Engineering portfolio](https://github.com/Durghamrabee)
