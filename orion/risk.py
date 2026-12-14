"""Risk classifications for cognitive tools; never a permission grant.

Safe/monitor are read-only. Every write remains subject to exact approval,
workflow policy and idempotency. Unknown and denied tools are blocked.
"""
from .cognition import READ_TOOLS, WRITE_TOOLS

SENSITIVE_READS=frozenset({
    "recall","search","tag-find","pref-get","prefs","links","reason",
    "episodes","episode-find","concept-find","graph-path","world","attention",
    "tasks","next-tasks","task-deps","goals","goal-show","due","reminders",
})


def classify(name,allowed):
    if name not in allowed:
        return "block"
    if name in WRITE_TOOLS:
        return "ask"
    if name in SENSITIVE_READS:
        return "monitor"
    if name in READ_TOOLS:
        return "safe"
    return "block"


def catalog(engine):
    allowed=frozenset(engine.available_tools())
    return [{"tool":name,"risk":classify(name,allowed)}
            for name in sorted(READ_TOOLS|WRITE_TOOLS)]


def review_plan(engine,plan):
    allowed=frozenset(engine.available_tools())
    steps=[{"tool":step.tool,"risk":classify(step.tool,allowed)}
           for step in plan.steps]
    order={"safe":0,"monitor":1,"ask":2,"block":3}
    return {"level":max((s["risk"] for s in steps),key=order.get,default="block"),
            "steps":steps,"requires_approval":plan.requires_approval,
            "fingerprint":plan.fingerprint}
