"""Explicit local missions built on the existing transactional execution queue.

A deterministic critic rehearses the exact cognitive write plan. Staging only
creates a pending job; separate queue review and approval are mandatory.
No model, external worker, new permissions, network or automatic queue resume.
"""
import json
import sqlite3
from dataclasses import asdict
from .cognition import CognitiveEngine
from .autonomy import QUEUE_ACTIONS, fingerprint, prior_job
from .contracts import task_id
from .workflow import REQUEST_ID

METHODS=frozenset({"mission-stage","mission-list","mission-status","mission-review",
                   "mission-approve","mission-cancel","mission-stop","mission-resume","mission-run"})


def dispatch_mission(core,data,decode_plan):
    def fail(code,text,**extra):
        return {"protocol":1,"ok":False,"code":code,"text":text,**extra}
    def execute(command,**extra):
        return {"protocol":1,**asdict(core.execute(command)),**extra}
    method=data["method"]
    base={"protocol","method"}
    if method=="mission-stage":
        if set(data)!=base|{"plan","request_id","confirmed"}:
            raise ValueError("Invalid stage fields")
        if data["confirmed"] is not True:
            return fail("approval_required","Confirm staging this exact plan; execution needs separate approval.")
        request_id=data["request_id"]
        if not isinstance(request_id,str) or not REQUEST_ID.fullmatch(request_id):
            raise ValueError("Invalid request ID")
        if not core.allowed("queue-add"):
            return fail("permission_denied","Mission staging denied.")
        plan=decode_plan(data["plan"])
        if any(step.tool not in QUEUE_ACTIONS for step in plan.steps):
            return fail("unsupported","Only queue-supported cognitive write plans may become missions.")
        try:
            commands=CognitiveEngine(core).validate_write_plan(plan)
        except PermissionError:
            return fail("permission_denied","Plan denied by local policy.")
        except (ValueError,OverflowError,TypeError):
            return fail("invalid_plan","Only unchanged write plans may be staged.")
        command="queue-add 3 "+request_id+" "+json.dumps(commands,ensure_ascii=False,separators=(",",":"))
        if len(command)>4096:
            return fail("limit","Mission command exceeds queue input limit.")
        # A completed job may no longer pass rehearsal (e.g. complete task 1).
        # Check retries before rehearsal. Queue insertion checks again under its write lock.
        try:
            with core.memory.read_transaction() as store:
                prior=prior_job(store,request_id,fingerprint(request_id,3,commands))
        except (OSError,sqlite3.Error):
            return fail("storage_error","Could not check existing missions.")
        if prior is not None:
            return {"protocol":1,**asdict(prior)}
        rehearsal=core.simulate_workflow(commands)
        critic={"state":"passed" if rehearsal.ok and rehearsal.code=="simulated" else "rejected",
                "code":rehearsal.code,"fingerprint":plan.fingerprint}
        if critic["state"]!="passed":
            return fail(rehearsal.code,"Critic rejected the plan: "+rehearsal.text,critic=critic)
        return execute(command,critic=critic)
    if method in {"mission-list","mission-status"} and set(data)==base:
        return execute("queue-list" if method=="mission-list" else "queue-status")
    if method=="mission-review" and set(data)==base|{"id"}:
        i=task_id(data["id"]) if isinstance(data["id"],str) else None
        if i is None:
            raise ValueError("Invalid mission ID")
        result=execute(f"queue-review {i}")
        if result["ok"]:
            prefix="Fingerprint: "
            last=result["text"].splitlines()[-1]
            if not last.startswith(prefix):
                return fail("invalid_plan","Missing queue fingerprint.")
            result["fingerprint"]=last[len(prefix):]
        return result
    if method in {"mission-approve","mission-cancel"}:
        fields=base|{"id","confirmed"}|({"fingerprint"} if method=="mission-approve" else set())
        if set(data)!=fields:
            raise ValueError("Invalid mission action")
        if data["confirmed"] is not True:
            return fail("approval_required","Confirm the selected mission action.")
        i=task_id(data["id"]) if isinstance(data["id"],str) else None
        if i is None:
            raise ValueError("Invalid mission ID")
        if method=="mission-cancel":
            return execute(f"queue-cancel {i} --confirm")
        digest=data["fingerprint"]
        if not isinstance(digest,str) or len(digest)!=64 or any(c not in "0123456789abcdef" for c in digest):
            raise ValueError("Invalid fingerprint")
        return execute(f"queue-approve {i} {digest}")
    if method in {"mission-stop","mission-resume","mission-run"} and set(data)==base|{"confirmed"}:
        if data["confirmed"] is not True:
            return fail("approval_required","Confirm the queue action.")
        return execute({"mission-stop":"queue-stop","mission-resume":"queue-resume --confirm",
                        "mission-run":"queue-run"}[method])
    raise ValueError("Unsupported mission method or fields")
