"""Explicit, built-in extensions; no imports from user-controlled paths."""
from types import MappingProxyType

PLUGINS = MappingProxyType({
    "reminders": ("remind", "remind-every", "reminders", "due", "reminder-ack", "reminder-delete"),
    "health": ("health",),
})


class PluginManager:
    def __init__(self, enabled=None):
        self.enabled = frozenset(PLUGINS if enabled is None else enabled)
        if not self.enabled <= PLUGINS.keys():
            raise ValueError("Unknown plugin")

    def allows(self, command):
        return all(name in self.enabled for name, commands in PLUGINS.items() if command in commands)

    def names(self):
        return sorted(self.enabled)
