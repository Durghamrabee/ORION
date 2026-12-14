"""Deterministic bilingual intent planning with explicit, bounded execution.

No network, model calls, shell execution, or implicit tool invocation.
Provider outputs are untrusted proposals; policy and argument checks apply independently.
"""
import hashlib
import hmac
import json
import re
import unicodedata
from dataclasses import dataclass
from types import MappingProxyType
from typing import Protocol

from .core import Result, task_id, valid_key
from .scheduler import parse_due
from .workflow import REQUEST_ID, WORKFLOW_ACTIONS
from .strategy import parts_valid

# Only these tools are available to cognition; direct CLI commands remain separate.
READ_TOOLS = frozenset({"status", "time", "tasks", "recall", "search", "due", "reminders",
                        "health", "stats", "resources", "tag-find", "goals", "goal-show", "pref-get", "prefs", "links", "reason", "next-tasks", "task-deps", "episodes", "episode-find", "concept-find", "graph-path", "world", "attention"})
WRITE_TOOLS = frozenset({"remember", "task-add", "task-done", "task-edit", "task-reopen",
                         "remind", "remind-every", "tag-add", "goal-add", "goal-done", "goal-reopen", "pref-set", "link-add", "task-priority", "task-depend", "episode-add", "observe"})
MAX_INPUT = 2048
MAX_STEPS = 8


@dataclass(frozen=True)
class Step:
    tool: str
    args: tuple[str, ...] = ()


@dataclass(frozen=True)
class Proposal:
    intent: str
    steps: tuple[Step, ...]


@dataclass(frozen=True)
class Plan:
    intent: str
    steps: tuple[Step, ...]
    requires_approval: bool
    fingerprint: str


@dataclass(frozen=True)
class Outcome:
    ok: bool
    code: str
    text: str
    plan: Plan | None = None
    results: tuple[Result, ...] = ()


class Planner(Protocol):
    def propose(self, text: str) -> Proposal | None: ...


def clean(value, limit=MAX_INPUT):
    return (isinstance(value, str) and 0 < len(value) <= limit
            and bool(value.strip()) and value == value.strip()
            and not any(unicodedata.category(c) in {"Cc", "Cs", "Cf", "Zl", "Zp"} for c in value))


def canonical_phrase(text):
    # Only normalize the phrase used for exact matching, not stored values.
    return " ".join(text.casefold().rstrip("?؟").split())


EXACT = MappingProxyType({
    "what time is it": "time", "كم الساعة": "time", "شكد الساعة": "time",
    "شنو عندي اليوم": "due", "شنو عندي هسه": "due",
    "وريني مهامي": "tasks", "شعندي مهام": "tasks", "شكد الوقت": "time",
    "شكد الساعه": "time", "وريني التذكيرات": "reminders",
    "show tasks": "tasks", "show my tasks": "tasks", "اعرض مهامي": "tasks", "شنو مهامي": "tasks",
    "show reminders": "reminders", "اعرض التذكيرات": "reminders",
    "what is due": "due", "شنو المستحق": "due",
    "system status": "status", "حالة النظام": "status", "شلون النظام": "status",
    "check health": "health", "افحص النظام": "health",
    "show stats": "stats", "اعرض الاحصائيات": "stats",
    "show resources": "resources", "اعرض الموارد": "resources",
})
PATTERNS = (
    (r"(?:remember|احفظ) (\S+?)\s*=\s*(.+)", "remember"),
    (r"(?:recall|استرجع) (\S+)", "recall"),
    (r"(?:search for|ابحث عن) (.+)", "search"),
    (r"(?:add task|أضف مهمة|اضف مهمة|ضيف مهمة|ضيفلي مهمة|سجلي مهمة|ضيفلي مهمه) (.+)", "task-add"),
    (r"(?:complete task|انجز مهمة|أنجز مهمة|خلصت المهمة|كملت مهمة) ([0-9٠-٩]+)", "task-done"),
    (r"(?:reopen task|افتح مهمة) ([0-9]+)", "task-reopen"),
    (r"(?:edit task|عدل مهمة) ([0-9]+)\s*=\s*(.+)", "task-edit"),
    (r"(?:remind me at|ذكرني في) (\S+)\s*:\s+(.+)", "remind"),
    (r"(?:tag note|وسم ملاحظة) (\S+?)\s*=\s*(\S+)", "tag-add"),
    (r"(?:find tag|ابحث بالوسم) (\S+)", "tag-find"),
    (r"(?:create project|أنشئ مشروع|انشئ مشروع) (\S+?)\s*=\s*(.+)", "project"),
)


