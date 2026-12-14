"""Declarative local device inventory and restricted read-only tool aliases."""
import re
from itertools import islice
from .contracts import Result, failure, page, offset_for

NAME=re.compile(r"[a-z][a-z0-9_-]{0,63}\Z")
CAPABILITIES=frozenset({"status","telemetry","input","output","storage","network"})
READ_TARGETS=frozenset({"status","time","health","stats","resources","next-tasks","attention","diagnose"})
CAPACITY=256


def name_ok(value):
    return isinstance(value,str) and NAME.fullmatch(value) is not None


class RegistryCommands:
    def _device_add(self,store,arg,usage):
        parts=arg.split(maxsplit=2)
        if len(parts)!=3 or not name_ok(parts[0]) or len(parts[2])>256:
            return failure(usage)
        key,caps,label=parts
        caps=set(caps.split(","))
        if not caps or not caps<=CAPABILITIES:
            return failure("Unknown declared capability.")
        if store.db.execute("SELECT 1 FROM devices WHERE name=?",(key,)).fetchone():
            return failure("Device already exists.","conflict")
        if store.db.execute("SELECT count(*) FROM devices").fetchone()[0]>=CAPACITY:
            return failure("Device capacity reached.","limit")
        store.db.execute("INSERT INTO devices VALUES (?,?,?)",(key,",".join(sorted(caps)),label))
        return Result(True,"Device recorded; capabilities are declarations, not verified connections.")

    def _devices(self,store,arg,usage):
        offset=offset_for(arg)
        if offset is None:
            return failure(usage)
        rows=store.db.execute("SELECT name,capabilities,label FROM devices ORDER BY name LIMIT 51 OFFSET ?",(offset,))
        return Result(True,page(f"{n} [declared:{c}] {label}" for n,c,label in rows))

    def _device_show(self,store,arg,usage):
        if not name_ok(arg):
            return failure(usage)
        row=store.db.execute("SELECT capabilities,label FROM devices WHERE name=?",(arg,)).fetchone()
        return Result(True,f"{arg}: {row[1]}\ndeclared_capabilities={row[0]}\nconnection=unverified") if row else failure("Device not found.","not_found")

    def _device_remove(self,store,arg,usage):
        parts=arg.split()
        if len(parts)!=2 or not name_ok(parts[0]) or parts[1]!="--confirm":
            return failure(usage)
        n=store.db.execute("DELETE FROM devices WHERE name=?",(parts[0],)).rowcount
        return Result(True,"Device removed.") if n else failure("Device not found.","not_found")

    def _tool_register(self,store,arg,usage):
        from .core import COMMANDS, ALIASES
        parts=arg.split()
        if len(parts)!=2 or not name_ok(parts[0]) or parts[0] in COMMANDS or parts[0] in ALIASES or parts[1] not in READ_TARGETS:
            return failure(usage)
        alias,target=parts
        if not self.allowed(target):
            return failure("Target denied.","permission_denied")
        if store.db.execute("SELECT 1 FROM local_tools WHERE name=?",(alias,)).fetchone():
            return failure("Tool already exists.","conflict")
        if store.db.execute("SELECT count(*) FROM local_tools").fetchone()[0]>=CAPACITY:
            return failure("Tool capacity reached.","limit")
        store.db.execute("INSERT INTO local_tools VALUES (?,?)",(alias,target))
        return Result(True,"Read-only tool alias registered.")

    def _tools_local(self,store,arg,usage):
        offset=offset_for(arg)
        if offset is None:
            return failure(usage)
        rows=store.db.execute("SELECT name,target FROM local_tools ORDER BY name")
        visible=(f"{n} -> {t}" for n,t in rows if t in READ_TARGETS and self.allowed(t))
        return Result(True,page(islice(visible,offset,None)))

    def _tool_call(self,store,arg,usage):
        if not name_ok(arg):
            return failure(usage)
        row=store.db.execute("SELECT target FROM local_tools WHERE name=?",(arg,)).fetchone()
        if not row:
            return failure("Tool not found.","not_found")
        target=row[0]
        if target not in READ_TARGETS or not self.allowed(target):
            return failure("Target denied.","permission_denied")
        action,result=self._dispatch(store,target)
        store.audit(action,"ok" if result.ok else "rejected")
        return result

    def _tool_remove(self,store,arg,usage):
        parts=arg.split()
        if len(parts)!=2 or not name_ok(parts[0]) or parts[1]!="--confirm":
            return failure(usage)
        n=store.db.execute("DELETE FROM local_tools WHERE name=?",(parts[0],)).rowcount
        return Result(True,"Tool removed.") if n else failure("Tool not found.","not_found")
