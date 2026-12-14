# v0.1.9 — timed queue and local adapter

Queue-schedule PRIORITY REQUEST_ID START END JSON_ARRAY creates an approved-only job with
an inclusive start and exclusive end (ISO8601 offset, whole seconds). The window is
bound into the plan digest, capped at 30 days, and checked inside the transaction.
Immediate approvals expire after 24 hours; scheduled approvals expire at window end.
Expired approvals return to pending when an enabled worker scans them; elapsed
windows become failed. No automatic retry. queue-retry FAILED_ID NEW_REQUEST_ID
copies a verified failed plan to a new immediate pending job; review again.
The worker remains bounded, foreground and explicitly invoked; scheduling does not
wake a sleeping machine. Clock is the trusted OS wall clock, not tamper-resistant.
Migration v8 preserves jobs but stops the queue and revokes existing approvals.
Recovery also clears approval expiry.

## Local JSON protocol
python -m orion --rpc reads one UTF-8 JSON object from stdin (EOF required, max 64 KiB)
and writes one JSON response. No network listener, authentication or cloud model.
Methods: tools, prepare (text), simulate (plan), execute (plan, optional approval
and request_id). Every request includes protocol:1. Prepare returns a serializable
plan; an adapter can pass that exact object to execute without replanning.
Write execution requires matching fingerprint and unique request ID as before.
No direct command/vault/queue control or caller-provided permissions in this protocol.
Use trusted local subprocesses only; a frontend must authenticate users separately.
Example input: {"protocol":1,"method":"prepare","text":"show tasks"}.
