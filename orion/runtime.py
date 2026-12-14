"""Bounded foreground service supervisor with persistent ownership and watchdog.

Only fixed built-in services run. A child process performs a read-only IPC probe.
No user-provided executable, OS daemon, arbitrary process management or hardware I/O.
"""
import json
import os
import secrets
import sqlite3
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
from .contracts import Result, failure
from .events import Event
from .scheduler import utc_stamp

SERVICES=frozenset({"queue","reminders","probe"})
LEASE_SECONDS=60


def runtime_row(store):
    return store.db.execute("SELECT owner,pid,heartbeat,ticks,jobs,errors FROM runtime_state WHERE id=1").fetchone()


def stale(row,now):
    if not row or not row[0]:
        return False
    try:
        return datetime.fromisoformat(row[2])+timedelta(seconds=LEASE_SECONDS)<=now
    except (ValueError,TypeError,OverflowError):
        return True


def service_names(store):
    return {name for name,enabled in store.db.execute("SELECT name,enabled FROM runtime_services") if enabled and name in SERVICES}


def probe_process():
    """Fixed invocation, no shell, bounded lifetime. Child output is fixed by our code."""
    try:
        # Run the exact sibling script, not a module resolved via user PYTHONPATH.
        script=Path(__file__).resolve().with_name("probe.py")
        result=subprocess.run([sys.executable,"-I",str(script)],stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=10,check=False)
        if result.returncode or len(result.stdout)>1024:
            return False
        data=json.loads(result.stdout)
        return (isinstance(data,dict) and set(data)=={"protocol","pid","python_major"}
                and type(data["protocol"]) is int and data["protocol"]==1
                and type(data["pid"]) is int and data["pid"]>0 and data["python_major"]==3)
    except (OSError,subprocess.TimeoutExpired,ValueError,TypeError,RecursionError):
        return False


class RuntimeCommands:
    def _service_set(self,store,arg,usage):
        parts=arg.split()
        if len(parts)!=2 or parts[0] not in SERVICES or parts[1] not in {"on","off"}:
            return failure(usage)
        name,mode=parts
        target={"queue":"queue-run","reminders":"due","probe":"health"}[name]
        if mode=="on" and (not self.policy.allows("runtime","write") or not self.allowed(target)):
            return failure("Service target denied.","permission_denied")
        store.db.execute("UPDATE runtime_services SET enabled=? WHERE name=?",(int(mode=="on"),name))
        return Result(True,"Service configuration updated; no process started.")

    def _runtime_status(self,store,arg,usage):
        if arg:
            return failure(usage)
        row=runtime_row(store)
        if row is None:
            return failure("Runtime state missing.","unhealthy")
        state="stale" if stale(row,self.clock()) else "active" if row[0] else "idle"
        return Result(True,f"runtime={state} pid={row[1]} heartbeat={row[2] or '-'}\nenabled="+(",".join(sorted(service_names(store))) or "(none)"))

    def _telemetry(self,store,arg,usage):
        if arg:
            return failure(usage)
        row=runtime_row(store)
        if row is None:
            return failure("Runtime state missing.","unhealthy")
        return Result(True,f"ticks={row[3]}\njobs_committed={row[4]}\nerrors={row[5]}")

    def _runtime_recover(self,store,arg,usage):
        if arg!="--confirm":
            return failure(usage)
        row=runtime_row(store)
        if not row or not stale(row,self.clock()):
            return failure("No expired runtime ownership.","blocked")
        # Fence the old supervisor and require renewed consent for queued work.
        store.db.execute("UPDATE runtime_state SET owner='',pid=0,heartbeat='' WHERE id=1")
        store.db.execute("UPDATE runtime_services SET enabled=0")
        store.db.execute("UPDATE agent_control SET stopped=1 WHERE id=1")
        store.db.execute("UPDATE agent_jobs SET state='pending',code='reapproval_required',approval_until='' WHERE state='approved'")
        return Result(True,"Runtime recovered. Services disabled; queue stopped and approvals revoked.")


