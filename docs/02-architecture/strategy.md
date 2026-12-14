# Strategic cognitive layer v0.1.6

Goal hierarchy: immutable parent links, explicit completion and reopening, parent
cannot finish while direct milestones are open. Reopen a closed parent first.
A plan can create one root and up to seven user-specified milestones atomically.
No automatic milestone completion, autonomous goal pursuit, or goal deletion.

Knowledge graph: directed labeled edges between existing notes. Note deletion
cascades edges. The reason command reports one direct or two-edge path based on
stored evidence; it does not infer a new semantic fact from arbitrary labels.
Preferences are explicitly set/corrected/deleted by the operator, not inferred
from private data or applied silently. They are plaintext.

Orchestrator routes goals, knowledge and ordinary intents through specialized
deterministic planners. An optional model fallback may propose typed steps only.
Reflection classifies actual outcomes and suggests review; no auto retry.

## Model gateway

Default provider is rules (offline). For Ollama, run a locally installed model
server on 127.0.0.1:11434 and specify a model you have installed:

    python -m orion --provider ollama --model YOUR_LOCAL_MODEL

For OpenAI, configure OPENAI_API_KEY in the local environment and choose an
available Chat Completions model supporting JSON mode:

    python -m orion --provider openai --model YOUR_MODEL

Only unmatched request text and allowed tool usage are sent to the selected
provider. No database, vault, preference or session context is sent automatically.
Cloud use may cost money and disclose request text; do not send secrets.
Fixed endpoints, no redirects/proxy forwarding, bounded response and token counts,
socket timeout, no automatic retries or provider failover. Timeout is per I/O,
not a hard total execution deadline. Model proposals are parsed strictly and
validated independently by CognitiveEngine. No execution via gateway itself.
For approval use interactive mode: preview the exact plan and type YES.
Single-request --ask mode also works, but rerunning it to approve a model proposal
can generate a different fingerprint and will be rejected. No model API live
tests in CI: transport is mocked. Provider compatibility and model quality must
be tested on the operator's machine.

API contracts: https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create
and https://github.com/ollama/ollama/blob/main/docs/api.md

Schema v5 adds goals, preferences and knowledge_edges. Back up before upgrade.
