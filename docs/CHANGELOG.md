# Changelog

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
