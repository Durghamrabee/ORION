"""Shared schema checks for startup, diagnostics and recovery."""
import sqlite3

SCHEMA_VERSION = 10


def validate_schema(db, version):
    if not 0 <= version <= SCHEMA_VERSION:
        raise sqlite3.DatabaseError("Unsupported schema")
    required = {"notes": {"key", "value"}, "audit": {"id", "at", "action", "outcome"}}
    if version >= 1:
        required["tasks"] = {"id", "title", "done"}
    if version >= 2:
        required["reminders"] = {"id", "due", "title", "ack"}
    if version >= 3:
        required["reminders"].add("repeat_seconds")
    if version >= 4:
        required["note_tags"] = {"note_key", "tag"}
        required["workflow_receipts"] = {"request_id", "digest", "step_count"}
        required["vault_notes"] = {"name", "ciphertext"}
    if version >= 5:
        required["goals"] = {"key", "parent", "title", "done"}
        required["preferences"] = {"key", "value"}
        required["knowledge_edges"] = {"source", "relation", "target"}
    if version >= 6:
        required["tasks"].add("priority")
        required["task_dependencies"] = {"task","prerequisite"}
        required["episodes"] = {"id","at","body"}
        required["observations"] = {"key","value","at","expires"}
    if version >= 7:
        required["agent_jobs"] = {"id","request_id","priority","payload","digest","state","code"}
        required["agent_control"] = {"id","stopped"}
    if version >= 8:
        required["agent_jobs"].update({"not_before","not_after","approval_until"})
    if version >= 9:
        required["runtime_state"]={"id","owner","pid","heartbeat","ticks","jobs","errors"}
        required["runtime_services"]={"name","enabled"}
        required["devices"]={"name","capabilities","label"}
        required["local_tools"]={"name","target"}
    if version >= 10:
        required["library"]={"name","seq","location","body","model","vector"}
        required["conversation"]={"id","at","speaker","body"}
    tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if not required.keys() <= tables:
        raise sqlite3.DatabaseError("Missing ORION tables")
    for table, columns in required.items():
        actual = {r[1] for r in db.execute(f"PRAGMA table_info({table})")}
        if not columns <= actual:
            raise sqlite3.DatabaseError("Invalid ORION table")


def validate_database(db):
    version = db.execute("PRAGMA user_version").fetchone()[0]
    validate_schema(db, version)
    if db.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
        raise sqlite3.DatabaseError("Invalid ORION database")
    if db.execute("PRAGMA foreign_key_check").fetchone() is not None:
        raise sqlite3.DatabaseError("Invalid foreign keys")
    return version
