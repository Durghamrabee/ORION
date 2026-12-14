# Cognitive architecture v0.1.5

The first cognitive layer is a deterministic intent parser, not an LLM or a
general natural-language assistant. It is local and has no extra runtime dependency.

```mermaid
flowchart TD
    U[Request] --> P[RulePlanner / proposal contract]
    P --> V[Validate typed steps and allowlisted tools]
    V --> A[Local policy / plugin gate]
    A --> Q{Read or write?}
    Q -->|Read| R[Bounded sequential read]
    Q -->|Write| C[Preview + explicit approval + request ID]
    C --> W[Atomic workflow + idempotency receipt]
    R --> E[Outcome with real result codes]
    W --> E
```

## Supported request examples

| English | Arabic |
|---|---|
| what time is it? | شكد الساعة؟ |
| show tasks | اعرض مهامي |
| daily briefing | ملخص اليوم |
| remember project = ORION | احفظ project = ORION |
| recall project | استرجع project |
| search for ORION | ابحث عن ORION |
| add task Review | اضف مهمة Review |
| complete task 1 | انجز مهمة 1 |
| edit task 1 = Review | عدل مهمة 1 = Review |
| reopen task 1 | افتح مهمة 1 |
| remind me at 2027-01-01T09:00:00+03:00 : Review | ذكرني في 2027-01-01T09:00:00+03:00 : Review |
| create project orion = Assistant | انشئ مشروع orion = Assistant |

Requests must match supported templates. Unknown text is clarification, never
guessed as a destructive command. Structured provider proposals can use the
Planner protocol, but still undergo independent shape, argument, capability,
plugin and command checks. No provider is connected by default.
The provider object is trusted Python code, not an isolation sandbox.

## Execution contract

- Prepare is side-effect free at the cognition layer.
- A plan contains a bounded tuple of typed steps and an SHA-256 fingerprint
  binding the displayed intent and arguments. The fingerprint is not a secret,
  signature, authentication token, expiry mechanism or authorization.
- Write plans require an exact fingerprint approval and unique request ID.
  Every write is an allowlisted atomic workflow; receipts prevent replay of the
  same committed request ID. A different ID is a new operation.
- Read plans execute at most eight sequential commands; failures stop execution.
  Reads can write ordinary audit metadata and are not one shared snapshot.
- The evaluator reports actual Core result codes, not inferred success.
- Delete, vault, shell and arbitrary external actions are excluded from cognition.
  Direct CLI commands continue to use their existing policies.
- No autonomous retry, model-generated execution, or external side effects.

Disable cognition with `"denied_commands": ["cognitive"]`. Existing workflow,
capability and plugin restrictions also apply to the cognitive path.
Do not place secrets in requests, fingerprints or command histories.
No new database schema or migration is required for v0.1.5.

Interactive cognition uses SessionManager for both preview and execution; expired or closed sessions cannot execute a pending plan. Tool discovery respects cognitive and workflow denials.

Version 0.1.6 extends this layer with strategic planners and optional model fallback; see [strategy](strategy.md). The default remains offline.
