"""Local operator policy; restriction only, never an authentication mechanism."""
from dataclasses import dataclass

CAPABILITIES = frozenset({"read", "write", "delete"})
FEATURE_DENIALS = frozenset({"workflow", "context-set", "context-read", "cognitive", "runtime", "system", "desktop", "voice", "vision", "lab",
    "library", "history", "team", "diagnostic", "mobile", "reports",
    "agent-general", "agent-engineering", "agent-coding", "agent-planner",
    "agent-researcher", "agent-memory", "agent-critic", "agent-supervisor"})


@dataclass(frozen=True)
class Policy:
    permissions: frozenset = CAPABILITIES
    denied: frozenset = frozenset()

    def __post_init__(self):
        object.__setattr__(self, "permissions", frozenset(self.permissions))
        object.__setattr__(self, "denied", frozenset(self.denied))
        if not self.permissions <= CAPABILITIES:
            raise ValueError("Unknown capability")

    def allows(self, name, permission):
        return name not in self.denied and permission in self.permissions

    def restrict(self, permissions, denied=()):
        return Policy(self.permissions & frozenset(permissions), self.denied | frozenset(denied))
