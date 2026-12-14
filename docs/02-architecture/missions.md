# ORION Missions — bounded Worker–Critic phase

Inspired by the [PersonalJarvis mission lifecycle](https://github.com/tbckdev/PersonalJarvis/blob/main/docs/product/extend-and-automate/jarvis-agents.md), implemented independently on the existing ORION queue and transaction engine.

1. Prepare a cognitive write plan in the command center.
2. Stage Mission confirms the exact plan and runs a deterministic critic: the
   existing rollback simulation. It rejects failed, changed or unsupported plans.
3. A successful rehearsal creates a pending queue job at priority 3, using
   the same request ID on transport retry. No approval is inherited.
4. Open Missions, review the job ID and approve the separate queue fingerprint.
5. Explicitly enable the queue, then Run one approved job. It runs the next
   eligible approved job in queue order, not necessarily the reviewed ID.
6. Reopen the panel to inspect status, review another job or cancel a pending
   or approved job. Stop prevents new queue executions.

A passed rehearsal is not a guarantee of success: state and policy are
rechecked during actual execution. The queue uses existing transactional
rollback, stop, idempotent staging and expiring approvals. No new schema, shell,
cloud, autonomous LLM workers, background process, or arbitrary desktop tools.
The panel uses one-shot RPC and explicit refresh by reopening. It shows the
first page of jobs; the CLI supports other pages and scheduling. The existing
CLI queue remains the authoritative execution engine. No retry automation.
