# Command reference and development history

The following guide preserves the original examples and milestone history. Historical version/schema notes apply to their named releases; the current schema is v10. For installation see [Getting started](../01-getting-started/START_AR.md).

# ORION / Ω — Personal Intelligence System

Version 1.0.0rc1 | Local-first | Private project

First release candidate: local desktop assistant with a deterministic cognitive
core, optional model planning, voice and screen adapters. Native hardware
acceptance is pending. See [Arabic first-run guide](../01-getting-started/START_AR.md) and
[release checklist](../04-releases/RELEASE_CHECKLIST.md).

### Quick start on Windows
Double-click Setup-ORION.cmd, then Start-ORION.cmd. Start-ORION-Full.cmd
enables the optional interaction features, each requiring explicit action.
Check-ORION.cmd reports dependency readiness. Voice models and Tesseract
must be installed separately; setup does not require administrator access.


## Start on Android (Termux)

Install Termux from its official F-Droid distribution, then:

```sh
pkg update
pkg install python git
git clone https://github.com/Durghamrabee/ORION.git
cd ORION
python -m orion
```

The repository is private. GitHub HTTPS cloning requires authentication with an authorized token (fine-grained, repository Contents read-only is sufficient); enter it at the password prompt, never embed it in the URL or share it. Alternatively configure SSH authentication. No API key is needed for ORION itself.

## Windows / Linux

Install Python 3.10+ and Git, clone with an authorized GitHub account, and from the repository root run:

```sh
python -m orion
python -m unittest discover -s tests -v
```

## Commands

| Command | Function |
|---|---|
| help | List available commands |
| status | Local core status |
| time | Local ISO timestamp |
| remember project ORION | Store a note |
| recall project | Retrieve a note |
| list | List stored keys |
| forget project --confirm | Delete a note |
| search QUERY | Search note keys and values (case-insensitive literal search) |
| task-add TITLE | Create a persistent task |
| tasks [open\|done\|all] [PAGE] | List tasks on page 1 by default. Use `tasks 2` for the second page of open tasks. |
| task-done ID | Complete a task |
| task-delete ID --confirm | Delete a task |
| exit | Close the CLI |

Arabic aliases: مساعدة، الحالة، الوقت، تذكر، استرجع، الذاكرة، احذف، ابحث، مهمة، المهام، انجز، احذف-مهمة، خروج.
Example: `تذكر مشروع أوريون`.

Local data: ~/.orion/memory.sqlite3. Use `python -m orion --db path.sqlite3` to select a database, or `--read-only` to prevent note writes and deletion (audit still writes).

## Integration mode

```sh
python -m orion --command "status" --json
python -m orion --command "task-add Review project"
python -m orion --command "tasks" --json
python -m orion --version
```

JSON result: ok (boolean), text (string), code (stable status string).
Exit codes: 0 success, 1 rejected/storage error, 2 CLI usage error.
The database migrates automatically from v0.1.0. Back up before upgrading.
Do not put private notes into shell command arguments if command history is enabled;
use interactive mode instead.

## Safety and scope

No arbitrary shell execution. Default rules mode is offline; explicitly selected model providers may use network access. Notes are not encrypted; never store credentials in them. Do not commit personal database files or tokens. Access control is local and assumes a trusted OS account.

## Engineering documentation

- [Architecture, security and roadmap](../02-architecture/architecture.md)
- [Regression tests](../../tests/suite_01_foundation/test_advanced.py) and [original tests](../../tests/suite_01_foundation/test_core.py)
- [Changelog](../04-releases/CHANGELOG.md)
- [CI workflow](../../.github/workflows/ci.yml)

Runtime dependencies: Python standard library only. No paid API required.

## Core platform (0.1.2)

```sh
python -m orion --command "health"
python -m orion --command "plugins"
python -m orion --command "remind 2027-01-01T09:00:00+03:00 Review project"
python -m orion --command "reminders"
python -m orion --command "due"
python -m orion --command "reminder-ack 1"
python -m orion --command "reminder-delete 1 --confirm"
python -m orion --watch
```

