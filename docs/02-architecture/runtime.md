# ORION Operating Runtime v0.2.0

## Service lifecycle
Three built-in services (queue, reminders, probe) are disabled by default.
Use interactive commands:
    service-set probe on
    service-set reminders on
    runtime-status
    telemetry

Run python -m orion --runtime --cycles 1 for a single tick, or up to 120 ticks.
The default is 20 ticks. Config poll_seconds is capped at 30 in runtime mode.
Enable queue separately; the existing queue stop gate and job approval still apply.
A runtime flag does not start a daemon or OS process automatically.

One supervisor owns a persistent random token, PID and UTC heartbeat. Each tick
checks ownership again inside the same SQLite transaction as queue execution.
A 60-second stale heartbeat blocks further work. Explicit runtime-recover --confirm
clears expired ownership, disables services, stops queue and revokes approved jobs.
No automatic takeover, retry or kill of arbitrary OS processes. An existing
transaction is not preempted. A clock change or stalled process can affect stale
detection; OS user/database and wall clock are trusted. Normal release clears only its own unexpired token; expired ownership still requires explicit recovery. Backup recovery disables services and clears ownership.

## Process management / IPC
The probe service runs a fixed child (current Python interpreter, orion.probe module)
via subprocess with Python isolated mode (-I), an exact sibling script path, no shell, no input, 10-second timeout and validated JSON stdout.
The child has no database or network access in its code; it is not an OS sandbox.
Only the trusted installed/source-tree package is intended. It tests IPC and then
the supervisor checks SQLite integrity. Failure blocks queue admission that tick.
No arbitrary executable registry or OS daemon. Queue/reminders run in-process.
Existing --rpc supports runtime-status and telemetry, with read permissions.
The protocol remains local stdin/stdout, no network authentication.

## Registry
    device-add plc status,telemetry Workshop PLC
    devices
    device-show plc
    device-remove plc --confirm
    tool-register check health
    tools-local [PAGE]
    tool-call check
    tool-remove check --confirm

Device capabilities are operator declarations only; no live device discovery,
connection, control, credentials or scanning. Names are ASCII slugs; 256 entries.
Tool aliases point only to a fixed set of zero-argument read-only Core commands.
Registration and invocation recheck policy. No arbitrary code, command arguments,
external actions or dynamic model tool invocation. Registry data is plaintext.

## Telemetry
Persistent cumulative ticks, jobs committed by this supervisor path and service
errors. They are transactionally updated with local work. No content collection,
CPU/RAM time series, remote telemetry or metrics export. Child failures or
permission errors stop foreground run; operator may investigate and restart.
Schema v9 preserves existing data. Back up before upgrading. Tests cover fencing,
permission changes, simulated stale ownership, recovery, IPC and CLI.
