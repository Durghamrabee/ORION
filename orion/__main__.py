"""Local CLI entry point."""
import argparse
import sqlite3
from pathlib import Path

from .core import Core
from .memory import Memory


def main():
    parser = argparse.ArgumentParser(description="ORION personal assistant")
    parser.add_argument("--db", type=Path, default=Path.home() / ".orion" / "memory.sqlite3")
    parser.add_argument("--read-only", action="store_true", help="Deny note writes and deletion; audit still writes.")
    args = parser.parse_args()
    try:
        memory = Memory(args.db)
        core = Core(memory, frozenset({"read"})) if args.read_only else Core(memory)
    except (OSError, sqlite3.Error) as exc:
        parser.exit(1, f"Cannot initialize local database: {exc}\n")
    print("ORION / Ω — type help or exit")
    while True:
        try:
            raw = input("orion> ")
            if raw.strip().lower() in {"exit", "quit", "خروج"}:
                return
            result = core.execute(raw)
            print(result.text)
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye.")
            return
        except (OSError, sqlite3.Error):
            print("Local database error. Check storage and permissions.")


if __name__ == "__main__":
    main()
