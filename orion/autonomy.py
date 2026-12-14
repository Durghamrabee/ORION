"""Bounded, approved, local-only execution queue. No model or external actions."""
import hashlib
import hmac
import json
import unicodedata
from datetime import timedelta, datetime
from .scheduler import utc_stamp, parse_due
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


def encode(commands, *, ensure_ascii=True):
    return json.dumps(commands,ensure_ascii=ensure_ascii,separators=(",",":"))


def fingerprint(request_id,priority,commands,start="",end=""):
    # Preserve old unscheduled request digests; bind explicit windows to v2 digests.
    data=json.dumps([2,request_id,priority,commands,start,end] if start or end else
                    [1,request_id,priority,commands],ensure_ascii=True,separators=(",",":"))
    return hashlib.sha256(data.encode("ascii")).hexdigest()


def risk(commands):
    return "local-create" if all(c.split(maxsplit=1)[0] in CREATE_ACTIONS for c in commands) else "local-mutation"


def permitted(core,commands):
    return "workflow" not in core.policy.denied and all(core.allowed(c.split(maxsplit=1)[0]) for c in commands)


JOB_COLUMNS="id,request_id,priority,payload,digest,state,code,not_before,not_after,approval_until"


def get_job(store,i):
    return store.db.execute("SELECT "+JOB_COLUMNS+" FROM agent_jobs WHERE id=?",(i,)).fetchone()


def prior_job(store,request_id,digest):
    row=store.db.execute("SELECT id,digest FROM agent_jobs WHERE request_id=?",(request_id,)).fetchone()
    if row is None:
        return None
    if row[1]!=digest:
        return failure("Request ID already used.","conflict")
    return Result(True,f"Job #{row[0]} already exists.","replayed")


def verify_job(row):
    if row is None:
        raise ValueError("Missing job")
    i,request_id,priority,payload,digest,state,code,start,end,until=row
    if not isinstance(request_id,str) or not REQUEST_ID.fullmatch(request_id) or priority not in range(1,6):
        raise ValueError("Invalid job metadata")
    commands=parse_commands(payload)
    if bool(start)!=bool(end) or (start and (parse_due(start)!=start or parse_due(end)!=end or start>=end)):
        raise ValueError("Invalid job window")
    if until and parse_due(until)!=until:
        raise ValueError("Invalid approval expiry")
    if not isinstance(digest,str) or not digest.isascii() or not hmac.compare_digest(fingerprint(request_id,priority,commands,start,end),digest):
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
        return self._queue_insert(store,priority,request_id,raw)

    def _queue_schedule(self,store,arg,usage):
        parts=arg.split(maxsplit=4)
        if len(parts)!=5 or parts[0] not in {"1","2","3","4","5"} or not REQUEST_ID.fullmatch(parts[1]):
            return failure(usage)
        try:
            start,end=map(parse_due,parts[2:4])
            if start>=end or end<=utc_stamp(self.clock()) or datetime.fromisoformat(end)-datetime.fromisoformat(start)>timedelta(days=30):
                raise ValueError("Invalid window")
        except (ValueError,OverflowError):
            return failure("Use a future-ending UTC window of at most 30 days.")
        return self._queue_insert(store,int(parts[0]),parts[1],parts[4],start,end)

    def _queue_insert(self,store,priority,request_id,raw,start="",end=""):
        try:
            commands=parse_commands(raw)
        except (ValueError,RecursionError,TypeError):
            return failure("Invalid or unsupported queued plan.")
        if not permitted(self,commands):
            return failure("Queued action denied.","permission_denied")
        digest=fingerprint(request_id,priority,commands,start,end)
        prior=prior_job(store,request_id,digest)
        if prior is not None:
            return prior
        if store.db.execute("SELECT count(*) FROM agent_jobs").fetchone()[0]>=MAX_JOBS:
            return failure("Queue capacity reached; no automatic eviction.","limit")
        i=store.db.execute("INSERT INTO agent_jobs(request_id,priority,payload,digest,not_before,not_after) VALUES (?,?,?,?,?,?)",(request_id,priority,encode(commands),digest,start,end)).lastrowid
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
        return Result(True,f"Job #{i} [{row[5]}] priority={row[2]} risk={risk(commands)}\nWindow: {row[7] or 'immediate'} to {row[8] or 'none'}\nApproval until: {row[9] or 'none'}\nPlan: {encode(commands,ensure_ascii=False)}\nFingerprint: {row[4]}")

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
        now=self.clock()
        if row[8] and row[8]<=utc_stamp(now):
            return failure("Job window expired; submit a new job.","expired")
        # Scheduled approvals end at the reviewed window end. Immediate jobs expire in 24h.
        try:
            until=row[8] or utc_stamp(now+timedelta(hours=24))
        except (ValueError,OverflowError):
            return failure("Invalid approval time.")
        store.db.execute("UPDATE agent_jobs SET state='approved',code='approved',approval_until=? WHERE id=?",(until,i))
        return Result(True,"Exact plan approved. Worker remains subject to stop and policy.")

    def _queue_retry(self,store,arg,usage):
        parts=arg.split()
        if len(parts)!=2 or task_id(parts[0]) is None or not REQUEST_ID.fullmatch(parts[1]):
            return failure(usage)
        row=get_job(store,task_id(parts[0]))
        if row is None or row[5]!="failed":
            return failure("Only failed jobs can be copied for review.","not_found")
        try:
            commands=verify_job(row)
        except (ValueError,RecursionError,TypeError):
            return failure("Invalid stored plan.","invalid_plan")
        # Never carry approval or expired scheduling forward.
        return self._queue_insert(store,row[2],parts[1],encode(commands))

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
        now=utc_stamp(self.clock())
        # Expired approvals never execute, even if a worker starts after downtime.
        store.db.execute("UPDATE agent_jobs SET state='pending',code='approval_expired',approval_until='' WHERE state='approved' AND (approval_until='' OR approval_until<=?)",(now,))
        store.db.execute("UPDATE agent_jobs SET state='failed',code='window_expired' WHERE state IN ('pending','approved') AND not_after<>'' AND not_after<=?",(now,))
        row=store.db.execute("SELECT "+JOB_COLUMNS+" FROM agent_jobs WHERE state='approved' AND (not_before='' OR not_before<=?) ORDER BY priority DESC,id LIMIT 1",(now,)).fetchone()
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