class Supervisor:
    def __init__(self,core,*,probe=probe_process):
        self.core=core
        self.probe=probe
        self.token=None

    def acquire(self):
        if not self.core.policy.allows("runtime","write"):
            return failure("Runtime denied.","permission_denied")
        if self.token is not None:
            return failure("Runtime already owned.","conflict")
        token=secrets.token_urlsafe(24)
        try:
            with self.core.memory.transaction() as store:
                row=runtime_row(store)
                if not row:
                    return failure("Runtime state missing.","unhealthy")
                if row[0]:
                    return failure("Runtime already owned; stale ownership requires explicit recovery.","busy")
                if not service_names(store):
                    return failure("Enable at least one service first.","blocked")
                store.db.execute("UPDATE runtime_state SET owner=?,pid=?,heartbeat=? WHERE id=1",(token,os.getpid(),utc_stamp(self.core.clock())))
                store.audit("runtime-start","ok")
            self.token=token
            return Result(True,"Runtime acquired.")
        except (OSError,sqlite3.Error):
            return failure("Runtime storage error.","storage_error")

    def tick(self):
        if self.token is None or not self.core.policy.allows("runtime","write"):
            return failure("Runtime not owned or denied.","permission_denied")
        # Inspect service selection before the optional slow child probe. Re-check
        # ownership and service settings inside the same write transaction as work.
        try:
            with self.core.memory.read_transaction() as store:
                row=runtime_row(store)
                if not row or row[0]!=self.token or stale(row,self.core.clock()):
                    return failure("Runtime ownership expired or lost.","ownership_lost")
                wants_probe="probe" in service_names(store) and self.core.allowed("health")
            probe_ok=self.probe() if wants_probe else None
            messages=[]
            committed=0
            errors=0
            queue_event=None
            with self.core.memory.transaction() as store:
                row=runtime_row(store)
                if not row or row[0]!=self.token or stale(row,self.core.clock()):
                    return failure("Runtime ownership expired or lost.","ownership_lost")
                services=service_names(store)
                if "probe" in services:
                    healthy=probe_ok is True and self.core.allowed("health") and store.health()
                    messages.append("probe=ok" if healthy else "probe=failed")
                    errors+=int(not healthy)
                if "reminders" in services:
                    if self.core.allowed("due"):
                        result=self.core._due(store,"","due")
                        messages.append("reminders="+result.text)
                        errors+=int(not result.ok)
                    else:
                        messages.append("reminders=denied")
                        errors+=1
                if "queue" in services:
                    # Failed probe or denied action prevents admission on this tick.
                    if errors or not self.core.allowed("queue-run"):
                        messages.append("queue=blocked")
                        errors+=1
                    else:
                        action,result=self.core._dispatch(store,"queue-run")
                        messages.append("queue="+result.code)
                        committed=int(result.code=="job_completed")
                        errors+=int(not result.ok and result.code!="stopped")
                        if result.code not in {"idle","stopped"}:
                            store.audit(action,"ok" if result.ok else "rejected")
                            queue_event=Event(action,"ok" if result.ok else "rejected",result.code)
                store.db.execute("UPDATE runtime_state SET heartbeat=?,ticks=ticks+1,jobs=jobs+?,errors=errors+? WHERE id=1",(utc_stamp(self.core.clock()),committed,errors))
            if queue_event is not None:
                self.core.events.publish(queue_event)
            return Result(not errors,"\n".join(messages) or "No enabled services.","ok" if not errors else "service_error")
        except (OSError,sqlite3.Error):
            return failure("Runtime storage error; tick not committed.","storage_error")

    def release(self):
        if self.token is None:
            return
        try:
            with self.core.memory.transaction() as store:
                row=runtime_row(store)
                # Expired ownership is a crash/fault state, not a normal release.
                if not row or row[0]!=self.token or stale(row,self.core.clock()):
                    return
                changed=store.db.execute("UPDATE runtime_state SET owner='',pid=0,heartbeat='' WHERE id=1 AND owner=?",(self.token,)).rowcount
                if changed:
                    store.audit("runtime-stop","ok")
        finally:
            self.token=None


def run(core,cycles=20,interval=5,emit=print):
    if type(cycles) is not int or not 1<=cycles<=120 or type(interval) is not int or not 1<=interval<=30:
        return 2
    supervisor=Supervisor(core)
    result=supervisor.acquire()
    emit(result.text)
    if not result.ok:
        return 1
    try:
        for i in range(cycles):
            result=supervisor.tick()
            emit(result.text)
            if not result.ok:
                return 1
            if i+1<cycles:
                time.sleep(interval)
        return 0
    except KeyboardInterrupt:
        return 0
    finally:
        try:
            supervisor.release()
        except (OSError,sqlite3.Error):
            emit("Runtime release failed; explicit recovery may be required.")
