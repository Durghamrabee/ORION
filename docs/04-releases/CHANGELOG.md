# Changelog

## General-purpose engineering framework
- Add reusable PLC block scan, exact linear algebra, signals, DC networks, general SISO control, typed telemetry and Boolean equivalence operations.
- Add Flutter templates, diverse tests and Lean reference semantics with generated conformance checks.
- Retain project-specific examples as fixtures; no physical device control or arbitrary code execution.

## ORION Engineering extensions (RC1)
- Centralize feature-denial catalog and fix lab policy initialization error.
- Add bounded SymPy/control analysis, PLC simulation, ESP32 telemetry validation and Flutter entries.
- Add fixed ngspice and MATLAB/Simulink demos, Lean interlock model, ESP32 read-only sketch and dedicated engineering CI.
- Optional dependencies and native acceptance remain explicit; no physical control or generated-code execution.

## ORION Engineering & AI Lab (RC1)
- Add three explicit localhost-only advisory model profiles, five deterministic SI formulas and a non-executing Python AST checker.
- Add isolated Flutter lab dialog, policy gate, unit/widget tests and opt-in model sanity benchmark.
- Add model download script and engineering workstream roadmap; no model downloads, external simulation or device control in CI.

## ORION Missions phase 2 (RC1)
- Repair duplicated Dart source in Intelligence settings.
- Add deterministic plan critic, pending mission staging and explicit queue controls in Flutter.
- Reuse schema v9 and existing exact approval/rollback engine; no autonomous model workers.
- Add mission lifecycle, policy, cancellation and UI staging tests.

## ORION Intelligence phase 1 (RC1)
- Add local-first supervisor and per-request Ollama fallback to Flutter.
- Add policy-aware cognitive risk catalog and plan risk/route metadata.
- Preserve exact approvals, simulation, schema and existing device consent gates.
- Add mocked model failure, denied tools and approval regression tests.

## 1.0.0 RC1 — Windows installer candidate
- Add private per-user Inno Setup packaging with embedded Python and app-local MSVC libraries.
- Flutter detects bundled runtime and supports explicit full-mode shortcut.
- CI builds, tests installed RPC, reinstalls, uninstalls and checks external data preservation before artifact upload.
- No bundled speech models or Tesseract; unsigned and native acceptance pending.

## 1.0.0rc1 — Repository organization and release verification
- Numbered documentation and five Python regression suites; stable Python imports and root launcher compatibility preserved.
- Windows operations consolidated under scripts/windows; repository navigation checker added to CI.
- Source distribution includes developer guides, test sources, scripts and Flutter source; verify archive inventory before publishing.
- Verified build evidence and artifact links are recorded separately in [VERIFICATION.md](VERIFICATION.md). Core schema and version unchanged.

## Flutter desktop integration (1.0.0 RC1 core)
- Add Flutter/Dart responsive desktop command center and animated orb.
- Extend opt-in local JSON protocol for measured metrics and confirmed native interaction.
- Exact plan round-trip, widget tests, actual Python subprocess integration, Windows release CI.
- Core schema/version unchanged; mobile remote transport not implemented.

## 1.0.0rc1 — First personal desktop release candidate
- Windows setup, safe/full launchers and readiness checker.
- Local voice model folder picker, memory search, bounded transcript and GUI state cleanup.
- Arabic first-run guide, acceptance checklist, wheel/sdist build and clean install verification.
- GUI functional smoke test, dependency and model selection tests. Schema v9 unchanged.

## 0.2.2 — Desktop interaction
- Tk command center, exact plan approval, simulation and resource/task views.
- Opt-in offline microphone transcription, local TTS, Windows fixed app launch, screen preview and local OCR.
- Fix Windows workspace listing using full lstat; mock adapter tests and virtual-display GUI smoke test.
- No new schema; native device acceptance pending.

## 0.2.1 — System integration
- Opt-in OS/Windows and hardware information, optional psutil resource and passive interface monitoring.
- Fixed PATH application catalog, bounded read-only text workspace and console notification view.
- Read-only hardware adapter contract with explicit simulation; no real device traffic.
- System-wide deny policy, CLI flags and integration tests; schema v9 unchanged.

