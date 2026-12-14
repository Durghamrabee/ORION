# Autonomous architecture v0.1.8 — bounded local job runner

This is an explicit-approval local database job runner, not a general autonomous
LLM agent, background service, external actuator or hardware emergency stop.
Queue operations are excluded from the cognitive/provider tool catalog and
workflow allowlist. Only the fixed QUEUE_ACTIONS subset of local mutations can
be queued. No shell, network, vault, deletion, nested queue or plugin loading.

## Operation
In the interactive CLI:
    queue-add 5 request_queue_001 ["task-add Review ORION"]
    queue-review 1
    queue-approve 1 EXACT_FINGERPRINT
    queue-resume --confirm
    queue-run
    queue-status
    queue-stop

Replace the request ID with a unique 16–128 character identifier; reuse only for
a retry of that same priority and plan. Copy the exact fingerprint from review.
Approval binds payload, priority and request ID; fingerprint is not authentication.
A queued job stores plaintext commands: never include secrets. Review requires
read permission and is a deliberate access path to job contents.
The local OS user/database is the trust boundary, not an adversarial sandbox.

## Ten bounded components
- Agent engine: executes approved jobs; manual queue-run or explicit foreground worker.
- Decision matrix: eligible approved jobs, descending priority 1–5, FIFO tie break.
- Risk assessment: local-create versus local-mutation classification; deny all other tools.
- Behavior: stopped by default; explicit resume and stop, no self-restart.
- Adaptive planning: revalidate exact plan against current permissions and state;
  failed plan is not silently modified or retried; submit a new plan for approval.
- Persistent state: pending, approved, completed, failed, cancelled.
- Queue: capacity 1000 retained jobs, 8 steps/job, unique request IDs, no eviction.
- Cognitive events: one metadata-only post-commit queue-run event via existing EventBus;
  step audit entries are transactional, event delivery is not durable.
- Supervisor: BEGIN IMMEDIATE serializes selection and stop; savepoint rolls back
  job steps on semantic failure, atomically recording failed status and outer audit.
  Storage failure rolls back the entire transaction, including status.
- Emergency stop: persists across restarts, blocks new queue jobs, does not
  preempt a transaction already executing or disable ordinary direct commands.

Run python -m orion --queue-worker to drain at most 20 approved jobs in the
foreground. It exits on empty queue, stop, error or batch limit. It does not
poll continuously or install a service. It never calls a model. No automatic
retry or recovery from semantic failures; queue-cancel ID --confirm cancels
pending/approved jobs. Approved plan is immutable through command API.

Recovery via --recover-from creates a separate file, stops the queue and moves
approved jobs back to pending for new approval. Ordinary snapshots preserve
original state; manually opening a snapshot is not the supported recovery path.
Queue request IDs are independent of direct workflow receipts; restoring an
older database can roll back prior execution history. Local operator must
reconcile completed effects before approving restored jobs.

Schema v7 migrates existing data transactionally. Back up before upgrading.

Version 0.1.9 adds timed windows, expiry and explicit failed-job copy. See [expansion](expansion.md); migration revokes old approvals and stops the queue.
