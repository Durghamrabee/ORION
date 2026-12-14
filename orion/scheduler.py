"""Durable one-shot reminders, UTC storage and explicit acknowledgment."""
from datetime import datetime, timezone


def utc_stamp(value):
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Timezone offset required")
    return value.astimezone(timezone.utc).isoformat(timespec="seconds")


def parse_due(value):
    # Python 3.10 compatibility for trailing Z.
    return utc_stamp(datetime.fromisoformat(value[:-1] + "+00:00" if value.endswith("Z") else value))


def now_utc():
    return datetime.now(timezone.utc)


def reminder_line(row):
    i, due, title, ack = row
    return f"#{i} [{'ack' if ack else 'pending'}] {due} {title}"
