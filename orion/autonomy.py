"""Bounded, approved, local-only execution queue. No model or external actions."""
import hashlib
import hmac
import json
import unicodedata
from .contracts import Result, failure, task_id, page, offset_for
from .workflow import REQUEST_ID, validate, WORKFLOW_ACTIONS, AbortWorkflow

MAX_JOBS=1000
MAX_STEPS=8
# Explicit narrower allowlist; no deletes, vault, shell, queue recursion or external I/O.
QUEUE_ACTIONS=frozenset({"task-add","task-priority","task-depend","task-edit","task-done",
                        "task-reopen","goal-add","goal-done","goal-reopen","episode-add",
                        "remember","tag-add","link-add","pref-set","observe"})
CREATE_ACTIONS=frozenset({"task-add","goal-add","episode-add"})


def parse_commands(raw):
    commands=json.loads(raw)
    if not isinstance(commands,list) or not 1<=len(commands)<=MAX_STEPS:
        raise ValueError("Invalid queue steps")
    validate(commands,None)
    for command in commands:
        if command!=command.strip() or not command or any(unicodedata.category(c) in {"Cc","Cs","Cf","Zl","Zp"} for c in command):
            raise ValueError("Invalid queue command")
        if command.split(maxsplit=1)[0] not in QUEUE_ACTIONS & WORKFLOW_ACTIONS:
            raise ValueError("Queue action not supported")
    return tuple(commands)


def encode(commands):
    return json.dumps(commands,ensure_ascii=True,separators=(",",":"))


def fingerprint(request_id,priority,commands):
    data=json.dumps([1,request_id,priority,commands],ensure_ascii=True,separators=(",",":"))
    return hashlib.sha256(data.encode("ascii")).hexdigest()


def risk(commands):
    return "local-create" if all(c.split(maxsplit=1)[0] in CREATE_ACTIONS for c in commands) else "local-mutation"


def permitted(core,commands):
    return "workflow" not in core.policy.denied and all(core.allowed(c.split(maxsplit=1)[0]) for c in commands)


def get_job(store,i):
    return store.db.execute("SELECT id,request_id,priority,payload,digest,state,code FROM agent_jobs WHERE id=?",(i,)).fetchone()


def verify_job(row):
    if row is None:
        raise ValueError("Missing job")
    i,request_id,priority,payload,digest,state,code=row
    if not isinstance(request_id,str) or not REQUEST_ID.fullmatch(request_id) or priority not in range(1,6):
        raise ValueError("Invalid job metadata")
    commands=parse_commands(payload)
    if not isinstance(digest,str) or not digest.isascii() or not hmac.compare_digest(fingerprint(request_id,priority,commands),digest):
        raise ValueError("Changed job")
    return commands


def stopped(store):
    # Missing control row fails closed.
    row=store.db.execute("SELECT stopped FROM agent_control WHERE id=1").fetchone()
    return row is None or row[0]!=0


