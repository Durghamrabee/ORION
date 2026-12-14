"""Shared result and bounded command validation helpers."""
from dataclasses import dataclass
from .memory import PAGE_LIMIT

@dataclass(frozen=True)
class Result:
    ok: bool
    text: str
    code: str = "ok"


def failure(text, code="invalid"):
    return Result(False, text, code)


def valid_key(key):
    return bool(key) and len(key) <= 128 and not any(c.isspace() for c in key)


def task_id(value):
    if not value.isascii() or not value.isdecimal() or len(value) > 19:
        return None
    number = int(value)
    return number if 0 < number <= 2**63 - 1 else None


def offset_for(raw):
    if not raw:
        return 0
    number = task_id(raw)
    return (number - 1) * PAGE_LIMIT if number is not None and number <= 100000 else None


def page(items):
    lines = list(items)
    return "\n".join(lines[:PAGE_LIMIT] + (["(more results; refine search)"] if len(lines) > PAGE_LIMIT else [])) or "(empty)"

