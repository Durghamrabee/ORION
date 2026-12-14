"""Trusted desktop RPCs for private local knowledge, history and advisory agents."""

import sqlite3
from . import library
from .agents import team
from .agents.local import valid_prompt
from .workspace import valid_name

METHODS = {
    "library-files": (),
    "library-list": (),
    "library-index": ("name", "semantic", "confirmed"),
    "library-remove": ("name", "confirmed"),
    "library-search": ("text", "semantic", "confirmed"),
    "team-route": ("role", "text"),
    "team-answer": ("role", "text", "sources", "semantic", "confirmed"),
    "team-review": ("text", "answer", "sources", "confirmed"),
    "history-save": ("messages", "confirmed"),
    "history-search": ("text",),
    "history-clear": ("confirmed",),
    "diagnostic-errors": (),
}


def response(code, text, **fields):
    return {"protocol": 1, "ok": code in {"ok", "advisory"}, "code": code, "text": text, **fields}


def dispatch(core, data):
    method = data["method"]
    fields = METHODS[method]
    if set(data) != {"method", "protocol", *fields}:
        raise ValueError("Unexpected fields")
    if "confirmed" in fields and data["confirmed"] is not True:
        return response("approval_required", "Confirm this local operation.")
    for flag in ("semantic", "sources"):
        if (
            flag in data
            and not (method == "team-review" and flag == "sources")
            and type(data[flag]) is not bool
        ):
            raise ValueError("Expected a Boolean")
    feature = method.split("-")[0]
    mode = {
        "history-clear": "delete",
        "library-remove": "delete",
        "history-save": "write",
        "library-index": "write",
    }.get(method, "read")
    denied = response("permission_denied", "Operation denied by local policy.")
    if not core.policy.allows(feature, mode):
        return denied
    query = data.get("text", "")
    if not isinstance(query, str) or len(query) > 1024 or (query and not valid_prompt(query)):
        raise ValueError("Invalid text")
    query = query.strip()
    try:
        if method == "diagnostic-errors":
            if not core.allowed("audit"):
                return denied
            with core.memory.read_transaction() as store:
                rows = store.db.execute(
                    "SELECT at,action,outcome FROM audit WHERE outcome<>'ok' ORDER BY id DESC LIMIT 50"
                )
                return response("ok", "\n".join(" · ".join(r) for r in rows) or "—")
        if feature == "history":
            return history(core, method, data, query)
        if feature == "library":
            if not core.policy.allows("library", "read") or not core.policy.allows(
                "agent-memory", "read"
            ):
                return denied
            if method in {"library-files", "library-index"}:
                if not core.allowed("files") or not core.allowed("file-read"):
                    return denied
                if core.workspace is None:
                    return response(
                        "workspace_required", "Set ORION_WORKSPACE to an absolute local folder."
                    )
            if method == "library-files":
                names = core.workspace.listing(documents=True)
                return response("ok", str(len(names)), names=names)
            if method == "library-list":
                with core.memory.read_transaction() as store:
                    rows = store.db.execute(
                        "SELECT name,count(*),model FROM library GROUP BY name,model ORDER BY name LIMIT 200"
                    )
                    return response(
                        "ok", "\n".join(f"{n} · {c} · {m or 'text'}" for n, c, m in rows) or "—"
                    )
            if "name" in data and not valid_name(data["name"], document=True):
                raise ValueError("Invalid file")
            if method == "library-remove":
                with core.memory.transaction() as store:
                    count = store.db.execute(
                        "DELETE FROM library WHERE name=?", (data["name"],)
                    ).rowcount
                    store.audit(method, "ok")
                return response("ok", str(count), removed=count)
            if data["semantic"] and not team.permitted(core, "memory"):
                return denied
            if method == "library-index":
                count = library.index(core, data["name"], data["semantic"])
                return response("ok", f"{data['name']} · {count}", chunks=count)
            if not query:
                raise ValueError("Empty query")
            matches = library.search(core, query, data["semantic"])
            return response("ok", library.citations(matches) or "—", matches=matches)
        if not query or not team.permitted(core, "supervisor"):
            return denied
        if method == "team-review":
            if not team.permitted(core, "critic"):
                return denied
            if (
                not isinstance(data["answer"], str)
                or not valid_prompt(data["answer"][:1800])
                or not isinstance(data["sources"], str)
            ):
                raise ValueError("Invalid review")
            review = team.critique(query, data["answer"], data["sources"])
            return response("advisory", review["text"], agent=review)
        role = team.route(query) if data["role"] == "auto" else data["role"]
        if not isinstance(role, str) or not team.permitted(core, role):
            return denied
        if method == "team-route":
            return response("ok", role, model=team.PROFILES[role].model)
        matches = []
        if data["sources"]:
            if not core.policy.allows("library", "read") or not team.permitted(core, "memory"):
                return denied
            matches = library.search(core, query, data["semantic"])
            if not matches:
                return response("no_evidence", "No matching local sources. No answer generated.")
        answer = team.draft(role, query, matches)
        return response("advisory", answer["text"], agent=answer, sources=library.citations(matches))
    except ImportError:
        return response("dependency_missing", "Install the documents or semantic extra.")
    except sqlite3.Error:
        return response("storage_error", "Storage unavailable. No operation committed.")
    except Exception:
        return response(
            "unavailable", "Check the input, file limits and local model. No cloud fallback."
        )


def history(core, method, data, query):
    if method == "history-search":
        with core.memory.read_transaction() as store:
            rows = store.db.execute(
                """SELECT at,speaker,body FROM conversation
                WHERE instr(fold(body),?)>0 ORDER BY id DESC LIMIT 30""",
                (query.casefold(),),
            )
            return response(
                "ok", "\n\n".join(f"{at} UTC · {speaker}\n{text}" for at, speaker, text in rows) or "—"
            )
    with core.memory.transaction() as store:
        if method == "history-clear":
            store.db.execute("DELETE FROM conversation")
        else:
            batch = data["messages"]
            if (
                not isinstance(batch, list)
                or not 1 <= len(batch) <= 80
                or any(
                    not isinstance(row, list)
                    or len(row) != 2
                    or row[0] not in ("YOU", "ORION")
                    or not isinstance(row[1], str)
                    or not 1 <= len(row[1]) <= 4096
                    for row in batch
                )
            ):
                raise ValueError("Invalid transcript")
            if store.db.execute("SELECT count(*) FROM conversation").fetchone()[0] + len(batch) > 2000:
                return response("limit", "History full.")
            store.db.executemany("INSERT INTO conversation(speaker,body) VALUES (?,?)", batch)
        store.audit(method, "ok")
    return response("ok", "✓")