class AutonomyCommands:
    def _queue_add(self,store,arg,usage):
        parts=arg.split(maxsplit=2)
        if len(parts)!=3 or parts[0] not in {"1","2","3","4","5"} or not REQUEST_ID.fullmatch(parts[1]):
            return failure(usage)
        priority,request_id,raw=int(parts[0]),parts[1],parts[2]
        try:
            commands=parse_commands(raw)
        except (ValueError,RecursionError,TypeError):
            return failure("Invalid or unsupported queued plan.")
        if not permitted(self,commands):
            return failure("Queued action denied.","permission_denied")
        digest=fingerprint(request_id,priority,commands)
        prior=store.db.execute("SELECT id,digest FROM agent_jobs WHERE request_id=?",(request_id,)).fetchone()
        if prior:
            return Result(True,f"Job #{prior[0]} already exists.","replayed") if prior[1]==digest else failure("Request ID already used.","conflict")
        if store.db.execute("SELECT count(*) FROM agent_jobs").fetchone()[0]>=MAX_JOBS:
            return failure("Queue capacity reached; no automatic eviction.","limit")
        i=store.db.execute("INSERT INTO agent_jobs(request_id,priority,payload,digest) VALUES (?,?,?,?)",(request_id,priority,encode(commands),digest)).lastrowid
        return Result(True,f"Job #{i} pending approval. Risk: {risk(commands)}.")

    def _queue_list(self,store,arg,usage):
        offset=offset_for(arg)
        if offset is None:
            return failure(usage)
        rows=store.db.execute("SELECT id,priority,state,code FROM agent_jobs ORDER BY id DESC LIMIT 51 OFFSET ?",(offset,))
        return Result(True,page(f"#{i} [{state}] priority={priority} code={code}" for i,priority,state,code in rows))

    def _queue_review(self,store,arg,usage):
        i=task_id(arg)
        if i is None:
            return failure(usage)
        row=get_job(store,i)
        if row is None:
            return failure("Job not found.","not_found")
        try:
            commands=verify_job(row)
        except (ValueError,RecursionError,TypeError):
            return failure("Invalid stored plan.","invalid_plan")
        # Queue review is a deliberate read permission over plaintext job data.
        return Result(True,f"Job #{i} [{row[5]}] priority={row[2]} risk={risk(commands)}\nPlan: {encode(commands)}\nFingerprint: {row[4]}")

    def _queue_approve(self,store,arg,usage):
        parts=arg.split()
        if len(parts)!=2 or task_id(parts[0]) is None or not parts[1].isascii() or len(parts[1])!=64:
            return failure(usage)
        i=task_id(parts[0])
        row=get_job(store,i)
        if row is None or row[5]!="pending":
            return failure("Pending job not found.","not_found")
        try:
            commands=verify_job(row)
        except (ValueError,RecursionError,TypeError):
            return failure("Invalid stored plan.","invalid_plan")
        if not permitted(self,commands):
            return failure("Queued action denied.","permission_denied")
        if not hmac.compare_digest(parts[1],row[4]):
            return failure("Approval fingerprint mismatch.","approval_required")
        store.db.execute("UPDATE agent_jobs SET state='approved',code='approved' WHERE id=?",(i,))
        return Result(True,"Exact plan approved. Worker remains subject to stop and policy.")

    def _queue_cancel(self,store,arg,usage):
        parts=arg.split()
        if len(parts)!=2 or parts[1]!="--confirm" or task_id(parts[0]) is None:
            return failure(usage)
        changed=store.db.execute("UPDATE agent_jobs SET state='cancelled',code='cancelled' WHERE id=? AND state IN ('pending','approved')",(task_id(parts[0]),)).rowcount
        return Result(True,"Job cancelled.") if changed else failure("Cancellable job not found.","not_found")

    def _queue_status(self,store,arg,usage):
        if arg:
            return failure(usage)
        counts=dict(store.db.execute("SELECT state,count(*) FROM agent_jobs GROUP BY state"))
        lines=[f"stopped={int(stopped(store))}"]
        lines.extend(f"{state}={counts.get(state,0)}" for state in ("pending","approved","completed","failed","cancelled"))
        return Result(True,"\n".join(lines))

    def _queue_stop(self,store,arg,usage):
        if arg:
            return failure(usage)
        store.db.execute("INSERT INTO agent_control(id,stopped) VALUES (1,1) ON CONFLICT(id) DO UPDATE SET stopped=1")
        return Result(True,"Queue stopped; no new jobs may start.")

    def _queue_resume(self,store,arg,usage):
        if arg!="--confirm":
            return failure(usage)
        store.db.execute("INSERT INTO agent_control(id,stopped) VALUES (1,0) ON CONFLICT(id) DO UPDATE SET stopped=0")
        return Result(True,"Queue enabled. Only approved jobs may execute.")

    def _queue_run(self,store,arg,usage):
        if arg:
            return failure(usage)
        if stopped(store):
            return failure("Queue stopped.","stopped")
        if "workflow" in self.policy.denied:
            return failure("Workflow denied.","permission_denied")
        row=store.db.execute("SELECT id,request_id,priority,payload,digest,state,code FROM agent_jobs WHERE state='approved' ORDER BY priority DESC,id LIMIT 1").fetchone()
        if row is None:
            return Result(True,"No approved jobs.","idle")
        i=row[0]
        try:
            commands=verify_job(row)
        except (ValueError,RecursionError,TypeError):
            store.db.execute("UPDATE agent_jobs SET state='failed',code='invalid_plan' WHERE id=?",(i,))
            return failure(f"Job #{i} invalid; nothing executed.","invalid_plan")
        if not permitted(self,commands):
            store.db.execute("UPDATE agent_jobs SET state='failed',code='permission_denied' WHERE id=?",(i,))
            return failure(f"Job #{i} denied by current policy; nothing executed.","permission_denied")
        # The outer BEGIN IMMEDIATE serializes selection, stop, and final commit.
        # Savepoint isolates step failure; outer transaction commits failure status and audit.
        store.db.execute("SAVEPOINT agent_job")
        try:
            for index,command in enumerate(commands,1):
                action,result=self._dispatch(store,command)
                if not result.ok:
                    raise AbortWorkflow(index,result.code)
                store.audit(action,"ok")
        except AbortWorkflow as exc:
            store.db.execute("ROLLBACK TO agent_job")
            store.db.execute("RELEASE agent_job")
            store.db.execute("UPDATE agent_jobs SET state='failed',code=? WHERE id=?",(exc.code,i))
            return failure(f"Job #{i} rolled back at step {exc.index}: {exc.code}. New plan and approval required.","job_failed")
        store.db.execute("RELEASE agent_job")
        store.db.execute("UPDATE agent_jobs SET state='completed',code='ok' WHERE id=?",(i,))
        return Result(True,f"Job #{i} committed: {len(commands)} steps.","job_completed")
