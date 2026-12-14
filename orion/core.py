"""Deterministic command routing, deny-by-default permissions."""
from dataclasses import dataclass
from datetime import datetime
from typing import FrozenSet


@dataclass(frozen=True)
class Result:
    ok: bool
    text: str


@dataclass(frozen=True)
class Command:
    permission: str
    usage: str


COMMANDS = {
    "help": Command("read", "help"),
    "status": Command("read", "status"),
    "time": Command("read", "time"),
    "remember": Command("write", "remember KEY VALUE"),
    "recall": Command("read", "recall KEY"),
    "list": Command("read", "list"),
    "forget": Command("delete", "forget KEY --confirm"),
}
DEFAULT_PERMISSIONS = frozenset({"read", "write", "delete"})
ALIASES = {"مساعدة": "help", "الحالة": "status", "الوقت": "time",
           "تذكر": "remember", "استرجع": "recall", "الذاكرة": "list",
           "احذف": "forget"}


class Core:
    def __init__(self, memory, permissions: FrozenSet[str] = DEFAULT_PERMISSIONS):
        self.memory = memory
        self.permissions = frozenset(permissions)

    def finish(self, action, ok, text):
        # Audit only canonical action/outcome, never arguments or note values.
        self.memory.audit(action, "ok" if ok else "rejected")
        return Result(ok, text)

    def execute(self, raw):
        if not isinstance(raw, str) or not raw.strip() or len(raw) > 4096:
            return self.finish("invalid", False, "Invalid command (1–4096 characters).")
        parts = raw.strip().split(maxsplit=1)
        name = ALIASES.get(parts[0].lower(), parts[0].lower())
        arg = parts[1].strip() if len(parts) == 2 else ""
        command = COMMANDS.get(name)
        if command is None:
            return self.finish("unknown", False, "Unknown command. Type help.")
        if command.permission not in self.permissions:
            return self.finish(name, False, "Permission denied.")
        if name in {"help", "status", "time", "list"} and arg:
            return self.finish(name, False, command.usage)
        if name == "help":
            return self.finish(name, True, "\n".join(c.usage for c in COMMANDS.values() if c.permission in self.permissions))
        if name == "status":
            return self.finish(name, True, "ORION 0.1.0 | local | online")
        if name == "time":
            return self.finish(name, True, datetime.now().astimezone().isoformat(timespec="seconds"))
        if name == "list":
            return self.finish(name, True, "\n".join(self.memory.keys()) or "(empty)")
        if name == "remember":
            pair = arg.split(maxsplit=1)
            if len(pair) != 2 or len(pair[0]) > 128 or not pair[1].strip():
                return self.finish(name, False, command.usage)
            self.memory.put(*pair)
            return self.finish(name, True, "Saved.")
        if name == "recall":
            if not arg or len(arg.split()) != 1 or len(arg) > 128:
                return self.finish(name, False, command.usage)
            value = self.memory.get(arg)
            return self.finish(name, value is not None, value if value is not None else "Not found.")
        if name == "forget":
            pair = arg.split()
            if len(pair) != 2 or pair[1] != "--confirm" or len(pair[0]) > 128:
                return self.finish(name, False, command.usage)
            removed = self.memory.delete(pair[0])
            return self.finish(name, removed, "Deleted." if removed else "Not found.")
        return self.finish("unknown", False, "Not implemented.")
