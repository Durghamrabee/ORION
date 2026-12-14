"""Post-execution assessment based on real outcomes; no automatic retry or learning."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Review:
    state: str
    observed_results: int
    next_action: str


def reflect(outcome):
    code = outcome.code
    if code == "planned":
        return Review("pending",0,"Review the proposed plan.")
    if code in {"approval_required","request_id_required"}:
        return Review("pending",len(outcome.results),"Obtain explicit approval and a unique request ID.")
    if code=="simulated":
        return Review("simulated",len(outcome.results),"Review the rehearsal; approval is still required.")
    if outcome.ok:
        return Review("replayed" if code=="replayed" else "completed",len(outcome.results),"No automatic follow-up.")
    if code in {"workflow_failed","simulation_failed"}:
        return Review("rolled_back",len(outcome.results),"Inspect the failed step; prepare a revised plan.")
    if code=="clarify":
        return Review("unclear",0,"Ask for a supported, specific request.")
    return Review("failed",len(outcome.results),"Inspect the error; do not retry automatically.")
