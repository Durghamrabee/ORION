"""Executive control, explicit memory and observed state. No autonomous side effects."""
from collections import deque
from datetime import datetime, timedelta
from .contracts import Result, failure, task_id, page, offset_for
from .strategy import parts_valid
from .scheduler import utc_stamp, parse_due

GRAPH_DEPTH = 6
GRAPH_BUDGET = 512


def task_pair(arg):
    parts = arg.split()
    if len(parts) != 2:
        return None
    a,b = map(task_id,parts)
    return (a,b) if a is not None and b is not None and a!=b else None


def query_text(arg):
    return bool(arg) and len(arg)<=256


class ExecutiveCommands:
    def _task_priority(self, store, arg, usage):
        parts = arg.split()
        if len(parts)!=2 or task_id(parts[0]) is None or parts[1] not in {"1","2","3","4","5"}:
            return failure(usage)
        changed=store.db.execute("UPDATE tasks SET priority=? WHERE id=?",(int(parts[1]),task_id(parts[0]))).rowcount
        return Result(True,"Priority updated.") if changed else failure("Task not found.","not_found")

    def _task_depend(self, store, arg, usage):
        pair=task_pair(arg)
        if pair is None:
            return failure(usage)
        dependent, prerequisite=pair
        rows=store.db.execute("SELECT id,done FROM tasks WHERE id IN (?,?)",pair).fetchall()
        if len(rows)!=2:
            return failure("Both tasks must exist.","not_found")
        if dict(rows)[dependent]:
            return failure("Reopen the dependent task first.","blocked")
        # UNION (not UNION ALL) guarantees termination even if an imported graph is cyclic.
        cycle=store.db.execute("WITH RECURSIVE reach(id) AS (SELECT ? UNION SELECT d.prerequisite FROM task_dependencies d JOIN reach r ON d.task=r.id) SELECT 1 FROM reach WHERE id=? LIMIT 1",(prerequisite,dependent)).fetchone()
        if cycle:
            return failure("Dependency would create a cycle.","conflict")
        store.db.execute("INSERT OR IGNORE INTO task_dependencies VALUES (?,?)",pair)
        return Result(True,"Dependency saved.")

    def _task_undepend(self, store, arg, usage):
        parts=arg.split()
        pair=task_pair(" ".join(parts[:2])) if len(parts)==3 and parts[2]=="--confirm" else None
        if pair is None:
            return failure(usage)
        changed=store.db.execute("DELETE FROM task_dependencies WHERE task=? AND prerequisite=?",pair).rowcount
        return Result(True,"Dependency removed.") if changed else failure("Dependency not found.","not_found")

    def _task_deps(self, store, arg, usage):
        parts=arg.split()
        if not 1<=len(parts)<=2 or task_id(parts[0]) is None:
            return failure(usage)
        offset=offset_for(parts[1] if len(parts)==2 else "")
        if offset is None:
            return failure(usage)
        i=task_id(parts[0])
        if not store.db.execute("SELECT 1 FROM tasks WHERE id=?",(i,)).fetchone():
            return failure("Task not found.","not_found")
        rows=store.db.execute("SELECT t.id,t.title,t.done FROM task_dependencies d JOIN tasks t ON t.id=d.prerequisite WHERE d.task=? ORDER BY t.id LIMIT 51 OFFSET ?",(i,offset))
        return Result(True,page(f"#{i} [{'done' if done else 'open'}] {title}" for i,title,done in rows))

    def _next_tasks(self, store, arg, usage):
        offset=offset_for(arg)
        if offset is None:
            return failure(usage)
        rows=store.db.execute("SELECT t.id,t.title,t.priority FROM tasks t WHERE t.done=0 AND NOT EXISTS (SELECT 1 FROM task_dependencies d JOIN tasks p ON p.id=d.prerequisite WHERE d.task=t.id AND p.done=0) ORDER BY t.priority DESC,t.id LIMIT 51 OFFSET ?",(offset,))
        return Result(True,page(f"#{i} [priority={priority}] {title}" for i,title,priority in rows))

    def _episode_add(self, store, arg, usage):
        parts=arg.split(maxsplit=1)
        if len(parts)!=2 or len(parts[1])>1024:
            return failure(usage)
        try:
            at=parse_due(parts[0])
        except (ValueError,OverflowError):
            return failure("Use an ISO8601 time with timezone.")
        i=store.db.execute("INSERT INTO episodes(at,body) VALUES (?,?)",(at,parts[1])).lastrowid
        return Result(True,f"Episode #{i} saved.")

    def _episodes(self, store, arg, usage):
        offset=offset_for(arg)
        if offset is None:
            return failure(usage)
        rows=store.db.execute("SELECT id,at,body FROM episodes ORDER BY at DESC,id DESC LIMIT 51 OFFSET ?",(offset,))
        return Result(True,page(f"#{i} {at} {body}" for i,at,body in rows))

    def _episode_find(self, store, arg, usage):
        if not query_text(arg):
            return failure(usage)
        rows=store.db.execute("SELECT id,at,body FROM episodes WHERE instr(fold(body),?)>0 ORDER BY at DESC,id DESC LIMIT 51",(arg.casefold(),))
        return Result(True,page(f"#{i} {at} {body}" for i,at,body in rows))

    def _episode_delete(self, store, arg, usage):
        parts=arg.split()
        if len(parts)!=2 or parts[1]!="--confirm" or task_id(parts[0]) is None:
            return failure(usage)
        changed=store.db.execute("DELETE FROM episodes WHERE id=?",(task_id(parts[0]),)).rowcount
        return Result(True,"Episode removed.") if changed else failure("Episode not found.","not_found")

    def _concept_find(self, store, arg, usage):
        # Explicit lexical semantic-memory retrieval, not an embedding model.
        terms=list(dict.fromkeys(arg.casefold().split()))
        if not query_text(arg) or not 1<=len(terms)<=5:
            return failure(usage)
        score=" + ".join("(CASE WHEN instr(fold(key),?)>0 OR instr(fold(value),?)>0 THEN 1 ELSE 0 END)" for _ in terms)
        params=[word for term in terms for word in (term,term)]
        rows=store.db.execute(f"SELECT key,score FROM (SELECT key,({score}) AS score FROM notes) WHERE score>0 ORDER BY score DESC,key LIMIT 51",params)
        return Result(True,page(f"{key} [matched={n}/{len(terms)}]" for key,n in rows))

    def _graph_path(self, store, arg, usage):
        parts=arg.split()
        if len(parts)!=2 or not parts_valid(parts) or parts[0]==parts[1]:
            return failure(usage)
        source,target=parts
        if store.get(source) is None or store.get(target) is None:
            return failure("Both notes must exist.","not_found")
        queue=deque([(source,())])
        visited={source}
        scanned=0
        while queue:
            node,path=queue.popleft()
            if len(path)>=GRAPH_DEPTH:
                continue
            remaining=GRAPH_BUDGET-scanned
            rows=store.db.execute("SELECT relation,target FROM knowledge_edges WHERE source=? ORDER BY target,relation LIMIT ?",(node,remaining+1))
            for relation,neighbor in rows:
                scanned+=1
                if scanned>GRAPH_BUDGET:
                    return failure("Graph search budget exhausted; narrow the query.","limit")
                if neighbor in visited:
                    continue
                new=path+((relation,neighbor),)
                if neighbor==target:
                    return Result(True,"Evidence path: "+source+"".join(f" -[{r}]-> {n}" for r,n in new)+"\nPath only; no new fact inferred.")
                visited.add(neighbor)
                queue.append((neighbor,new))
        return failure("No directed path within six edges.","not_found")

    def _observe(self, store, arg, usage):
        parts=arg.split(maxsplit=2)
        if len(parts)!=3 or not parts_valid(parts[:1]) or task_id(parts[1]) is None or len(parts[2])>512:
            return failure(usage)
        ttl=task_id(parts[1])
        if not 1<=ttl<=31536000:
            return failure(usage)
        try:
            now=self.clock()
            at=utc_stamp(now)
            expires=utc_stamp(now+timedelta(seconds=ttl))
        except (ValueError,OverflowError):
            return failure("Invalid observation time.")
        store.db.execute("INSERT INTO observations VALUES (?,?,?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value,at=excluded.at,expires=excluded.expires",(parts[0],parts[2],at,expires))
        return Result(True,"Observation saved (operator supplied).")

    def _world(self, store, arg, usage):
        offset=offset_for(arg)
        if offset is None:
            return failure(usage)
        now=utc_stamp(self.clock())
        rows=store.db.execute("SELECT key,value,at,expires FROM observations ORDER BY key LIMIT 51 OFFSET ?",(offset,))
        return Result(True,page(f"{k} [{'stale' if exp<=now else 'fresh'}; reported {at}; expires {exp}] {v}" for k,v,at,exp in rows))

    def _world_forget(self, store, arg, usage):
        parts=arg.split()
        if len(parts)!=2 or parts[1]!="--confirm" or not parts_valid(parts[:1]):
            return failure(usage)
        changed=store.db.execute("DELETE FROM observations WHERE key=?",(parts[0],)).rowcount
        return Result(True,"Observation removed.") if changed else failure("Observation not found.","not_found")

    def _attention(self, store, arg, usage):
        if arg:
            return failure(usage)
        now=utc_stamp(self.clock())
        lines=[]
        if self.allowed("next-tasks"):
            ready=store.db.execute("SELECT count(*) FROM tasks t WHERE t.done=0 AND NOT EXISTS (SELECT 1 FROM task_dependencies d JOIN tasks p ON p.id=d.prerequisite WHERE d.task=t.id AND p.done=0)").fetchone()[0]
            lines.append(f"ready_tasks={ready}")
        if self.allowed("due"):
            due=store.db.execute("SELECT count(*) FROM reminders WHERE ack=0 AND due<=?",(now,)).fetchone()[0]
            lines.append(f"due_reminders={due}")
        if self.allowed("world"):
            stale=store.db.execute("SELECT count(*) FROM observations WHERE expires<=?",(now,)).fetchone()[0]
            lines.append(f"stale_observations={stale}")
        return Result(True,"\n".join(lines) or "(no permitted signals)")