Reminders may be one-shot or fixed-interval, stored in UTC, and shown until explicitly acknowledged.
Watch mode polls in the foreground only; stop it with Ctrl+C. Internal polling is query-only and does not fill the audit log. It does not send push
notifications or run arbitrary commands. Overdue reminders survive shutdown.
A second CLI session can acknowledge reminders. Lists show 50 items per page.

Optional configuration: copy config.example.json to config.local.json, then
`python -m orion --config config.local.json`. This file is trusted local operator
configuration, not an authorization credential. Disabled plugins cannot dispatch.

## Backup and recovery

```sh
python -m orion --db memory.sqlite3 --backup backup.sqlite3
python -m orion --db recovered.sqlite3 --recover-from backup.sqlite3
python -m orion --db recovered.sqlite3 --command health
```

Use existing source files and new destination filenames in existing directories.
The SQLite backup API makes consistent snapshots; existing destinations are never
overwritten. Recovery is into a separate file; verify it before switching.
Snapshots contain personal data in plaintext, so keep them private and out of Git.
The database schema is migrated automatically on opening, so back up before upgrading.

## Reliability and management (0.1.3)

```sh
python -m orion --command "remind-every 2027-01-01T09:00:00+03:00 86400 Daily review"
python -m orion --command "reminder-ack 1"
python -m orion --command "list 2"
python -m orion --command "search-page 2 project"
python -m orion --command "tasks all 2"
python -m orion --command "reminders 2"
python -m orion --command "due 2"
python -m orion --command "task-edit 1 Updated title"
python -m orion --command "task-reopen 1"
python -m orion --command "audit 20"
python -m orion --command "stats"
```

Intervals are fixed elapsed seconds (60 to 31536000), not calendar recurrence.
Acknowledgment advances to the first scheduled occurrence strictly after now,
coalescing missed occurrences. Until acknowledgment, the reminder remains due.
Pages are 1-based; concurrent changes may shift pages.
Audit output shows metadata only, newest first, up to 100 rows; the read itself is audited.
Stats reflect state before the command's own audit entry. Back up before schema upgrade.

## Runtime platform (0.1.4)

- Knowledge tags: `tag-add project engineering`, `tag-find engineering`, `tag-remove project engineering`.
- Diagnostics: `resources`, `diagnose`.
- Config: add `"denied_commands": ["forget", "workflow"]` to restrict canonical commands.
- Interactive context: `context-set project ORION`, `context-read` (memory only, session expires after 24 hours).
- Trusted Python adapters can use SessionManager for bounded, permission-restricted sessions.
  Sessions do not authenticate callers or isolate the shared database.

### Atomic workflows

Save a JSON array such as `["remember project ORION", "tag-add project engineering", "task-add Review"]`
in a private file, then run:

```sh
python -m orion --workflow workflow.local.json --request-id request_000000001 --json
```

Use a unique random request ID per logical request and reuse it only for a retry.
Only selected non-destructive mutations are allowed. Failed steps roll back all steps and
the receipt; replay returns a generic success, not original output. Receipt IDs are global
to this single-owner database, retained up to 10000; further new IDs fail closed.
Digests are not privacy-preserving hashes of low-entropy input. Do not put secrets in workflows.

### Optional encrypted vault

```sh
python -m pip install -e ".[vault]"
python -m orion.vault ~/.orion/vault.key
python -m orion --vault-key-file ~/.orion/vault.key
```

In the interactive prompt: `vault-put NAME` (masked value prompt), `vault-get NAME`,
`vault-delete NAME --confirm`. Create the parent directory first if needed.
Keep the key separate from database backups; losing it makes encrypted values unrecoverable.
Names, ordinary notes/tasks/reminders and audit metadata are NOT encrypted. Do not type
secrets in shell arguments or workflow files. OS-level filesystem protection is still required.
Use a trusted terminal. The masked prompt fails closed when echo cannot be disabled. The alternate inline form vault-put NAME VALUE is visible and is intended only for trusted adapters. The vault is optional; no custom crypto.

