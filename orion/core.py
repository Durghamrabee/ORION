"""Allowlisted deterministic command engine; transport-independent."""
import sqlite3
import time
import unicodedata
from dataclasses import dataclass
from datetime import datetime
from types import MappingProxyType
from typing import FrozenSet

from . import __version__
from .memory import PAGE_LIMIT, SCHEMA_VERSION
from .events import Event, EventBus
from .plugins import PluginManager
from .policy import Policy
from .workflow import WORKFLOW_ACTIONS, AbortWorkflow, validate as validate_workflow
from .diagnostics import resources
from .vault import VaultError
from .contracts import Result, failure, task_id, valid_key, page, offset_for
from .strategy import StrategyCommands
from .executive import ExecutiveCommands
from .autonomy import AutonomyCommands
from .registry import RegistryCommands
from .runtime import RuntimeCommands
from .system_commands import SystemCommands
from .system import SYSTEM_COMMANDS
from .scheduler import now_utc, parse_due, utc_stamp, reminder_line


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
    "list": Command("read", "list [PAGE]", "_list"),
    "search": Command("read", "search QUERY", "_search"),
    "forget": Command("delete", "forget KEY --confirm", "_forget"),
    "task-add": Command("write", "task-add TITLE", "_task_add"),
    "tasks": Command("read", "tasks [open|done|all] [PAGE]", "_tasks"),
    "task-done": Command("write", "task-done ID", "_task_done"),
    "task-delete": Command("delete", "task-delete ID --confirm", "_task_delete"),
    "plugins": Command("read", "plugins", "_plugins"),
    "health": Command("read", "health", "_health"),
    "remind": Command("write", "remind ISO8601 TITLE", "_remind"),
    "reminders": Command("read", "reminders [PAGE]", "_reminders"),
    "due": Command("read", "due [PAGE]", "_due"),
    "reminder-ack": Command("write", "reminder-ack ID", "_reminder_ack"),
    "reminder-delete": Command("delete", "reminder-delete ID --confirm", "_reminder_delete"),
    "remind-every": Command("write", "remind-every ISO8601 SECONDS TITLE", "_remind_every"),
    "search-page": Command("read", "search-page PAGE QUERY", "_search_page"),
    "task-edit": Command("write", "task-edit ID TITLE", "_task_edit"),
    "task-reopen": Command("write", "task-reopen ID", "_task_reopen"),
    "audit": Command("read", "audit [COUNT]", "_audit"),
    "stats": Command("read", "stats", "_stats"),
    "tag-add": Command("write", "tag-add KEY TAG", "_tag_add"),
    "tag-remove": Command("write", "tag-remove KEY TAG", "_tag_remove"),
    "tag-find": Command("read", "tag-find TAG [PAGE]", "_tag_find"),
    "resources": Command("read", "resources", "_resources"),
    "diagnose": Command("read", "diagnose", "_diagnose"),
    "vault-put": Command("write", "vault-put NAME VALUE", "_vault_put"),
    "vault-get": Command("read", "vault-get NAME", "_vault_get"),
    "vault-delete": Command("delete", "vault-delete NAME --confirm", "_vault_delete"),
    "goal-add": Command("write", "goal-add KEY PARENT_OR_- TITLE", "_goal_add"),
    "goals": Command("read", "goals [PAGE]", "_goals"),
    "goal-show": Command("read", "goal-show KEY", "_goal_show"),
    "goal-done": Command("write", "goal-done KEY", "_goal_done"),
    "goal-reopen": Command("write", "goal-reopen KEY", "_goal_reopen"),
    "pref-set": Command("write", "pref-set KEY VALUE", "_pref_set"),
    "pref-get": Command("read", "pref-get KEY", "_pref_get"),
    "prefs": Command("read", "prefs [PAGE]", "_prefs"),
    "pref-delete": Command("delete", "pref-delete KEY --confirm", "_pref_delete"),
    "link-add": Command("write", "link-add SOURCE RELATION TARGET", "_link_add"),
    "link-remove": Command("delete", "link-remove SOURCE RELATION TARGET --confirm", "_link_remove"),
    "links": Command("read", "links KEY [PAGE]", "_links"),
    "reason": Command("read", "reason SOURCE TARGET", "_reason"),
    "task-priority": Command("write","task-priority ID 1-5","_task_priority"),
    "task-depend": Command("write","task-depend TASK PREREQUISITE","_task_depend"),
    "task-undepend": Command("delete","task-undepend TASK PREREQUISITE --confirm","_task_undepend"),
    "task-deps": Command("read","task-deps ID [PAGE]","_task_deps"),
    "next-tasks": Command("read","next-tasks [PAGE]","_next_tasks"),
    "episode-add": Command("write","episode-add ISO8601 TEXT","_episode_add"),
    "episodes": Command("read","episodes [PAGE]","_episodes"),
    "episode-find": Command("read","episode-find QUERY","_episode_find"),
    "episode-delete": Command("delete","episode-delete ID --confirm","_episode_delete"),
    "concept-find": Command("read","concept-find TERMS","_concept_find"),
    "graph-path": Command("read","graph-path SOURCE TARGET","_graph_path"),
    "observe": Command("write","observe KEY TTL_SECONDS VALUE","_observe"),
    "world": Command("read","world [PAGE]","_world"),
    "world-forget": Command("delete","world-forget KEY --confirm","_world_forget"),
    "attention": Command("read","attention","_attention"),
    "queue-add": Command("write","queue-add PRIORITY REQUEST_ID JSON_ARRAY","_queue_add"),
    "queue-list": Command("read","queue-list [PAGE]","_queue_list"),
    "queue-review": Command("read","queue-review ID","_queue_review"),
    "queue-approve": Command("write","queue-approve ID FINGERPRINT","_queue_approve"),
    "queue-cancel": Command("write","queue-cancel ID --confirm","_queue_cancel"),
    "queue-status": Command("read","queue-status","_queue_status"),
    "queue-stop": Command("write","queue-stop","_queue_stop"),
    "queue-resume": Command("write","queue-resume --confirm","_queue_resume"),
    "queue-run": Command("write","queue-run","_queue_run"),
    "queue-schedule": Command("write","queue-schedule PRIORITY REQUEST_ID START END JSON_ARRAY","_queue_schedule"),
    "queue-retry": Command("write","queue-retry FAILED_ID NEW_REQUEST_ID","_queue_retry"),
    "service-set": Command("write","service-set NAME on|off","_service_set"),
    "runtime-status": Command("read","runtime-status","_runtime_status"),
    "runtime-recover": Command("write","runtime-recover --confirm","_runtime_recover"),
    "telemetry": Command("read","telemetry","_telemetry"),
    "device-add": Command("write","device-add NAME CAP1,CAP2 LABEL","_device_add"),
    "devices": Command("read","devices [PAGE]","_devices"),
    "device-show": Command("read","device-show NAME","_device_show"),
    "device-remove": Command("delete","device-remove NAME --confirm","_device_remove"),
    "tool-register": Command("write","tool-register NAME READ_TARGET","_tool_register"),
    "tools-local": Command("read","tools-local","_tools_local"),
    "tool-call": Command("read","tool-call NAME","_tool_call"),
    "tool-remove": Command("delete","tool-remove NAME --confirm","_tool_remove"),
    "system-info": Command("read","system-info","_system_info"),
    "hardware-info": Command("read","hardware-info","_hardware_info"),
    "system-metrics": Command("read","system-metrics","_system_metrics"),
    "network-status": Command("read","network-status","_network_status"),
    "applications": Command("read","applications","_applications"),
    "app-check": Command("read","app-check NAME","_app_check"),
    "files": Command("read","files [PAGE]","_files"),
    "file-info": Command("read","file-info NAME","_file_info"),
    "file-read": Command("read","file-read NAME","_file_read"),
    "notifications": Command("read","notifications","_notifications"),
    "hardware-check": Command("read","hardware-check NAME","_hardware_check"),
})
DEFAULT_PERMISSIONS = frozenset({"read", "write", "delete"})
ALIASES = MappingProxyType({
    "مساعدة": "help", "الحالة": "status", "الوقت": "time",
    "تذكر": "remember", "استرجع": "recall", "الذاكرة": "list",
    "احذف": "forget", "ابحث": "search", "مهمة": "task-add",
    "المهام": "tasks", "انجز": "task-done", "احذف-مهمة": "task-delete",
    "صحة": "health", "الاضافات": "plugins", "ذكرني": "remind",
    "التذكيرات": "reminders", "مستحق": "due", "تم-التذكير": "reminder-ack",
    "احذف-تذكير": "reminder-delete", "كرر-تذكير": "remind-every",
    "صفحة-بحث": "search-page", "عدل-مهمة": "task-edit", "افتح-مهمة": "task-reopen",
    "السجل": "audit", "احصاء": "stats", "وسم": "tag-add",
    "احذف-وسم": "tag-remove", "بحث-وسم": "tag-find",
    "الموارد": "resources", "تشخيص": "diagnose",
    "خزن-مشفر": "vault-put", "استرجع-مشفر": "vault-get", "احذف-مشفر": "vault-delete",
    "هدف": "goal-add", "الاهداف": "goals", "عرض-هدف": "goal-show",
    "انجز-هدف": "goal-done", "افتح-هدف": "goal-reopen",
    "تفضيل": "pref-set", "عرض-تفضيل": "pref-get", "التفضيلات": "prefs", "احذف-تفضيل": "pref-delete",
    "اربط": "link-add", "احذف-رابط": "link-remove", "العلاقات": "links", "استدل": "reason",
    "اولوية": "task-priority", "اعتماد": "task-depend", "احذف-اعتماد": "task-undepend",
    "الاعتماديات": "task-deps", "التالي": "next-tasks", "حدث": "episode-add", "الاحداث": "episodes",
    "بحث-حدث": "episode-find", "احذف-حدث": "episode-delete", "مفاهيم": "concept-find",
    "مسار": "graph-path", "رصد": "observe", "الحالات": "world", "احذف-رصد": "world-forget", "تنبيهات": "attention",
    "طابور": "queue-list", "حالة-الطابور": "queue-status", "اوقف-الطابور": "queue-stop",
    "شغل-الطابور": "queue-resume", "نفذ-الطابور": "queue-run",
    "جدول-عملية": "queue-schedule", "اعد-عملية": "queue-retry",
    "خدمة": "service-set", "حالة-التشغيل": "runtime-status", "قياسات": "telemetry",
    "جهاز": "device-add", "الاجهزة": "devices", "عرض-جهاز": "device-show", "ادوات-محلية": "tools-local",
    "معلومات-النظام":"system-info", "مكونات":"hardware-info", "استهلاك":"system-metrics",
    "الشبكة":"network-status", "التطبيقات":"applications", "الملفات":"files",
    "اقرأ-ملف":"file-read", "اشعارات":"notifications", "فحص-جهاز":"hardware-check",
})




