# ORION / Ω — Personal Intelligence System

[تشغيل أوريون على أندرويد دون الحاسوب](docs/01-getting-started/ANDROID_AR.md)

**Desktop 1.1 Alpha 1 · Android 1.1 Alpha 2** · Flutter · Python · SQLite / SQLCipher

[دليل التشغيل بالعربية](docs/01-getting-started/INTELLIGENCE_AR.md)

This development build adds Arabic navigation, document retrieval with source locations,
optional local embeddings, advisory specialists with a separate review step, explicit
conversation saving, PID plots and PDF export. The desktop starts offline. Optional
Ollama models, speech models and licensed simulation tools require local installation.

**Before opening existing data**, use `python -m orion --backup NEW_FILE`.
Schema v10 adds the library and conversation tables. Older builds cannot open a
migrated database. For a separate trial, choose a new path in `ORION_DB`.

## 01 · Start here

| Step | Action |
| --- | --- |
| 1 | Install Python 3.10 or 3.12 with pip and Tcl/Tk. |
| 2 | Download/clone this private repository with your authorized GitHub account. |
| 3 | Run [Setup-ORION.cmd](Setup-ORION.cmd). |
| 4 | Run [Start-ORION.cmd](Start-ORION.cmd) for the Tk fallback, or [Start-ORION-Flutter.cmd](Start-ORION-Flutter.cmd) for Flutter development. |
| 5 | Run [Check-ORION.cmd](Check-ORION.cmd) to check optional dependencies. |

For compiled builds, select the latest successful [Flutter workflow](.github/workflows/flutter.yml)
for this branch in Actions. Use the **ORION-Windows-Installer** artifact for the
bundled desktop app or **ORION-Mobile-Android-arm64** for the standalone Android test build.
The separate **ORION-Flutter-Windows** archive needs an installed Python environment.
See [installation](docs/01-getting-started/INSTALLER.md) and [feature setup](docs/01-getting-started/INTELLIGENCE_AR.md).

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
python -m pip install -e ".[vault,system,vision,documents,semantic,encryption,engineering,gpu]"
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
optional CLI/Tk integration. See [Intelligence architecture](docs/02-architecture/intelligence.md). On Android the image reader includes Arabic and English OCR data. Speech uses installed offline voices.
Only the explicit --mobile mode enables a short-lived TLS listener. It defaults to read-only. Add --accept-mobile-tasks to allow task creation.
A private LAN address and a secret pairing line are required. No always-listening microphone or PLC/ESP32 actuation.
The local OS account is the trust boundary; SQLite is plaintext unless a SQLCipher key is explicitly configured.
Back up the database before upgrades. Do not store passwords in ordinary notes.

[Changelog](docs/04-releases/CHANGELOG.md) · [Acceptance checklist](docs/04-releases/RELEASE_CHECKLIST.md)

[Mission staging and review](docs/02-architecture/missions.md): prepare, rehearse, stage, review, approve and run one local job explicitly.

[Engineering & AI Lab](lab/README.md) — separate development area for local model profiles, deterministic engineering tools and model sanity checks.
