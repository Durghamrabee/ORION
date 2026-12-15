"""Local CLI; single-command JSON mode for future adapters."""
import argparse
import os
from .storage import key_from_file
import getpass
import warnings
import json
import secrets
import sys
from .adapter import dispatch, MAX_REQUEST
import sqlite3
import time
import unicodedata
from dataclasses import asdict
from pathlib import Path

from . import __version__
from .core import Core
from .memory import Memory
from .config import Settings
from .backup import snapshot
from .vault import Vault
from .sessions import SessionManager
from .cognition import CognitiveEngine, describe
from .planning import Orchestrator
from .gateway import ModelPlanner
from .reflection import reflect
from .runtime import run as run_runtime
from .workspace import Workspace


def printable(text):
    # Old databases may contain control characters: never emit terminal escapes.
    return "".join(c if c == "\n" or unicodedata.category(c) not in {"Cc", "Cs", "Cf", "Zl", "Zp"} else ascii(c)[1:-1] for c in text)


def main(argv=None):
    parser = argparse.ArgumentParser(description="ORION personal assistant")
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--db", type=Path, default=os.environ.get("ORION_DB") or Path.home() / ".orion" / "memory.sqlite3")
    parser.add_argument("--read-only", action="store_true", help="Deny user data writes; audit still writes.")
    parser.add_argument("--system",action="store_true",help="Opt in to local read-only system inspection")
    parser.add_argument("--workspace",type=Path,help="Explicit absolute directory for read-only text files; requires --system")
    parser.add_argument("--config", type=Path, default=os.environ.get("ORION_CONFIG"), help="Trusted local JSON configuration")
    parser.add_argument("--db-key-file", type=Path, default=os.environ.get("ORION_DB_KEY_FILE"))
    parser.add_argument("--daily-backups", type=Path, default=os.environ.get("ORION_DAILY_BACKUPS"))
    parser.add_argument("--vault-key-file", type=Path, help="Optional local encryption key file")
    parser.add_argument("--request-id", help="Idempotency key for --workflow or approved --ask")
    parser.add_argument("--approve", help="Exact plan fingerprint for --ask")
    parser.add_argument("--dry-run",action="store_true",help="Simulate a write --ask or --workflow without committing")
    parser.add_argument("--provider",choices=("rules","ollama","openai"),default="rules",help="Opt-in model fallback; OpenAI sends unmatched requests to cloud")
    parser.add_argument("--model",help="Explicit model name for selected provider")
    parser.add_argument("--accept-mobile-tasks", action="store_true", help="Allow paired phone to append tasks during --mobile")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--mobile",metavar="LAN_IP",help="Start a 15-minute read-only paired TLS companion")
    modes.add_argument("--gui",action="store_true",help="Open the local ORION desktop interface")
    modes.add_argument("--ask", help="Plan a bilingual request; preview only unless --approve is supplied for writes")
    modes.add_argument("--workflow", type=Path, help="Execute a JSON array of commands atomically")
    modes.add_argument("--command", help="Execute one command and exit")
    modes.add_argument("--rpc", action="store_true", help="Read one bounded JSON request from stdin. Explicit model requests can contact local Ollama.")
    modes.add_argument("--runtime",action="store_true",help="Run bounded foreground built-in services")
    modes.add_argument("--queue-worker", action="store_true", help="Drain at most 20 approved local jobs, then exit")
    modes.add_argument("--watch", action="store_true", help="Poll due reminders while foreground process runs")
    modes.add_argument("--encrypt-to", type=Path, help="Create a new encrypted copy of --db using --db-key-file")
    modes.add_argument("--backup", type=Path, metavar="NEW_FILE", help="Snapshot current database")
    modes.add_argument("--recover-from", type=Path, metavar="BACKUP", help="Recover into a new --db file")
    parser.add_argument("--json", action="store_true", help="Structured output for --command, --workflow or --ask")
    parser.add_argument("--cycles",type=int,default=None,help="Runtime ticks (1–120)")
    parser.add_argument("--desktop",action="store_true",help="Enable confirmed Windows application launch in GUI")
    parser.add_argument("--voice",action="store_true",help="Enable local microphone and TTS in GUI")
    parser.add_argument("--vision",action="store_true",help="Enable one-shot local screen preview and OCR in GUI")
    parser.add_argument("--speech-model",type=Path,help="Extracted local Vosk model directory")
    args = parser.parse_args(argv)
    if (args.desktop or args.voice or args.vision or args.speech_model is not None) and not (args.gui or args.rpc):
        parser.error("Desktop, voice and vision options require --gui or --rpc")
    if args.accept_mobile_tasks and (not args.mobile or args.read_only):
        parser.error("--accept-mobile-tasks requires --mobile and write access")
    if args.speech_model is not None and not args.voice:
        parser.error("--speech-model requires --voice")
    if args.workspace is not None and not args.system:
        parser.error("--workspace requires --system")
    if args.cycles is not None and (not args.runtime or not 1<=args.cycles<=120):
        parser.error("--cycles requires --runtime and 1–120 ticks")
    if args.json and args.command is None and args.workflow is None and args.ask is None:
        parser.error("--json requires --command, --workflow or --ask")
    if args.request_id is not None and args.workflow is None and args.ask is None:
        parser.error("--request-id requires --workflow or --ask")
    if args.dry_run and (args.ask is None and args.workflow is None or args.approve is not None or args.request_id is not None):
        parser.error("--dry-run requires --ask or --workflow without approval/request ID")
    if args.approve is not None and args.ask is None:
        parser.error("--approve requires --ask")
    if args.provider != "rules" and (not args.model or any((args.command is not None,args.workflow is not None,args.watch,args.queue_worker,args.rpc,args.runtime,args.backup,args.recover_from,args.encrypt_to,args.mobile is not None))):
        parser.error("Model provider requires --model and --ask or interactive mode")
    if args.provider == "rules" and args.model is not None:
        parser.error("--model requires a model provider")
    try:
        settings = Settings.load(args.config)
        permissions = settings.permissions & {"read"} if args.read_only else settings.permissions
        key = key_from_file(args.db_key_file)
        if args.encrypt_to:
            if not {"read","write"} <= permissions or key is None:
                parser.error("--encrypt-to requires read/write and a separate --db-key-file")
            snapshot(args.db,args.encrypt_to,key=key,encrypt=True)
            print("Encrypted copy created. Keep the original until you verify the copy.")
            return 0
        if args.backup or args.recover_from:
            # Backup/recovery are operator-only CLI operations; respect local policy.
            if "read" not in permissions or (args.recover_from and "write" not in permissions):
                parser.exit(1, "Permission denied.\n")
            snapshot(args.db,args.backup,key=key) if args.backup else snapshot(args.recover_from,args.db,recovery=True,key=key)
            print("Snapshot saved." if args.backup else "Recovery saved to new database.")
            return 0
        if args.daily_backups and {"read","write"} <= permissions and args.db.expanduser().is_file() and args.db.expanduser().stat().st_size:
            from .backup import daily_backup
            daily_backup(args.db,args.daily_backups,key=key)
        memory = Memory(args.db,key=key)
        vault = Vault.from_file(args.vault_key_file) if args.vault_key_file else None
        workspace = Workspace(args.workspace) if args.workspace is not None else None
        core = Core(memory, permissions, plugins=settings.plugins, denied=settings.denied, vault=vault,
                    system_enabled=args.system, workspace=workspace)
    except (OSError, sqlite3.Error, ValueError):
        parser.exit(1, "Cannot initialize or copy local database/config. Check paths, permissions and schema.\n")
    try:
        planner = Orchestrator(ModelPlanner(args.provider,args.model,CognitiveEngine(core).available_tools())) if args.provider!="rules" else Orchestrator()
    except ValueError:
        parser.exit(1,"Invalid model configuration or missing API key.\n")
    if args.mobile is not None:
        from .mobile import serve
        try:
            print("Paired phone may ADD TASKS." if args.accept_mobile_tasks else "Read-only companion.")
            print("Keep the pairing line private. Ctrl+C stops.")
            serve(core, args.mobile, accept_tasks=args.accept_mobile_tasks)
        except KeyboardInterrupt:
            pass
        except (OSError,ImportError,ValueError):
            parser.exit(1,"Check mobile permission, local IPv4, port 47473 and cryptography.\n")
        return 0
    if args.gui:
        from .gui import run_gui
        from .interaction import Interaction
        return run_gui(core,planner,Interaction(core,desktop=args.desktop,voice=args.voice,vision=args.vision,speech_model=args.speech_model))
    if args.runtime:
        return run_runtime(core,cycles=args.cycles or 20,interval=min(settings.poll_seconds,30),
                           emit=lambda text:print(printable(text),flush=True))
    if args.rpc:
        from .interaction import Interaction
        result=dispatch(core,sys.stdin.buffer.read(MAX_REQUEST+1),interaction=Interaction(core,desktop=args.desktop,voice=args.voice,vision=args.vision,speech_model=args.speech_model))
        print(json.dumps(result,ensure_ascii=True))
        return 0 if result["ok"] else 1
    if args.ask is not None:
        engine = CognitiveEngine(core,planner)
        outcome = engine.prepare(args.ask)
        if outcome.ok:
            if args.dry_run:
                outcome=engine.simulate(outcome.plan)
            elif outcome.plan.requires_approval and args.approve is None and args.request_id is None:
                pass  # Preview; no mutation.
            else:
                outcome = engine.execute(outcome.plan, approval=args.approve, request_id=args.request_id)
        if args.json:
            print(json.dumps({**asdict(outcome),"review":asdict(reflect(outcome))}, ensure_ascii=True))
        else:
            print(printable(outcome.text))
            if outcome.code == "planned":
                print(printable(describe(outcome.plan)))
        return 0 if outcome.ok else 1
    if args.workflow is not None:
        try:
            with args.workflow.open("rb") as stream:
                raw = stream.read(131073)
            if len(raw) > 131072:
                raise ValueError("Workflow too large")
            commands=json.loads(raw.decode("utf-8"))
            result=core.simulate_workflow(commands) if args.dry_run else core.execute_workflow(commands,args.request_id)
        except (OSError, ValueError, RecursionError):
            parser.exit(1, "Invalid workflow file.\n")
        print(json.dumps(asdict(result), ensure_ascii=True) if args.json else printable(result.text))
        return 0 if result.ok else 1
    if args.queue_worker:
        # Explicit bounded foreground drain; never start a daemon or automatically resume.
        try:
            for _ in range(20):
                result=core.execute("queue-run")
                print(printable(result.text),flush=True)
                if result.code in {"idle","stopped"}:
                    return 0
                if not result.ok:
                    return 1
            print("Batch limit reached; invoke worker again for further approved jobs.")
            return 0
        except KeyboardInterrupt:
            return 0
    if args.watch:
        previous = None
        try:
            while True:
                result = core.poll_due()
                if not result.ok:
                    print(printable(result.text), flush=True)
                    return 1
                if result.text != previous and result.text != "(empty)":
                    print(printable(result.text), flush=True)
                previous = result.text
                time.sleep(settings.poll_seconds)
        except KeyboardInterrupt:
            return 0
    if args.command is not None:
        result = core.execute(args.command)
        print(json.dumps(asdict(result), ensure_ascii=True) if args.json else printable(result.text))
        return 0 if result.ok else 1
    sessions = SessionManager(core, ttl=86400)
    sid = sessions.open(permissions)
    print("ORION / Ω — type help or exit; ask REQUEST; context-set KEY VALUE / context-read")
    while True:
        try:
            raw = input("orion> ")
            if raw.strip().casefold() in {"exit", "quit", "خروج"}:
                sessions.close(sid)
                return 0
            parts = raw.strip().split(maxsplit=2)
            if parts and parts[0].casefold() in {"vault-put", "خزن-مشفر"} and len(parts) == 2:
                if not core.allowed("vault-put") or core.vault is None:
                    print("Vault unavailable or permission denied.")
                    continue
                # Fail closed if the terminal cannot disable echo.
                try:
                    with warnings.catch_warnings():
                        warnings.simplefilter("error", getpass.GetPassWarning)
                        value = getpass.getpass("Encrypted value: ")
                except getpass.GetPassWarning:
                    print("Cannot hide input; use a trusted interactive terminal.")
                    continue
                print(printable(sessions.execute(sid, "vault-put " + parts[1] + " " + value).text))
            elif parts and parts[0].casefold() in {"simulate","حاكي"}:
                request=raw.strip().split(maxsplit=1)
                if len(request)!=2:
                    print("simulate REQUEST")
                    continue
                outcome=sessions.prepare_request(sid,request[1],planner)
                if outcome.ok:
                    outcome=sessions.simulate_plan(sid,outcome.plan)
                print(printable(outcome.text))
            elif parts and parts[0].casefold()=="working-memory":
                if len(parts)!=1:
                    print("working-memory")
                else:
                    print(printable(json.dumps(sessions.working_memory(sid),ensure_ascii=False)))
            elif parts and parts[0].casefold() in {"ask", "اسأل"}:
                request = raw.strip().split(maxsplit=1)
                if len(request) != 2:
                    print("ask REQUEST")
                    continue
                outcome = sessions.prepare_request(sid, request[1],planner)
                if outcome.ok:
                    plan = outcome.plan
                    if plan.requires_approval:
                        print(printable(describe(plan)))
                        confirmation = input("Type YES to execute this exact plan: ")
                        if confirmation != "YES":
                            print("Cancelled; nothing executed.")
                            continue
                        outcome = sessions.execute_plan(sid, plan, approval=plan.fingerprint,
                                                        request_id=secrets.token_urlsafe(24))
                    else:
                        outcome = sessions.execute_plan(sid, plan)
                print(printable(outcome.text))
            elif parts and parts[0].casefold() == "context-set":
                if len(parts) != 3:
                    print("context-set KEY VALUE")
                else:
                    sessions.set_context(sid, parts[1], parts[2])
                    print("Context saved for this session.")
            elif parts and parts[0].casefold() == "context-read":
                if len(parts) != 1:
                    print("context-read")
                else:
                    print(printable(json.dumps(sessions.context(sid), ensure_ascii=False)))
            else:
                print(printable(sessions.execute(sid, raw).text))
        except (PermissionError, ValueError, KeyError):
            print("Session operation denied or invalid.")
        except (EOFError, KeyboardInterrupt):
            sessions.close(sid)
            print("\nGoodbye.")
            return 0


if __name__ == "__main__":
    raise SystemExit(main())
