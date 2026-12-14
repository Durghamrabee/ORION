"""Local CLI; single-command JSON mode for future adapters."""
import argparse
import json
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


def printable(text):
    # Old databases may contain control characters: never emit terminal escapes.
    return "".join(c if c == "\n" or unicodedata.category(c) not in {"Cc", "Cs"} else ascii(c)[1:-1] for c in text)


def main(argv=None):
    parser = argparse.ArgumentParser(description="ORION personal assistant")
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--db", type=Path, default=Path.home() / ".orion" / "memory.sqlite3")
    parser.add_argument("--read-only", action="store_true", help="Deny user data writes; audit still writes.")
    parser.add_argument("--config", type=Path, help="Trusted local JSON configuration")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--command", help="Execute one command and exit")
    modes.add_argument("--watch", action="store_true", help="Poll due reminders while foreground process runs")
    modes.add_argument("--backup", type=Path, metavar="NEW_FILE", help="Snapshot current database")
    modes.add_argument("--recover-from", type=Path, metavar="BACKUP", help="Recover into a new --db file")
    parser.add_argument("--json", action="store_true", help="Structured output (requires --command)")
    args = parser.parse_args(argv)
    if args.json and args.command is None:
        parser.error("--json requires --command")
    try:
        settings = Settings.load(args.config)
        permissions = settings.permissions & {"read"} if args.read_only else settings.permissions
        if args.backup or args.recover_from:
            # Backup/recovery are operator-only CLI operations; respect local policy.
            if "read" not in permissions or (args.recover_from and "write" not in permissions):
                parser.exit(1, "Permission denied.\n")
            snapshot(args.db, args.backup) if args.backup else snapshot(args.recover_from, args.db)
            print("Snapshot saved." if args.backup else "Recovery saved to new database.")
            return 0
        memory = Memory(args.db)
        core = Core(memory, permissions, plugins=settings.plugins)
    except (OSError, sqlite3.Error, ValueError):
        parser.exit(1, "Cannot initialize or copy local database/config. Check paths, permissions and schema.\n")
    if args.watch:
        previous = None
        try:
            while True:
                result = core.execute("due")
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
    print("ORION / Ω — type help or exit")
    while True:
        try:
            raw = input("orion> ")
            if raw.strip().casefold() in {"exit", "quit", "خروج"}:
                return 0
            print(printable(core.execute(raw).text))
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye.")
            return 0


if __name__ == "__main__":
    raise SystemExit(main())
