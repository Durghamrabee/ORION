# ORION v1.0.0rc1 — Engineering design

## Scope
The original deterministic CLI foundation is extended with a desktop interface, optional model planner, approved local queue, and optional voice/screen adapters. Core runtime is standard-library only; optional features require additional packages.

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
not_found, storage_error, plugin_disabled, unhealthy. The CLI supports --command and --json; remote transport does not exist yet.
Future adapters must authenticate users separately and assign capabilities server-side.
Never accept caller-supplied privileges.

## Persistence

Schema v1 adds tasks; v2 adds reminders; v3 adds repeat_seconds. Migrations use PRAGMA user_version. Existing v0.1.0 notes and audit entries are retained.
Schema versions greater than supported are refused. Back up before upgrading.
Commands use BEGIN IMMEDIATE and a 5-second SQLite lock timeout.
Note searches are literal Unicode-casefold matches, returning at most 50 keys plus a truncation marker.
Tasks have monotonic numeric IDs, open/done status and confirmed deletion. Listings use 50-item pages; offset pagination may shift under concurrent writes. There is no automatic task execution. Separate reminders can be polled.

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
CLI only; rule-based command syntax; no multi-user isolation, encryption, background notification service, or voice. Audit writes serialize concurrent requests; the current core assumes modest local workloads.
Phone execution requires a Python environment. Android background execution is not guaranteed.

## Core platform

- Event bus: in-process, synchronous, metadata-only, emitted after commit; listener exceptions
  are counted and do not invalidate committed operations. No durable event delivery.
  Subscribers are trusted Python code; do not register untrusted callbacks.
- Plugin manager: fixed built-in registry (reminders, health), configuration can disable
  plugins, no dynamic imports or arbitrary third-party code. Capability checks still apply.
- Configuration: strict JSON, 16 KiB maximum, no duplicate/unknown keys, validated
  capability/plugin sets and 1–3600 second interval. CLI read-only intersects capabilities.
- Scheduler: UTC, persisted one-shot and fixed-interval reminders, explicit acknowledgement after due time.
  Foreground polling provides at-least-once visibility across restarts, not guaranteed
  notification delivery. Internal watcher polls use a query-only connection, without audit or event churn; explicit due commands are still audited. No execution of user-supplied commands or OS service. Fixed interval acknowledgment coalesces missed occurrences and advances atomically.
- Backup/recovery: SQLite backup API with schema/version, required columns and quick integrity checks.
  Exclusive destination creation; never overwrites existing files. Only trusted local
  database files; not encrypted. Recovery to separate database, then operator verifies.
- Health: local SQLite quick_check and schema version; event failures are process-local.
  This is on-demand diagnostics, not continuous remote monitoring.

## Integration acceptance

Regression tests cover v1 migration, event ordering and rollback, disabled plugin access,
strict configuration, UTC boundary conditions, due acknowledgement, backup/restore and
CLI integration. Android/Termux requires separate on-device acceptance.

## Reliability extension

Startup validates existing versioned table shapes and the final migrated schema.
Backup and health share the schema validator; quick_check is an integrity check,
not proof of semantic correctness or authenticity. v3 upgrades transactionally.
Recurring acknowledgment is serialized with audit via BEGIN IMMEDIATE.
A fixed interval is elapsed UTC seconds, not calendar recurrence or DST adjustment.
Page offsets are bounded; audit queries and aggregate counts do not expose note values.

## Runtime extension

Policy intersects capabilities and explicit canonical deny rules, including aliases
and watcher polling. SessionManager is an in-process trusted-adapter API with bounded
capacity, fixed monotonic TTL and isolated ephemeral context; it is not authentication,
a remote token service or per-user database isolation. The CLI uses a local session.
Context changes are ephemeral and not recorded in the SQLite audit.

Workflows permit only a bounded list of selected non-destructive mutations. Every step
is policy checked; all database changes, audit entries and optional receipt commit
in one transaction. Failed steps roll back, no failure audit is persisted in that
transaction. Receipt keys are global to a single-owner database, capped at 10000
without eviction; they prevent duplicate successful execution until backup rollback
or database replacement. Replays are authorized again, return generic success, and
emit no events. Digest storage does not guarantee input confidentiality.

Schema v4 adds note tags (foreign key cascade), workflow receipts, and encrypted vault
records. The optional cryptography Fernet backend authenticates ciphertext, binds
it to the record name, and stores values separately from plaintext notes. It does
not encrypt metadata or the whole database; key management remains local operator
responsibility. Backups of the database do not include the key. No automatic key
rotation, password-based encryption, or plaintext migration is provided.

Diagnostics check registered handlers and database integrity, with disk/CPU-count
and process CPU-time snapshots. These are not continuous monitoring or CPU/RAM
utilization. Benchmark runs are opt-in; concurrent replay regression tests do not
establish production-scale load limits.

Interactive vault input supports a masked terminal prompt; direct adapter calls still carry plaintext in process memory.

## Cognitive layer

See [Cognitive architecture](cognition.md) for the deterministic planner,
typed proposal contract, bounded tool selection, explicit plan approval,
atomic write execution and result evaluation. At v0.1.5 no model provider, external tools or general autonomous reasoning was implemented. Later versions add optional proposal-only model providers. Existing schema v4
and direct command interfaces remain compatible.

## Strategic cognition

See [strategy](strategy.md). Goal hierarchy, knowledge graph and explicit preferences
are persisted in schema v5. An orchestrator combines specialized rule planners
and optional proposal-only model fallback. Reflection is based on actual outcomes.
No autonomous execution or implicit training; no model receives stored data by default.

## Executive cognition
See [executive architecture](executive.md). Schema v6 adds task priorities,
dependency DAG, explicit episodic memory and time-bounded reported observations.
Bounded lexical retrieval, graph search, session summaries, on-demand attention
signals and rollback-only workflow rehearsal are integrated with existing policy.

## Bounded autonomy
See [autonomy](autonomy.md) for schema v7 and the explicit-approval,
transactional local execution queue. See [engineering review](../03-development/REVIEW_0.1.8.md).
Stop is a software admission gate, not physical safety hardware.

## Timed integration
Schema v8 adds scheduled windows and approval expiry. See [expansion](expansion.md) for the bounded local JSON adapter and migration behavior.

## Operating Runtime
Schema v9 adds service flags, fenced supervisor ownership, telemetry counters and device/tool registries. See [runtime](runtime.md). The runtime is a bounded foreground process, not an OS service manager or hardware controller.

## System integration
See [system integration](system.md). Read-only commands require explicit --system and local policy; file access additionally requires a selected workspace. No new schema, external network requests or model/queue system tools. Hardware status is simulated only.

## Desktop interaction
Tk front end uses CognitiveEngine and exact-plan approval. Local Interaction is separate from model/workflow/queue tools, with explicit flags and independent policy. See [desktop interface](../01-getting-started/interface.md). Schema v9 unchanged.

## First release candidate
Scope freeze, dependency doctor, Windows launchers, and distribution verification. See [release checklist](../04-releases/RELEASE_CHECKLIST.md). Native device acceptance remains pending.
