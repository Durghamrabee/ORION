# Engineering review — v0.1.8

Baseline: 0e3755d71523a3aec67958f6b90828dfb5d26612 (v0.1.7).
Scope: existing tracked source, configuration, CI, test and documentation files
from the repository comparison and original initialization. Previous CI: four
successful Windows/Linux Python 3.10/3.12 jobs, 127 tests per environment.

## Corrections and verification
| Finding | Correction | Regression |
|---|---|---|
| New database files relied on default umask | Exclusive create with POSIX mode 0600; existing file modes unchanged | private_database_mode |
| Version-zero unrelated SQLite database could be modified | Reject unrecognized legacy tables before migration | unrelated_database_refused |
| Subsecond reminder timestamps silently truncated | Reject nonzero subsecond inputs | fractional_timestamp_rejected |
| Deep JSON configuration can raise RecursionError | Convert to controlled ValueError | deep_config_and_terminal_controls |
| Terminal output allowed Unicode format/bidi controls | Escape format and line/paragraph separators | deep_config_and_terminal_controls |
| Restricted Core reinitializes uptime per session command | Preserve original Core start time | restricted_uptime_preserved |
| Historical docs contained obsolete scope statements | Clarify versioned historical sections and current model/queue limitations | documentation review |

## Review coverage and limitations
Reviewed modules for command allowlist, transaction/rollback, schema, backup,
permissions, session expiry, provider parsing, event ordering, scheduling, vault,
planning, graph and dependency invariants; inspected test inventory and CI matrix.
New tests cover queue ordering, approval, stop, cancellation, concurrency, failure
rollback, restart/recovery, permission changes, tampered payload and CLI.

Not a formal security certification. No hardware/mobile acceptance, live model API
tests, dependency penetration testing, full fuzzing or production load testing.
Existing ordinary database and job payloads are plaintext, OS-level trust assumed.
CI results are recorded in GitHub Actions, not asserted by this document.