class RulePlanner:
    """Conservative templates. Unknown/ambiguous wording asks for clarification."""
    def propose(self, text):
        name = EXACT.get(canonical_phrase(text))
        if name:
            return Proposal(name, (Step(name),))
        if canonical_phrase(text) in {"daily briefing", "ملخص يومي", "ملخص اليوم"}:
            return Proposal("briefing", tuple(Step(t) for t in ("time", "tasks", "due")))
        for pattern, tool in PATTERNS:
            match = re.fullmatch(pattern, text, flags=re.IGNORECASE)
            if match:
                args = tuple(x.strip() for x in match.groups())
                if tool == "task-done":
                    args = (args[0].translate(str.maketrans("٠١٢٣٤٥٦٧٨٩","0123456789")),)
                if tool == "project":
                    key, value = args
                    return Proposal("project", (Step("remember", (key, value)),
                                                  Step("tag-add", (key, "project")),
                                                  Step("task-add", ("Review " + key,))))
                return Proposal(tool, (Step(tool, args),))
        return None


def validate_step(step):
    if type(step) is not Step or not isinstance(step.tool, str) or type(step.args) is not tuple:
        raise ValueError("Invalid tool proposal")
    tool, a = step.tool, step.args
    if tool not in READ_TOOLS | WRITE_TOOLS or not all(clean(x) for x in a):
        raise ValueError("Unsupported tool or arguments")
    if tool in {"next-tasks","episodes","world","attention"}:
        valid=len(a)==0
    elif tool=="task-deps":
        valid=len(a)==1 and task_id(a[0]) is not None
    elif tool in {"episode-find","concept-find"}:
        valid=len(a)==1 and len(a[0])<=256 and (tool!="concept-find" or len(set(a[0].casefold().split()))<=5)
    elif tool=="graph-path":
        valid=len(a)==2 and parts_valid(a) and a[0]!=a[1]
    elif tool=="task-priority":
        valid=len(a)==2 and task_id(a[0]) is not None and a[1] in {"1","2","3","4","5"}
    elif tool=="task-depend":
        valid=len(a)==2 and all(task_id(x) is not None for x in a) and task_id(a[0])!=task_id(a[1])
    elif tool=="episode-add":
        valid=len(a)==2 and len(a[1])<=1024
        if valid:
            parse_due(a[0])
    elif tool=="observe":
        valid=len(a)==3 and parts_valid(a[:1]) and task_id(a[1]) is not None and 1<=int(a[1])<=31536000 and len(a[2])<=512
    elif tool in {"goals","prefs"}:
        valid = len(a)==0
    elif tool in {"goal-show","goal-done","goal-reopen","pref-get","links"}:
        valid = len(a)==1 and parts_valid(a)
    elif tool == "goal-add":
        valid = len(a)==3 and parts_valid(a[:1]) and (a[1]=="-" or parts_valid(a[1:2])) and len(a[2])<=512
    elif tool == "pref-set":
        valid = len(a)==2 and parts_valid(a[:1]) and len(a[1])<=512
    elif tool == "link-add":
        valid = len(a)==3 and parts_valid(a) and a[0]!=a[2]
    elif tool == "reason":
        valid = len(a)==2 and parts_valid(a) and a[0]!=a[1]
    elif tool in {"status", "time", "tasks", "due", "reminders", "health", "stats", "resources"}:
        valid = len(a) == 0
    elif tool in {"recall", "tag-find"}:
        valid = len(a) == 1 and valid_key(a[0])
    elif tool == "search":
        valid = len(a) == 1 and len(a[0]) <= 256
    elif tool == "remember":
        valid = len(a) == 2 and valid_key(a[0])
    elif tool == "tag-add":
        valid = len(a) == 2 and all(valid_key(x) for x in a)
    elif tool == "task-add":
        valid = len(a) == 1 and len(a[0]) <= 512
    elif tool in {"task-done", "task-reopen"}:
        valid = len(a) == 1 and task_id(a[0]) is not None
    elif tool == "task-edit":
        valid = len(a) == 2 and task_id(a[0]) is not None and len(a[1]) <= 512
    elif tool == "remind":
        valid = len(a) == 2 and len(a[1]) <= 512
        if valid:
            parse_due(a[0])
    elif tool == "remind-every":
        valid = len(a) == 3 and task_id(a[1]) is not None and 60 <= int(a[1]) <= 31536000 and len(a[2]) <= 512
        if valid:
            parse_due(a[0])
    else:
        valid = False
    command = " ".join((tool, *a))
    if not valid or len(command) > 4096:
        raise ValueError("Invalid tool arguments")
    return command


def digest_plan(intent, steps):
    payload = {"protocol": 1, "intent": intent,
               "steps": [{"tool": s.tool, "args": s.args} for s in steps]}
    return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=True,
                                    separators=(",", ":")).encode("ascii")).hexdigest()