## 0.2.0 — Operating Runtime
- Explicit foreground service supervisor with ownership fencing, heartbeat and manual crash recovery.
- Fixed child-process IPC health probe, queue/reminder services and persistent telemetry counters.
- Declarative device registry and dynamic read-only tool aliases with policy rechecks.
- Runtime status/telemetry via local JSON protocol; schema v9 and recovery regression tests.

## 0.1.9 — Timed execution and integration
- Scheduled execution windows and expiring approvals; failed-job copy requires fresh approval.
- Versioned local stdin JSON adapter with exact plan round-trip, no network listener.
- Schema v8 migration stops queue and revokes previous approvals; recovery clears expiry.
- Regression tests for timing, retry, migration and adapter policy.

## 0.1.8 — Bounded autonomous architecture and audit
- Persistent approved job queue, local risk classification, priority/FIFO scheduling and transactional supervisor.
- Default stop, explicit resume, cancellation, bounded foreground worker and recovery reapproval.
- Correct new database file permissions, unrelated legacy database handling, fractional timestamps, deep JSON handling, terminal escaping and session uptime.
- Schema v7, queue/concurrency/regression tests and engineering review.

## 0.1.7 — Executive cognition
- Task priorities and acyclic prerequisite constraints with ready-task ranking.
- Explicit episodes, lexical concept retrieval and bounded multi-hop graph paths.
- Session working-memory summaries, expiring observations and attention scan.
- Transactional simulation, dry-run CLI, reflection and fixed cognitive acceptance corpus.
- Schema v6 migration and integration regression coverage.

## 0.1.6 — Strategic cognition
- Persistent goals and milestone decomposition, explicit preferences, directed knowledge graph and bounded evidence path reasoning.
- Specialized planner orchestration and post-execution reflection.
- Opt-in Ollama/OpenAI proposal gateway, strict parsing, existing approval and policy enforcement.
- Schema v5, regression tests and mocked provider tests.

## 0.1.5 — Cognitive architecture
- Conservative bilingual intent parsing and multi-step project/briefing plans.
- Typed planner protocol, tool validation, policy and plugin checks.
- Write preview and exact plan approval with existing atomic idempotent workflows.
- Read execution with bounded steps and actual result evaluation.
- Interactive ask and single-request CLI/JSON; cognitive policy toggle.
- Cognitive safety, integration and regression tests; schema v4 unchanged.

## 0.1.4 — Runtime platform
- Restrictive command policy, bounded sessions and ephemeral context.
- Atomic workflows with persistent idempotency receipts.
- Knowledge tags, portable resources and self-diagnostics.
- Optional authenticated encrypted vault using cryptography Fernet; ordinary database remains plaintext.
- Schema v4 migration, concurrency and encryption regression tests, opt-in benchmark.

## 0.1.3 — Reliability and data management
- Fixed-interval recurring reminders, missed-occurrence coalescing and atomic acknowledgment.
- Page navigation for notes, search, tasks and reminders.
- Task edit/reopen, metadata-only audit inspection and aggregate stats.
- Shared schema validation for migration, health and backup; v3 preserves v2 reminders.
- Regression tests for recurrence, pagination, rollback and malformed schemas.

## 0.1.2 — Core platform
- Post-commit metadata event bus with isolated subscriber failures.
- Built-in plugin registry and strict local configuration.
- Durable timezone-aware reminders and foreground polling.
- Non-overwriting SQLite backup and recovery.
- Health command and expanded integration/regression tests.
- Query-only watcher polling avoids consuming the audit history; verify required backup table columns.
- Schema v2 migration preserves notes and tasks.

## 0.1.1 — Core hardening
- Command registry with explicit capability checks and stable result codes.
- Atomic SQLite command/audit transaction and rollback on failure.
- Schema migration from v0.1.0, refusal of newer schema versions.
- Unicode case-insensitive literal note search, bounded output (50 results).
- Persistent tasks: add, list, complete, confirmed delete.
- Audit retention: latest 1000 entries; no note values or raw commands.
- Single-command CLI, JSON output, exit codes, and --version.
- Reject control characters; escape legacy terminal control sequences.
- Expanded regression suite for Windows/Linux, migration, rollback and CLI.

## 0.1.0
Initial local command core, notes, permissions and CI.
Windows test cleanup fixed by explicitly closing SQLite connections.
