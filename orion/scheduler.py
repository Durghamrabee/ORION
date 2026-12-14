"""Durable one-shot reminders, UTC storage and explicit acknowledgment."""
import re
from datetime import datetime, timezone, timedelta


def utc_stamp(value):
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Timezone offset required")
    return value.astimezone(timezone.utc).isoformat(timespec="seconds")


def parse_due(value):
    # fromisoformat truncates long fractions and normalizes invalid offset minutes.
    # Validate before conversion so a deadline cannot silently move.
    if not isinstance(value, str) or re.search(r"[.,]0*[1-9]", value):
        raise ValueError("Whole seconds required")
    if not re.search(r"(?:Z|[+-][0-9]{2}(?::?[0-5][0-9](?::?[0-5][0-9])?)?(?:[.,]0+)?)\Z", value):
        raise ValueError("Invalid timezone offset")
    # Python 3.10 compatibility for trailing Z.
    dt=datetime.fromisoformat(value[:-1] + "+00:00" if value.endswith("Z") else value)
    if dt.microsecond:
        raise ValueError("Subsecond timestamps are not supported")
    return utc_stamp(dt)


def now_utc():
    return datetime.now(timezone.utc)


def reminder_line(row):
    i, due, title, ack, repeat = row
    suffix = f" [every {repeat}s]" if repeat else ""
    return f"#{i} [{'ack' if ack else 'pending'}] {due} {title}{suffix}"


def next_due(due, now, interval):
    """Advance to first scheduled occurrence strictly after now; coalesce missed repeats."""
    if type(interval) is not int or not 60 <= interval <= 31536000:
        raise ValueError("Invalid interval")
    start = datetime.fromisoformat(due)
    current = datetime.fromisoformat(now)
    if current < start:
        raise ValueError("Reminder is not due")
    periods = (current - start) // timedelta(seconds=interval) + 1
    return utc_stamp(start + timedelta(seconds=periods * interval))
