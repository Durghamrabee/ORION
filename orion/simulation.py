"""Transactional rehearsal of allowlisted database-only workflows."""
import sqlite3
from .contracts import Result, failure
from .workflow import WORKFLOW_ACTIONS, validate, AbortWorkflow


class Rehearsed(Exception):
    pass


def simulate(core, commands):
    from .core import ALIASES
    if not isinstance(commands,(list,tuple)):
        return failure("Invalid workflow.")
    commands=tuple(commands)
    try:
        validate(commands,None)
    except ValueError:
        return failure("Invalid workflow.")
    if "workflow" in core.policy.denied:
        return failure("Permission denied.","permission_denied")
    for raw in commands:
        parts=raw.strip().split(maxsplit=1)
        name=ALIASES.get(parts[0].casefold(),parts[0].casefold()) if parts else ""
        if name not in WORKFLOW_ACTIONS or not core.allowed(name):
            return failure("Simulation action denied.","permission_denied")
    try:
        with core.memory.transaction() as store:
            for i,raw in enumerate(commands,1):
                action,result=core._dispatch(store,raw)
                if not result.ok:
                    raise AbortWorkflow(i,result.code)
                store.audit(action,"ok")
            store.audit("workflow","ok")
            # Raising inside the transaction forces rollback; never publish events.
            raise Rehearsed()
    except Rehearsed:
        return Result(True,f"Simulation passed: {len(commands)} steps. All changes rolled back.","simulated")
    except AbortWorkflow as exc:
        return failure(f"Simulation failed at step {exc.index}: {exc.code}. All changes rolled back.","simulation_failed")
    except (OSError,sqlite3.Error):
        return failure("Simulation storage error; no workflow committed.","storage_error")
