"""Persistent goals, explicit preferences, and evidence-backed note relationships."""
from .contracts import Result, failure, valid_key, page, offset_for


def parts_valid(parts):
    return all(valid_key(v) and len(v) <= 64 and v != "-" for v in parts)


class StrategyCommands:
    def _goal_add(self, store, arg, usage):
        parts = arg.split(maxsplit=2)
        if len(parts) != 3 or not parts_valid(parts[:1]) or len(parts[2]) > 512:
            return failure(usage)
        key, parent, title = parts
        if parent != "-" and not parts_valid([parent]):
            return failure(usage)
        if store.goal(key) or (parent != "-" and (not store.goal(parent) or store.goal(parent)[3])):
            return failure("Goal already exists or parent is missing/closed.", "conflict")
        # New keys only: parent links are immutable and cannot introduce cycles.
        store.db.execute("INSERT INTO goals(key,parent,title) VALUES (?,?,?)",
                         (key,None if parent == "-" else parent,title))
        return Result(True,"Goal created.")

    def _goals(self, store, arg, usage):
        offset = offset_for(arg)
        if offset is None:
            return failure(usage)
        rows = store.db.execute("SELECT key,parent,title,done FROM goals ORDER BY key LIMIT 51 OFFSET ?",(offset,))
        return Result(True,page(f"{k} [{'done' if d else 'open'}] parent={par or '-'} {t}" for k,par,t,d in rows))

    def _goal_show(self, store, arg, usage):
        if not parts_valid([arg]):
            return failure(usage)
        row = store.goal(arg)
        if row is None:
            return failure("Goal not found.","not_found")
        key,parent,title,done = row
        total,closed = store.db.execute("SELECT count(*),coalesce(sum(done),0) FROM goals WHERE parent=?",(key,)).fetchone()
        children = store.db.execute("SELECT key,title,done FROM goals WHERE parent=? ORDER BY key LIMIT 51",(key,))
        listing = page(f"{k} [{'done' if d else 'open'}] {t}" for k,t,d in children)
        return Result(True,f"{key} [{'done' if done else 'open'}] {title}\nparent={parent or '-'} milestones={closed}/{total}\n{listing}")

    def _goal_done(self, store, arg, usage):
        if not parts_valid([arg]):
            return failure(usage)
        row = store.goal(arg)
        if row is None or row[3]:
            return failure("Open goal not found.","not_found")
        if store.db.execute("SELECT 1 FROM goals WHERE parent=? AND done=0 LIMIT 1",(arg,)).fetchone():
            return failure("Complete the open milestones first.","blocked")
        store.db.execute("UPDATE goals SET done=1 WHERE key=?",(arg,))
        return Result(True,"Goal completed.")

    def _goal_reopen(self, store, arg, usage):
        if not parts_valid([arg]):
            return failure(usage)
        row = store.goal(arg)
        if row is None or not row[3]:
            return failure("Completed goal not found.","not_found")
        if row[1] is not None and store.goal(row[1])[3]:
            return failure("Reopen the parent first.","blocked")
        store.db.execute("UPDATE goals SET done=0 WHERE key=?",(arg,))
        return Result(True,"Goal reopened.")

    def _pref_set(self, store, arg, usage):
        parts = arg.split(maxsplit=1)
        if len(parts) != 2 or not parts_valid(parts[:1]) or len(parts[1]) > 512:
            return failure(usage)
        store.db.execute("INSERT INTO preferences VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",parts)
        return Result(True,"Preference saved.")

    def _pref_get(self, store, arg, usage):
        if not parts_valid([arg]):
            return failure(usage)
        row = store.db.execute("SELECT value FROM preferences WHERE key=?",(arg,)).fetchone()
        return Result(True,row[0]) if row else failure("Preference not found.","not_found")

    def _prefs(self, store, arg, usage):
        offset = offset_for(arg)
        if offset is None:
            return failure(usage)
        return Result(True,page(r[0] for r in store.db.execute("SELECT key FROM preferences ORDER BY key LIMIT 51 OFFSET ?",(offset,))))

    def _pref_delete(self, store, arg, usage):
        parts = arg.split()
        if len(parts) != 2 or parts[1] != "--confirm" or not parts_valid(parts[:1]):
            return failure(usage)
        removed = store.db.execute("DELETE FROM preferences WHERE key=?",(parts[0],)).rowcount
        return Result(True,"Preference removed.") if removed else failure("Preference not found.","not_found")

    def _link_add(self, store, arg, usage):
        parts = arg.split()
        if len(parts) != 3 or not parts_valid(parts) or parts[0] == parts[2]:
            return failure(usage)
        source, relation, target = parts
        if store.get(source) is None or store.get(target) is None:
            return failure("Both notes must exist.","not_found")
        store.db.execute("INSERT OR IGNORE INTO knowledge_edges VALUES (?,?,?)",(source,relation.casefold(),target))
        return Result(True,"Relationship saved.")

    def _link_remove(self, store, arg, usage):
        parts = arg.split()
        if len(parts) != 4 or parts[3] != "--confirm" or not parts_valid(parts[:3]):
            return failure(usage)
        source,relation,target = parts[:3]
        removed = store.db.execute("DELETE FROM knowledge_edges WHERE source=? AND relation=? AND target=?",(source,relation.casefold(),target)).rowcount
        return Result(True,"Relationship removed.") if removed else failure("Relationship not found.","not_found")

    def _links(self, store, arg, usage):
        parts = arg.split()
        if not 1 <= len(parts) <= 2 or not parts_valid(parts[:1]):
            return failure(usage)
        offset = offset_for(parts[1] if len(parts)==2 else "")
        if offset is None:
            return failure(usage)
        rows = store.db.execute("SELECT source,relation,target FROM knowledge_edges WHERE source=? OR target=? ORDER BY source,relation,target LIMIT 51 OFFSET ?",(parts[0],parts[0],offset))
        return Result(True,page(f"{a} -[{r}]-> {b}" for a,r,b in rows))

    def _reason(self, store, arg, usage):
        """Find evidence of a directed path, at most two edges. Never invent facts."""
        parts = arg.split()
        if len(parts) != 2 or not parts_valid(parts) or parts[0]==parts[1]:
            return failure(usage)
        source,target = parts
        if store.get(source) is None or store.get(target) is None:
            return failure("Both notes must exist.","not_found")
        direct = store.db.execute("SELECT relation FROM knowledge_edges WHERE source=? AND target=? ORDER BY relation LIMIT 1",(source,target)).fetchone()
        if direct:
            return Result(True,f"Direct evidence: {source} -[{direct[0]}]-> {target}")
        path = store.db.execute("SELECT a.relation,a.target,b.relation FROM knowledge_edges a JOIN knowledge_edges b ON a.target=b.source WHERE a.source=? AND b.target=? AND a.target NOT IN (?,?) ORDER BY a.target,a.relation,b.relation LIMIT 1",(source,target,source,target)).fetchone()
        if path:
            return Result(True,f"Two-edge evidence: {source} -[{path[0]}]-> {path[1]} -[{path[2]}]-> {target}\nPath only; no new relation inferred.")
        return failure("No directed path within two edges.","not_found")
