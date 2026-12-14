"""Allowlisted deterministic command engine; transport-independent."""
import sqlite3
import unicodedata
from dataclasses import dataclass
from datetime import datetime
from types import MappingProxyType
from typing import FrozenSet

from . import __version__
from .memory import PAGE_LIMIT


@dataclass(frozen=True)
class Result:
    ok: bool
    text: str
    code: str = "ok"


@dataclass(frozen=True)
class Command:
    permission: str
    usage: str
    handler: str


COMMANDS = MappingProxyType({
    "help": Command("read", "help", "_help"),
    "status": Command("read", "status", "_status"),
    "time": Command("read", "time", "_time"),
    "remember": Command("write", "remember KEY VALUE", "_remember"),
    "recall": Command("read", "recall KEY", "_recall"),
    "list": Command("read", "list", "_list"),
    "search": Command("read", "search QUERY", "_search"),
    "forget": Command("delete", "forget KEY --confirm", "_forget"),
    "task-add": Command("write", "task-add TITLE", "_task_add"),
    "tasks": Command("read", "tasks [open|done|all]", "_tasks"),
    "task-done": Command("write", "task-done ID", "_task_done"),
    "task-delete": Command("delete", "task-delete ID --confirm", "_task_delete"),
})
DEFAULT_PERMISSIONS = frozenset({"read", "write", "delete"})
ALIASES = MappingProxyType({
    "مساعدة": "help", "الحالة": "status", "الوقت": "time",
    "تذكر": "remember", "استرجع": "recall", "الذاكرة": "list",
    "احذف": "forget", "ابحث": "search", "مهمة": "task-add",
    "المهام": "tasks", "انجز": "task-done", "احذف-مهمة": "task-delete",
})


def failure(text, code="invalid"):
    return Result(False, text, code)


def valid_key(key):
    return bool(key) and len(key) <= 128 and not any(c.isspace() for c in key)


def task_id(value):
    if not value.isascii() or not value.isdecimal() or len(value) > 19:
        return None
    number = int(value)
    return number if 0 < number <= 2**63 - 1 else None


def page(items):
    lines = list(items)
    return "\n".join(lines[:PAGE_LIMIT] + (["(more results; refine search)"] if len(lines) > PAGE_LIMIT else [])) or "(empty)"


class Core:
    def __init__(self, memory, permissions: FrozenSet[str] = DEFAULT_PERMISSIONS):
        self.memory = memory
        self.permissions = frozenset(permissions)
        if not self.permissions <= DEFAULT_PERMISSIONS:
            raise ValueError("Unknown capability")

    def execute(self, raw):
        try:
            with self.memory.transaction() as store:
                action, result = self._dispatch(store, raw)
                store.audit(action, "ok" if result.ok else "rejected")
            return result
        except (OSError, sqlite3.Error):
            return failure("Local storage error; operation not committed.", "storage_error")

    def _dispatch(self, store, raw):
        if (not isinstance(raw, str) or not raw.strip() or len(raw) > 4096
                or any(unicodedata.category(c) in {"Cc", "Cs"} for c in raw)):
            return "invalid", failure("Invalid command (1–4096 characters; no control characters).")
        parts = raw.strip().split(maxsplit=1)
        name = ALIASES.get(parts[0].casefold(), parts[0].casefold())
        arg = parts[1].strip() if len(parts) == 2 else ""
        command = COMMANDS.get(name)
        if command is None:
            return "unknown", failure("Unknown command. Type help.", "unknown_command")
        if command.permission not in self.permissions:
            return name, failure("Permission denied.", "permission_denied")
        return name, getattr(self, command.handler)(store, arg, command.usage)

    def _help(self, store, arg, usage):
        if arg:
            return failure(usage)
        return Result(True, "\n".join(c.usage for c in COMMANDS.values() if c.permission in self.permissions))

    def _status(self, store, arg, usage):
        return failure(usage) if arg else Result(True, f"ORION {__version__} | local | online")

    def _time(self, store, arg, usage):
        return failure(usage) if arg else Result(True, datetime.now().astimezone().isoformat(timespec="seconds"))

    def _list(self, store, arg, usage):
        return failure(usage) if arg else Result(True, page(store.keys()))

    def _search(self, store, arg, usage):
        return Result(True, page(store.search(arg))) if 0 < len(arg) <= 256 else failure(usage)

    def _remember(self, store, arg, usage):
        pair = arg.split(maxsplit=1)
        if len(pair) != 2 or not valid_key(pair[0]) or not pair[1].strip():
            return failure(usage)
        store.put(*pair)
        return Result(True, "Saved.")

    def _recall(self, store, arg, usage):
        if not valid_key(arg):
            return failure(usage)
        value = store.get(arg)
        return Result(True, value) if value is not None else failure("Not found.", "not_found")

    def _forget(self, store, arg, usage):
        pair = arg.split()
        if len(pair) != 2 or pair[1] != "--confirm" or not valid_key(pair[0]):
            return failure(usage)
        return Result(True, "Deleted.") if store.delete(pair[0]) else failure("Not found.", "not_found")

    def _task_add(self, store, arg, usage):
        return Result(True, f"Task #{store.task_add(arg)} created.") if 0 < len(arg) <= 512 else failure(usage)

    def _tasks(self, store, arg, usage):
        state = arg.casefold() or "open"
        if state not in {"open", "done", "all"}:
            return failure(usage)
        return Result(True, page(f"#{i} [{'done' if done else 'open'}] {title}" for i, title, done in store.tasks(state)))

    def _task_done(self, store, arg, usage):
        i = task_id(arg)
        if i is None:
            return failure(usage)
        return Result(True, "Task completed.") if store.task_done(i) else failure("Open task not found.", "not_found")

    def _task_delete(self, store, arg, usage):
        pair = arg.split()
        if len(pair) != 2 or pair[1] != "--confirm" or task_id(pair[0]) is None:
            return failure(usage)
        return Result(True, "Task deleted.") if store.task_delete(task_id(pair[0])) else failure("Not found.", "not_found")
