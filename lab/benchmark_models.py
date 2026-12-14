"""Opt-in, small sanity benchmark against installed local Ollama models.

Does not execute generated code or claim comprehensive model quality.
Run serially from an editable source installation; no downloads are initiated.
"""
import argparse
import json
import time
from orion.agents.local import ask
from orion.agents.registry import PROFILES

CASES=(
    ("general","أجب بالرقم فقط: كم يوما في الأسبوع؟","7"),
    ("general","Return only the word tasks for a request to list tasks.","tasks"),
    ("coding","Return only the integer printed by Python: print(sum(range(4)))","6"),
    ("coding","Return only the integer printed by Python: print(len({1,1,2}))","2"),
    ("engineering","Return only the integer current in amperes for 12 V across 6 ohms.","2"),
    ("engineering","Return only the ideal buck output voltage number for 24 V input and duty 0.5.","12"),
)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run",action="store_true",required=True,
                        help="Explicitly send synthetic benchmark prompts to localhost Ollama")
    parser.add_argument("--role",choices=tuple(sorted({role for role,_,_ in CASES}))+("all",),default="all")
    args=parser.parse_args()
    results=[]
    for role,prompt,expected in CASES:
        if args.role not in ("all",role):
            continue
        started=time.monotonic()
        try:
            response=ask(role,prompt)
            actual=response["text"].strip()
            state="pass" if actual==expected else "fail"
        except Exception:
            actual=""
            state="unavailable"
        results.append({"role":role,"model":PROFILES[role].model,"prompt":prompt,
                        "expected":expected,"actual":actual,"state":state,
                        "elapsed_seconds":round(time.monotonic()-started,3)})
    print(json.dumps({"scope":"six exact-answer sanity cases, not a quality benchmark",
                      "results":results},ensure_ascii=True,indent=2))
    return 0 if results and all(r["state"]=="pass" for r in results) else 1


if __name__=="__main__":
    raise SystemExit(main())
