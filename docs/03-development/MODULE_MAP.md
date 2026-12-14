# Python module map

The package stays at the stable import path orion. Files are logically grouped below
rather than relocated, preserving public imports, patch targets, CLI and subprocess IPC.

| Layer | Modules | Responsibility |
| --- | --- | --- |
| 01 Entry and configuration | __init__, __main__, config, contracts, policy | CLI, settings, results and permissions |
| 02 Core and storage | core, memory, schema, backup, vault, events, plugins, sessions | Commands, persistence, transactions, encryption option and session limits |
| 03 Intelligence | cognition, planning, strategy, executive, gateway, reflection | Planning, goals, dependencies, optional models and outcome review |
| 04 Runtime | workflow, simulation, autonomy, scheduler, runtime, probe, registry | Approved execution, timing, supervisor and inventory |
| 05 System integration | diagnostics, system, system_commands, workspace, hardware | Resource inspection, bounded files and simulated device status |
| 06 User interaction | adapter, desktop_rpc, interaction, gui, doctor | Local JSON IPC, native actions, Tk fallback and readiness |

Flutter: flutter_app/lib/main.dart is the command center; core_client.dart is the
bounded process transport. Flutter does not import Python modules directly.

Dependency direction: UI -> adapters -> core/policy -> storage. Optional native
actions remain outside model tools and the transactional queue. Schema v10 adds the document library and saved conversation tables.

See [architecture](../02-architecture/architecture.md), [test map](../../tests/README.md).

Phase extensions: `brain.py` routes local planning, `risk.py` classifies cognitive tools, and `missions.py` exposes explicit queue operations with a deterministic rehearsal gate. See [Missions](../02-architecture/missions.md).
