# Executive cognition v0.1.7

## Executive control
Priority 1–5 (5 highest; default 3). next-tasks returns open tasks whose direct
prerequisites are completed, ordered by priority then ID. Dependencies are
acyclic through the command API. A task with unfinished prerequisites cannot
be completed. Reopening a prerequisite requires reopening completed dependents
first. Deleting a referenced prerequisite requires confirmed link removal first.
Ordering is a recommendation, not autonomous task execution.

## Memory
Episodes are explicitly recorded, timestamped user entries, searchable by literal
Unicode casefold text. They are not automatic conversation recording. Concepts
are ranked lexical matches across existing notes (up to five distinct terms);
not embeddings or human-like semantic understanding. Graph path performs
bounded BFS (six edges, 512 inspected edges) and returns actual stored paths.
Session working memory is a ring of up to 12 recent cognition outcome summaries
(code, success, step count), only for sessions with context-write permission.
No request text or values are stored in this ring; no cross-session persistence.

## World and attention
Observations are operator-supplied facts with UTC observation time and TTL.
Fresh means the configured time has not expired, not that a sensor verified the
claim. attention reports counts of ready tasks, due reminders and stale observations
when the corresponding commands are permitted. Poll explicitly; no push
notification, device connection, background daemon or autonomous response.

## Simulation
Core.simulate_workflow and CognitiveEngine.simulate rehearse only existing
allowlisted transactional database mutations. The same validation and permission
gates apply. The transaction always rolls back, including audit and sequence
changes; no events or receipts are emitted. A rehearsal does not reserve IDs,
prove future success or test external effects. Concurrent changes and time can
alter real execution. Approval and a request ID remain required for cognitive writes.

    python -m orion --ask "add task Review" --dry-run --json

Or use --workflow FILE --dry-run; interactive simulate REQUEST / حاكي REQUEST.
Working-memory command displays the current session ring.

## Benchmark
python -m benchmarks.cognitive_benchmark runs a fixed 18-case bilingual acceptance
corpus, checking exact result codes and tool sequence, including rejection cases.
Not a representative language accuracy or LLM benchmark. CI also retains
the existing microbenchmark and regression suite. Schema v6 migration preserves
existing tasks with priority 3, adds episodes, observations and dependencies.
Back up before upgrading.
