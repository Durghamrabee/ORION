# ORION v0.1 — Engineering design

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
Audit logs are not tamper-proof and have no rotation in v0.1. SQL values are parameterized.
Deleting a note is logical deletion, not guaranteed secure erasure.
Back up the database using SQLite backup or while the application is stopped.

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
CLI only; rule-based command syntax; no multi-user isolation, encryption, scheduler, or voice.
Phone execution requires a Python environment. Android background execution is not guaranteed.
