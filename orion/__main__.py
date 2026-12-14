"""Local CLI; single-command JSON mode for future adapters."""
import argparse
import json
import sqlite3
import unicodedata
from dataclasses import asdict
from pathlib import Path

from . import __version__
from .core import Core
from .memory import Memory


def printable(text):
    # Old databases may contain control characters: never emit terminal escapes.
    return "".join(c if c == "\n" or unicodedata.category(c) not in {"Cc", "Cs"} else ascii(c)[1:-1] for c in text)


def main(argv=None):
    parser = argparse.ArgumentParser(description="ORION personal assistant")
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--db", type=Path, default=Path.home() / ".orion" / "memory.sqlite3")
    parser.add_argument("--read-only", action="store_true", help="Deny user data writes; audit still writes.")
    parser.add_argument("--command", help="Execute one command and exit")
    parser.add_argument("--json", action="store_true", help="Structured output (requires --command)")
    args = parser.parse_args(argv)
    if args.json and args.command is None:
        parser.error("--json requires --command")
    try:
        memory = Memory(args.db)
        core = Core(memory, frozenset({"read"})) if args.read_only else Core(memory)
    except (OSError, sqlite3.Error):
        parser.exit(1, "Cannot initialize local database. Check storage or schema version.\n")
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
