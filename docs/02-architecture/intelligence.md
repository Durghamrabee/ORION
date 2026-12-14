# ORION Intelligence — phase 1

Architectural inspiration: [PersonalJarvis architecture](https://github.com/tbckdev/PersonalJarvis/blob/main/docs/architecture-overview.md) and [risk gates](https://github.com/tbckdev/PersonalJarvis/blob/main/docs/product/privacy-safety-and-support/safety-and-approvals.md).
Independent ORION implementation; no upstream source copied or dependency added.

## Supervisor
RoutedPlanner uses existing deterministic goal, knowledge, executive and rule
planners first. Only unmatched input is delegated to explicitly selected Ollama
at the existing fixed 127.0.0.1 endpoint. No cloud fallback, no arbitrary URL,
no automatic database context or device access. It produces proposals, not a
general conversational model or background agent. Ollama must be installed and
a compatible model loaded by the owner; real model behavior is not covered by CI.
A local service may have its own settings; select a trusted locally running model.

## Risk classification
SAFE: ordinary read-only cognitive tools. MONITOR: personal-data read tools
using existing core audit records. ASK: all existing cognitive write tools;
exact fingerprint and idempotent request ID remain mandatory. BLOCK: denied
or unsupported tools. The catalog explains the current policy, and is not
a new authorization mechanism. Native desktop actions remain separate and
explicitly confirmed. No risk label weakens existing validation or permissions.

## Flutter
Intelligence dialog selects a model for the current UI session, or rules only.
Security dialog displays the policy-filtered cognitive catalog. Preparation
returns route and per-step risk metadata outside the unchanged fingerprint-bound
plan. Model failure returns planner_error without execution. Risk metadata is
never accepted as an execution argument. No schema migration or added privileges.
