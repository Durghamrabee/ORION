"""Bounded ephemeral sessions for trusted local adapters; not authentication."""
import secrets
import time
import unicodedata
from dataclasses import dataclass, field
from threading import RLock


@dataclass
class _Session:
    policy: object
    expires: float
    context: dict = field(default_factory=dict)
    working: list = field(default_factory=list)


class SessionManager:
    def __init__(self, core, *, ttl=1800, capacity=32, clock=time.monotonic):
        if type(ttl) is not int or not 1 <= ttl <= 86400 or type(capacity) is not int or not 1 <= capacity <= 256:
            raise ValueError("Invalid session limits")
        self.core = core
        self.ttl = ttl
        self.capacity = capacity
        self.clock = clock
        self._lock = RLock()
        self._sessions = {}

    def _prune(self):
        now = self.clock()
        for sid in list(self._sessions):
            if self._sessions[sid].expires <= now:
                del self._sessions[sid]

    def _get(self, sid):
        self._prune()
        if sid not in self._sessions:
            raise KeyError("Unknown or expired session")
        return self._sessions[sid]

    def open(self, permissions, denied=()):
        with self._lock:
            self._prune()
            if len(self._sessions) >= self.capacity:
                raise ValueError("Session capacity reached")
            sid = secrets.token_urlsafe(24)
            self._sessions[sid] = _Session(self.core.policy.restrict(permissions, denied), self.clock() + self.ttl)
            return sid

    def close(self, sid):
        with self._lock:
            return self._sessions.pop(sid, None) is not None

    def set_context(self, sid, key, value):
        with self._lock:
            session = self._get(sid)
            if not session.policy.allows("context-set", "write"):
                raise PermissionError("Context write denied")
            if not isinstance(key, str) or not 1 <= len(key) <= 64 or not isinstance(value, str) or len(value) > 1024:
                raise ValueError("Invalid context")
            if any(unicodedata.category(c) in {"Cc","Cs"} for c in key + value):
                raise ValueError("Invalid context characters")
            if key not in session.context and len(session.context) >= 32:
                raise ValueError("Context capacity reached")
            session.context[key] = value

    def context(self, sid):
        with self._lock:
            session = self._get(sid)
            if not session.policy.allows("context-read", "read"):
                raise PermissionError("Context read denied")
            return dict(session.context)

    def execute(self, sid, raw):
        # Hold the manager lock through dispatch so close/expiry cannot race admission.
        with self._lock:
            session = self._get(sid)
            return self.core.restricted(session.policy).execute(raw)

    def prepare_request(self, sid, text, planner=None):
        from .cognition import CognitiveEngine
        with self._lock:
            session = self._get(sid)
            outcome=CognitiveEngine(self.core.restricted(session.policy),planner).prepare(text)
            self._record(session,outcome)
            return outcome

    def execute_plan(self, sid, plan, *, approval=None, request_id=None):
        from .cognition import CognitiveEngine
        with self._lock:
            session = self._get(sid)
            outcome=CognitiveEngine(self.core.restricted(session.policy)).execute(
                plan, approval=approval, request_id=request_id)
            self._record(session,outcome)
            return outcome

    def _record(self, session, outcome):
        if session.policy.allows("context-set","write"):
            session.working.append({"code":outcome.code,"ok":outcome.ok,
                                    "steps":len(outcome.plan.steps) if outcome.plan else 0})
            del session.working[:-12]

    def working_memory(self,sid):
        with self._lock:
            session=self._get(sid)
            if not session.policy.allows("context-read","read"):
                raise PermissionError("Working memory denied")
            return tuple(dict(item) for item in session.working)

    def simulate_plan(self,sid,plan):
        from .cognition import CognitiveEngine
        with self._lock:
            session=self._get(sid)
            outcome=CognitiveEngine(self.core.restricted(session.policy)).simulate(plan)
            self._record(session,outcome)
            return outcome