class Core(StrategyCommands, ExecutiveCommands, AutonomyCommands, RegistryCommands, RuntimeCommands, SystemCommands):
    def __init__(self, memory, permissions: FrozenSet[str] = DEFAULT_PERMISSIONS, *, plugins=None, events=None, clock=now_utc, denied=(), vault=None, system_enabled=False, workspace=None):
        self.memory = memory
        self.plugins = PluginManager(plugins)
        self.events = events if events is not None else EventBus()
        self.clock = clock
        self.policy = Policy(frozenset(permissions), frozenset(denied))
        if not self.policy.denied <= COMMANDS.keys() | {"workflow", "context-set", "context-read", "cognitive", "runtime", "system", "desktop", "voice", "vision"}:
            raise ValueError("Unknown denied command")
        self.permissions = self.policy.permissions
        self.vault = vault
        self.system_enabled = system_enabled is True
        self.workspace = workspace if self.system_enabled else None
        self.started = time.monotonic()

    def restricted(self, policy):
        restricted = self.policy.restrict(policy.permissions, policy.denied)
        child=Core(self.memory, restricted.permissions, plugins=self.plugins.enabled,
                    events=self.events, clock=self.clock, denied=restricted.denied, vault=self.vault,
                    system_enabled=self.system_enabled, workspace=self.workspace)
        child.started=self.started
        return child

    def allowed(self, name):
        command = COMMANDS.get(name)
        return bool(command and self.plugins.allows(name) and self.policy.allows(name, command.permission)
                    and (name not in SYSTEM_COMMANDS or (self.system_enabled and self.policy.allows("system","read"))))

    def execute_workflow(self, commands, request_id=None):
        """Commit all steps and optional receipt together, or none."""
        if not isinstance(commands, (list, tuple)):
            return failure("Invalid workflow or request ID.")
        commands = tuple(commands)
        try:
            digest = validate_workflow(commands, request_id)
        except ValueError:
            return failure("Invalid workflow or request ID.")
        if "workflow" in self.policy.denied:
            return failure("Permission denied.", "permission_denied")
        # Re-check policy before any cached receipt lookup; no read or delete steps.
        for raw in commands:
            parts = raw.strip().split(maxsplit=1)
            name = ALIASES.get(parts[0].casefold(), parts[0].casefold()) if parts else ""
            if name not in WORKFLOW_ACTIONS or not self.allowed(name):
                return failure("Workflow action denied.", "permission_denied")
        try:
            with self.memory.transaction() as store:
                prior = store.receipt(request_id) if request_id is not None else None
                if prior is not None:
                    if prior[0] != digest:
                        return failure("Request ID already used for different input.", "conflict")
                    return Result(True, f"Workflow already committed: {prior[1]} steps.", "replayed")
                for index, raw in enumerate(commands, 1):
                    action, result = self._dispatch(store, raw)
                    if not result.ok:
                        raise AbortWorkflow(index, result.code)
                    store.audit(action, "ok")
                if request_id is not None:
                    store.save_receipt(request_id, digest, len(commands))
                store.audit("workflow", "ok")
        except AbortWorkflow as exc:
            return failure(f"Workflow rolled back at step {exc.index}: {exc.code}.", "workflow_failed")
        except (OSError, sqlite3.Error):
            return failure("Local storage error; workflow not committed.", "storage_error")
        self.events.publish(Event("workflow", "ok", "ok"))
        return Result(True, f"Workflow committed: {len(commands)} steps.")

    def simulate_workflow(self, commands):
        """Run only transactional built-in mutations and force rollback, even on success."""
        from .simulation import simulate
        return simulate(self, commands)

    def execute(self, raw):
        try:
            with self.memory.transaction() as store:
                action, result = self._dispatch(store, raw)
                store.audit(action, "ok" if result.ok else "rejected")
        except (OSError, sqlite3.Error):
            return failure("Local storage error; operation not committed.", "storage_error")
        # Publish only after the transaction has committed, without raw input or values.
        self.events.publish(Event(action, "ok" if result.ok else "rejected", result.code))
        return result

    def poll_due(self):
        """Read due reminders for a trusted foreground watcher without audit churn."""
        if not self.plugins.allows("due"):
            return failure("Plugin disabled.", "plugin_disabled")
        if not self.policy.allows("due", "read"):
            return failure("Permission denied.", "permission_denied")
        try:
            with self.memory.read_transaction() as store:
                return self._due(store, "", COMMANDS["due"].usage)
        except (OSError, sqlite3.Error):
            return failure("Local storage error; reminder poll failed.", "storage_error")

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
        if not self.plugins.allows(name):
            return name, failure("Plugin disabled.", "plugin_disabled")
        if name in SYSTEM_COMMANDS and (not self.system_enabled or not self.policy.allows("system","read")):
            return name, failure("System integration disabled or denied.","permission_denied")
        if not self.policy.allows(name, command.permission):
            return name, failure("Permission denied.", "permission_denied")
        return name, getattr(self, command.handler)(store, arg, command.usage)

    def _help(self, store, arg, usage):
        if arg:
            return failure(usage)
        return Result(True, "\n".join(c.usage for name,c in COMMANDS.items() if self.allowed(name)))

    def _status(self, store, arg, usage):
        return failure(usage) if arg else Result(True, f"ORION {__version__} | local | online")

    def _time(self, store, arg, usage):
        return failure(usage) if arg else Result(True, datetime.now().astimezone().isoformat(timespec="seconds"))

    def _list(self, store, arg, usage):
        offset = offset_for(arg)
        return failure(usage) if offset is None else Result(True, page(store.keys(offset=offset)))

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
        parts = arg.casefold().split()
        state = parts[0] if parts else "open"
        offset = offset_for(parts[1] if len(parts) == 2 else "")
        if len(parts) > 2 or state not in {"open", "done", "all"} or offset is None:
            return failure(usage)
        return Result(True, page(f"#{i} [{'done' if done else 'open'}] {title}" for i, title, done in store.tasks(state, offset)))

    def _task_done(self, store, arg, usage):
        i = task_id(arg)
        if i is None:
            return failure(usage)
        if store.db.execute("SELECT 1 FROM task_dependencies d JOIN tasks t ON t.id=d.prerequisite WHERE d.task=? AND t.done=0 LIMIT 1",(i,)).fetchone():
            return failure("Complete prerequisites first.","blocked")
        return Result(True, "Task completed.") if store.task_done(i) else failure("Open task not found.", "not_found")

    def _task_delete(self, store, arg, usage):
        pair = arg.split()
        if len(pair) != 2 or pair[1] != "--confirm" or task_id(pair[0]) is None:
            return failure(usage)
        i=task_id(pair[0])
        if store.db.execute("SELECT 1 FROM task_dependencies WHERE prerequisite=? LIMIT 1",(i,)).fetchone():
            return failure("Remove dependent links before deleting a prerequisite.","blocked")
        return Result(True, "Task deleted.") if store.task_delete(i) else failure("Not found.", "not_found")

    def _plugins(self, store, arg, usage):
        return failure(usage) if arg else Result(True, "\n".join(self.plugins.names()) or "(empty)")

    def _health(self, store, arg, usage):
        if arg:
            return failure(usage)
        if not store.health():
            return failure("Database integrity check failed.", "unhealthy")
        return Result(True, f"database=ok schema={SCHEMA_VERSION} event_failures={self.events.failures}")

    def _remind(self, store, arg, usage):
        pair = arg.split(maxsplit=1)
        if len(pair) != 2 or len(pair[1]) > 512:
            return failure(usage)
        try:
            due = parse_due(pair[0])
        except (ValueError, OverflowError):
            return failure("Use ISO8601 with timezone offset, e.g. 2027-01-01T09:00:00+03:00.")
        return Result(True, f"Reminder #{store.reminder_add(due, pair[1])} created.")

    def _reminders(self, store, arg, usage):
        offset = offset_for(arg)
        return failure(usage) if offset is None else Result(True, page(reminder_line(r) for r in store.reminders(offset=offset)))

    def _due(self, store, arg, usage):
        offset = offset_for(arg)
        return failure(usage) if offset is None else Result(True, page(reminder_line(r) for r in store.reminders(utc_stamp(self.clock()), offset)))

    def _reminder_ack(self, store, arg, usage):
        i = task_id(arg)
        if i is None:
            return failure(usage)
        return Result(True, "Reminder acknowledged.") if store.reminder_ack(i, utc_stamp(self.clock())) else failure("Due reminder not found.", "not_found")

    def _reminder_delete(self, store, arg, usage):
        pair = arg.split()
        if len(pair) != 2 or pair[1] != "--confirm" or task_id(pair[0]) is None:
            return failure(usage)
        return Result(True, "Reminder deleted.") if store.reminder_delete(task_id(pair[0])) else failure("Not found.", "not_found")

    def _remind_every(self, store, arg, usage):
        parts = arg.split(maxsplit=2)
        if len(parts) != 3 or len(parts[2]) > 512:
            return failure(usage)
        interval = task_id(parts[1])
        if interval is None or not 60 <= interval <= 31536000:
            return failure("Interval must be 60–31536000 seconds.")
        try:
            due = parse_due(parts[0])
        except (ValueError, OverflowError):
            return failure("Use ISO8601 with timezone offset.")
        return Result(True, f"Reminder #{store.reminder_add(due, parts[2], interval)} created.")

    def _search_page(self, store, arg, usage):
        parts = arg.split(maxsplit=1)
        if len(parts) != 2 or len(parts[1]) > 256:
            return failure(usage)
        offset = offset_for(parts[0])
        return failure(usage) if offset is None else Result(True, page(store.search(parts[1], offset=offset)))

    def _task_edit(self, store, arg, usage):
        parts = arg.split(maxsplit=1)
        if len(parts) != 2 or task_id(parts[0]) is None or len(parts[1]) > 512:
            return failure(usage)
        return Result(True, "Task updated.") if store.task_edit(task_id(parts[0]), parts[1]) else failure("Not found.", "not_found")

    def _task_reopen(self, store, arg, usage):
        i = task_id(arg)
        if i is None:
            return failure(usage)
        if store.db.execute("SELECT 1 FROM task_dependencies d JOIN tasks t ON t.id=d.task WHERE d.prerequisite=? AND t.done=1 LIMIT 1",(i,)).fetchone():
            return failure("Reopen completed dependent tasks first.","blocked")
        return Result(True, "Task reopened.") if store.task_reopen(i) else failure("Completed task not found.", "not_found")

    def _audit(self, store, arg, usage):
        count = task_id(arg) if arg else 20
        if count is None or not 1 <= count <= 100:
            return failure(usage)
        return Result(True, "\n".join(f"#{i} {at} UTC {action} {outcome}" for i,at,action,outcome in store.audit_entries(count)) or "(empty)")

    def _stats(self, store, arg, usage):
        if arg:
            return failure(usage)
        values = store.stats()
        if not self.plugins.allows("reminders"):
            values.pop("pending_reminders")
        return Result(True, "\n".join(f"{key}={value}" for key,value in values.items()))

    def _tag_add(self, store, arg, usage):
        parts = arg.split()
        if len(parts) != 2 or not valid_key(parts[0]) or not valid_key(parts[1]):
            return failure(usage)
        return Result(True, "Tag saved.") if store.tag_add(parts[0],parts[1].casefold()) else failure("Note not found.", "not_found")

    def _tag_remove(self, store, arg, usage):
        parts = arg.split()
        if len(parts) != 2 or not all(valid_key(x) for x in parts):
            return failure(usage)
        return Result(True, "Tag removed.") if store.tag_remove(parts[0],parts[1].casefold()) else failure("Tag not found.", "not_found")

    def _tag_find(self, store, arg, usage):
        parts = arg.split()
        if not 1 <= len(parts) <= 2 or not valid_key(parts[0]):
            return failure(usage)
        offset = offset_for(parts[1] if len(parts) == 2 else "")
        return failure(usage) if offset is None else Result(True, page(store.tag_find(parts[0].casefold(),offset)))

    def _resources(self, store, arg, usage):
        if arg:
            return failure(usage)
        try:
            values = resources(self.memory.path)
        except OSError:
            return failure("Resource check failed.", "unhealthy")
        return Result(True, "\n".join(f"{k}={v}" for k,v in values.items()))

    def _diagnose(self, store, arg, usage):
        if arg:
            return failure(usage)
        registry_ok = all(callable(getattr(self,c.handler,None)) for c in COMMANDS.values())
        db_ok = store.health()
        healthy = registry_ok and db_ok
        return Result(healthy, f"registry={'ok' if registry_ok else 'failed'} database={'ok' if db_ok else 'failed'} schema={SCHEMA_VERSION} uptime_seconds={int(time.monotonic()-self.started)} event_failures={self.events.failures}", "ok" if healthy else "unhealthy")

    def _vault_put(self, store, arg, usage):
        if self.vault is None:
            return failure("Vault not configured.", "vault_unavailable")
        parts = arg.split(maxsplit=1)
        if len(parts) != 2 or not valid_key(parts[0]):
            return failure(usage)
        # Refuse replacing a record that cannot be decrypted with this key.
        try:
            previous = store.vault_get(parts[0])
            if previous is not None:
                self.vault.unseal(parts[0],previous)
            store.vault_put(parts[0],self.vault.seal(*parts))
        except VaultError:
            return failure("Vault key or record invalid.", "vault_error")
        return Result(True, "Encrypted note saved.")

    def _vault_get(self, store, arg, usage):
        if self.vault is None:
            return failure("Vault not configured.", "vault_unavailable")
        if not valid_key(arg):
            return failure(usage)
        token = store.vault_get(arg)
        if token is None:
            return failure("Not found.", "not_found")
        try:
            return Result(True,self.vault.unseal(arg,token))
        except VaultError:
            return failure("Vault key or record invalid.", "vault_error")

    def _vault_delete(self, store, arg, usage):
        if self.vault is None:
            return failure("Vault not configured.", "vault_unavailable")
        parts = arg.split()
        if len(parts) != 2 or parts[1] != "--confirm" or not valid_key(parts[0]):
            return failure(usage)
        token = store.vault_get(parts[0])
        if token is None:
            return failure("Not found.", "not_found")
        try:
            self.vault.unseal(parts[0],token)
        except VaultError:
            return failure("Vault key or record invalid.", "vault_error")
        store.vault_delete(parts[0])
        return Result(True, "Encrypted note deleted.")