### Performance

From the installed project root: `python -m benchmarks.core_benchmark --iterations 100`.
Results are machine-dependent; no production throughput guarantee.
Schema migrations are transactional; back up before upgrading.

## Cognitive layer (0.1.5)

```sh
python -m orion --ask "show tasks"
python -m orion --ask "ملخص اليوم"
python -m orion --ask "add task Review" --json
```

Write requests preview the exact plan by default. To approve after review:

```sh
python -m orion --ask "add task Review" --approve EXACT_FINGERPRINT --request-id UNIQUE_REQUEST_ID --json
```

Replace the placeholders with the preview fingerprint and a unique request ID
(16–128 ASCII letters, digits, underscores or hyphens). Reuse the same ID only
when retrying the same request. In the interactive CLI, enter
`ask add task Review` or `اسأل اضف مهمة Review`, review the plan and type YES.
Reads execute immediately; unknown requests ask for clarification.
See [Cognitive architecture](../02-architecture/cognition.md) for supported templates and limits.

## Strategic cognition (0.1.6)

Interactive examples:

    ask plan goal orion = Build ORION; Design; Test
    ask show goals
    ask show goal orion
    ask set preference language = Arabic
    link-add note_a depends note_b
    reason note_a note_b

See [strategic architecture and optional model providers](../02-architecture/strategy.md).
Rule-based operation remains free and offline. Model usage is explicitly enabled.

## Executive cognition (0.1.7)

    task-priority 1 5
    task-depend 2 1
    next-tasks
    episode-add 2027-01-01T09:00:00+03:00 Reviewed PLC
    episode-find PLC
    concept-find PLC engineering
    graph-path note_a note_b
    observe router 60 online
    world
    attention
    working-memory

The last command works in interactive sessions. Simulation example:
`python -m orion --ask "add task Review" --dry-run --json`.
See [Executive architecture](../02-architecture/executive.md) for semantics, limits and benchmark.

## Autonomous architecture (0.1.8)
Bounded local job queue, stopped by default. Review and approve exact plans, then
explicitly enable and run. No autonomous external actions or shell execution.

    queue-add 5 request_queue_001 ["task-add Review ORION"]
    queue-review 1
    queue-approve 1 EXACT_FINGERPRINT
    queue-resume --confirm
    queue-run
    queue-stop

See [autonomy](../02-architecture/autonomy.md) for the limits and [engineering review](../03-development/REVIEW_0.1.8.md)
for audit corrections. The foreground --queue-worker drains at most 20 approved jobs.
Recovery into a new file stops the queue and requires renewed approval.
Schema v7; back up before upgrading.

## v0.1.9 expansion
Timed queue windows, approval expiry, failed-job copy with renewed approval, and local JSON adapter. See [expansion](../02-architecture/expansion.md). Schema v8 migration stops the queue and revokes old approvals.

## Operating Runtime (0.2.0)
Local service supervisor, fixed subprocess IPC probe, device inventory, constrained dynamic read aliases, watchdog and persistent counters. All services default off. See [runtime](../02-architecture/runtime.md).

## System integration (0.2.1)
Opt-in local OS/hardware information, optional psutil CPU/RAM and passive network metrics, fixed PATH application catalog, read-only workspace, console reminders and simulated hardware status. See [system integration](../02-architecture/system.md). No hardware control or application launch.

## Desktop interface (0.2.2)
Run `python -m orion --gui --system`. Optional `--desktop`, `--voice`, `--vision` and local `--speech-model` enable confirmed application launch, offline voice and screen preview/OCR. See [desktop setup](../01-getting-started/interface.md) for native dependencies and limits.

## Flutter / Dart command center
New responsive English desktop UI in flutter_app/. Run Start-ORION-Flutter.cmd after setup; see [Flutter integration](../01-getting-started/FLUTTER.md). The Tkinter interface remains available. Windows is the initial target; mobile transport is not enabled.