class CognitiveEngine:
    def __init__(self, core, planner=None):
        self.core = core
        if planner is None:
            from .planning import Orchestrator
            planner = Orchestrator()
        self.planner = planner

    def available_tools(self):
        if "cognitive" in self.core.policy.denied:
            return ()
        return tuple(name for name in sorted(READ_TOOLS | WRITE_TOOLS)
                     if self.core.allowed(name) and (name not in WRITE_TOOLS or "workflow" not in self.core.policy.denied))

    def _validate(self, intent, steps):
        if not clean(intent, 64) or type(steps) is not tuple or not 1 <= len(steps) <= MAX_STEPS:
            raise ValueError("Invalid plan")
        commands = tuple(validate_step(s) for s in steps)
        write = any(s.tool in WRITE_TOOLS for s in steps)
        if write and any(s.tool not in WORKFLOW_ACTIONS for s in steps):
            raise ValueError("Mixed read/write plans are not supported")
        if "cognitive" in self.core.policy.denied or any(not self.core.allowed(s.tool) for s in steps):
            raise PermissionError("Plan denied by local policy")
        if write and "workflow" in self.core.policy.denied:
            raise PermissionError("Workflow denied")
        return commands, write

    def prepare(self, text):
        if "cognitive" in self.core.policy.denied:
            return Outcome(False, "permission_denied", "Cognitive mode denied.")
        if not clean(text, MAX_INPUT):
            return Outcome(False, "invalid", "Use a single, bounded, non-empty request.")
        try:
            proposal = self.planner.propose(text)
        except Exception:
            return Outcome(False, "planner_error", "Planner failed; nothing executed.")
        if proposal is None:
            return Outcome(False, "clarify", "I could not identify a supported intent. Try: show tasks, add task TITLE, احفظ KEY = VALUE, or ملخص اليوم.")
        try:
            if type(proposal) is not Proposal:
                raise ValueError("Invalid proposal")
            _, write = self._validate(proposal.intent, proposal.steps)
            plan = Plan(proposal.intent, proposal.steps, write, digest_plan(proposal.intent, proposal.steps))
        except PermissionError:
            return Outcome(False, "permission_denied", "Plan denied by local policy.")
        except (ValueError, OverflowError, TypeError):
            return Outcome(False, "invalid_plan", "Invalid or unsupported plan; nothing executed.")
        return Outcome(True, "planned", "Plan prepared; no actions executed.", plan)

    def validate_write_plan(self, plan):
        """Bind rehearsal and staging to the same policy-checked commands."""
        if type(plan) is not Plan:
            raise ValueError("Invalid plan")
        commands,write=self._validate(plan.intent,plan.steps)
        if not write or plan.requires_approval is not True or plan.fingerprint!=digest_plan(plan.intent,plan.steps):
            raise ValueError("Expected an unchanged write plan")
        return commands

    def simulate(self, plan):
        try:
            commands=self.validate_write_plan(plan)
        except PermissionError:
            return Outcome(False,"permission_denied","Plan denied by local policy.")
        except (ValueError,OverflowError,TypeError):
            return Outcome(False,"invalid_plan","Only unchanged write plans may be simulated.")
        result=self.core.simulate_workflow(commands)
        return Outcome(result.ok,result.code,result.text,plan,(result,))

    def execute(self, plan, *, approval=None, request_id=None):
        try:
            if type(plan) is not Plan:
                raise ValueError("Invalid plan")
            commands, write = self._validate(plan.intent, plan.steps)
            fingerprint = digest_plan(plan.intent, plan.steps)
            if plan.fingerprint != fingerprint or plan.requires_approval is not write:
                raise ValueError("Plan changed")
        except PermissionError:
            return Outcome(False, "permission_denied", "Plan denied by local policy.")
        except (ValueError, OverflowError, TypeError):
            return Outcome(False, "invalid_plan", "Invalid or changed plan; nothing executed.")
        if write:
            # A fingerprint is a local confirmation binding, not authentication.
            if not isinstance(approval, str) or not approval.isascii() or not hmac.compare_digest(approval, fingerprint):
                return Outcome(False, "approval_required", "Review the exact plan and approve its fingerprint.", plan)
            if not isinstance(request_id, str) or not REQUEST_ID.fullmatch(request_id):
                return Outcome(False, "request_id_required", "A unique request ID is required for a write plan.", plan)
            result = self.core.execute_workflow(commands, request_id)
            return Outcome(result.ok, result.code, result.text, plan, (result,))
        if approval is not None or request_id is not None:
            return Outcome(False, "invalid", "Read-only plans do not accept approval or request IDs.", plan)
        results = []
        for command in commands:
            result = self.core.execute(command)
            results.append(result)
            if not result.ok:
                # Read results are not asserted to be an atomic snapshot.
                return Outcome(False, "step_failed", f"Read step {len(results)} failed: {result.code}.", plan, tuple(results))
        return Outcome(True, "ok", "\n\n".join(f"[{s.tool}]\n{r.text}" for s,r in zip(plan.steps,results,strict=True)), plan, tuple(results))


def describe(plan):
    lines = [f"Intent: {plan.intent}", f"Approval required: {'yes' if plan.requires_approval else 'no'}"]
    lines.extend(f"{i}. {step.tool} {json.dumps(step.args, ensure_ascii=False)}" for i,step in enumerate(plan.steps,1))
    lines.append(f"Fingerprint: {plan.fingerprint}")
    return "\n".join(lines)
