"""Validated local operator configuration; no secrets or dynamic code."""
import json
from dataclasses import dataclass
from pathlib import Path

from .plugins import PLUGINS

CAPABILITIES = frozenset({"read", "write", "delete"})


@dataclass(frozen=True)
class Settings:
    permissions: frozenset = CAPABILITIES
    plugins: frozenset = frozenset(PLUGINS)
    poll_seconds: int = 5
    denied: frozenset = frozenset()

    @classmethod
    def load(cls, path=None):
        if path is None:
            return cls()
        with Path(path).open("rb") as stream:
            raw = stream.read(16385)
        if len(raw) > 16384:
            raise ValueError("Config too large")
        def unique(pairs):
            result = {}
            for key, value in pairs:
                if key in result:
                    raise ValueError("Duplicate config key")
                result[key] = value
            return result
        try:
            data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
        except RecursionError as exc:
            raise ValueError("Config nesting too deep") from exc
        if not isinstance(data, dict) or not data.keys() <= {"permissions", "plugins", "poll_seconds", "denied_commands"}:
            raise ValueError("Invalid config keys")
        def names(key, allowed):
            values = data.get(key, sorted(allowed))
            if not isinstance(values, list) or not all(isinstance(v, str) for v in values):
                raise ValueError("Invalid config list")
            result = frozenset(values)
            if not result <= allowed:
                raise ValueError("Unknown config entry")
            return result
        interval = data.get("poll_seconds", 5)
        if type(interval) is not int or not 1 <= interval <= 3600:
            raise ValueError("Invalid poll_seconds")
        from .core import COMMANDS
        denied = data.get("denied_commands", [])
        if not isinstance(denied, list) or not all(isinstance(v,str) for v in denied):
            raise ValueError("Invalid denied_commands")
        if not set(denied) <= COMMANDS.keys() | {"workflow", "context-set", "context-read", "cognitive", "runtime", "system", "desktop", "voice", "vision", "lab"}:
            raise ValueError("Unknown denied command")
        return cls(names("permissions", CAPABILITIES), names("plugins", PLUGINS.keys()), interval, frozenset(denied))
