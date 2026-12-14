# ORION v0.1.1 — Engineering design

## Scope
A deterministic, offline CLI foundation; not an LLM, voice assistant, or autonomous agent yet.
Python 3.10+ standard library only at runtime.

## Architecture
```mermaid
flowchart TD
  U[Local authenticated OS user] --> C[CLI]
  C --> R[Command router]
  R --> P[Permission and input validation]
  P --> M[SQLite memory]
  R --> A[Audit metadata]
  A --> M
  R --> C
```

| Module | Responsibility |
|---|---|
| orion.__main__ | CLI and storage error handling |
| orion.core | Allowlisted commands, validation, permissions, result model |
| orion.memory | Parameterized queries, persistence, audit metadata |

## Security model
The OS account and filesystem are the trust boundary. Default local-user capabilities are read/write/delete;
unknown commands and absent capabilities are denied. Deletion requires an explicit confirmation token.
The --read-only mode blocks note mutations but still writes audit metadata.
No shell execution, network requests, remote access, or hardware control exists.
SQLite is NOT encrypted; protect the OS account and do not store passwords or tokens.
Audit logs are not tamper-proof. Retention is the latest 1000 entries. SQL values are parameterized. Each command and audit entry share one SQLite transaction; storage failure rolls back both. The read-only capability is a logical policy, not filesystem read-only access.
Deleting a note is logical deletion, not guaranteed secure erasure.
Back up the database using SQLite backup or while the application is stopped.

## Core contract

The immutable registry maps canonical command names to handler names, capabilities and usage.
Aliases are resolved before authorization. Only registered commands may dispatch.
Result fields: ok, text, code. Codes: ok, invalid, unknown_command, permission_denied,
not_found, storage_error. The CLI supports --command and --json; remote transport does not exist yet.
Future adapters must authenticate users separately and assign capabilities server-side.
Never accept caller-supplied privileges.

## Persistence

Schema v1 adds tasks and uses PRAGMA user_version. Existing v0.1.0 notes and audit entries are retained.
Schema versions greater than supported are refused. Back up before upgrading.
Commands use BEGIN IMMEDIATE and a 5-second SQLite lock timeout.
Note searches are literal Unicode-casefold matches, returning at most 50 keys plus a truncation marker.
Tasks have monotonic numeric IDs, open/done status and confirmed deletion. Listings are capped at 50;
there is no pagination or task scheduling yet. No reminders are sent automatically.

## Acceptance criteria
- Local startup without API keys.
- Persistent notes after restart, Unicode support, update and recall.
- Reject unknown commands, invalid input and unauthorized operations.
- Explicit confirmation for deletion; audit excludes raw input and values.
- Unit tests cover normal paths, negative paths, persistence and injection handling.

## Roadmap
v0.2: authenticated Telegram interface and adapter contracts.
v0.3: optional local/cloud LLM routing with explicit tool permissions.
v0.4: speech input/output and wake-word evaluation.
v0.5: desktop tools with explicit approval and least privilege.
Future: vision, scheduling, MQTT/PLC integrations; never allow an LLM to bypass authorization.

## Known limitations
CLI only; rule-based command syntax; no multi-user isolation, encryption, scheduler, or voice. Audit writes serialize concurrent requests; the current core assumes modest local workloads.
Phone execution requires a Python environment. Android background execution is not guaranteed.
