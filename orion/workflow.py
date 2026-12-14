"""Bounded atomic workflows of non-destructive, allowlisted mutations."""
import hashlib
import json
import re

WORKFLOW_ACTIONS = frozenset({"remember", "task-add", "task-edit", "task-done",
                              "task-reopen", "remind", "remind-every", "tag-add", "goal-add", "goal-done", "goal-reopen", "pref-set", "link-add", "task-priority", "task-depend", "episode-add", "observe"})
REQUEST_ID = re.compile(r"[A-Za-z0-9_-]{16,128}\Z")


class AbortWorkflow(Exception):
    def __init__(self, index, code):
        self.index = index
        self.code = code


def validate(commands, request_id):
    if not isinstance(commands, (list, tuple)) or not 1 <= len(commands) <= 20:
        raise ValueError("Workflow must contain 1–20 commands")
    if any(not isinstance(c, str) or not 1 <= len(c) <= 4096 for c in commands):
        raise ValueError("Invalid command")
    if request_id is not None and (not isinstance(request_id, str) or not REQUEST_ID.fullmatch(request_id)):
        raise ValueError("Invalid request ID")
    # The receipt contains a digest, not raw command text; it is not a secret hash.
    return hashlib.sha256(json.dumps(commands, ensure_ascii=True, separators=(",", ":")).encode("ascii")).hexdigest()
