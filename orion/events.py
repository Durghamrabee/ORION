"""In-process, post-commit events. Trusted subscribers only."""
from dataclasses import dataclass
from threading import RLock


@dataclass(frozen=True)
class Event:
    action: str
    outcome: str
    code: str


class EventBus:
    def __init__(self):
        self._lock = RLock()
        self._listeners = []
        self._failures = 0

    @property
    def failures(self):
        with self._lock:
            return self._failures

    def subscribe(self, listener):
        if not callable(listener):
            raise TypeError("Listener must be callable")
        with self._lock:
            self._listeners.append(listener)

    def publish(self, event):
        with self._lock:
            listeners = tuple(self._listeners)
        for listener in listeners:
            try:
                listener(event)
            except Exception:
                # Do not expose subscriber errors or undo a committed command.
                with self._lock:
                    self._failures += 1
