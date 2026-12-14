"""Generate Lean checks from actual Python results; sampled conformance only."""
from itertools import product
from pathlib import Path
import sys
from orion.policy import Policy
from orion.cognition import READ_TOOLS, WRITE_TOOLS
from orion.risk import classify, SENSITIVE_READS
from orion.engineering.plc import Timing, state_at
from orion.engineering.calculations import calculate


def b(value):
    return "true" if value else "false"


def main():
    lines=["import OrionVerification","open Orion"]
    for g,r,d,e in product((False,True),repeat=4):
        p=Policy({"write"} if g else set(),{"x"} if d else set())
        actual=p.restrict({"write"} if r else set(),{"x"} if e else set()).allows("x","write")
        lines.append(f"example : restricted {b(g)} {b(r)} {b(d)} {b(e)} = {b(actual)} := by decide")
    for name in sorted(READ_TOOLS|WRITE_TOOLS|{"shell"}):
        for allowed in (False,True):
            actual=classify(name,{name} if allowed else set())
            lines.append(f"example : risk {b(allowed)} {b(name in WRITE_TOOLS)} {b(name in SENSITIVE_READS)} {b(name in READ_TOOLS)} = Risk.{actual} := by decide")
    phases={"A_GREEN":"aGreen","A_YELLOW":"aYellow","ALL_RED_AB":"allRedAB",
            "B_GREEN":"bGreen","B_YELLOW":"bYellow","ALL_RED_BA":"allRedBA","STOPPED":"stopped"}
    for g,y,r in ((1,1,1),(10,3,2),(7,2,1),(60,60,60)):
        timing=Timing(g,y,r)
        boundaries=(0,g,g+y,g+y+r,2*g+y+r,2*g+2*y+r,2*(g+y+r))
        samples=sorted({v for t in boundaries for v in (t-1,t,t+1,t+sum(timing.durations)) if v>=0})
        for t in samples:
            for enabled in (False,True):
                actual=phases[state_at(t,timing,enabled)["phase"]]
                lines.append(f"example : phaseAt {t} {g} {y} {r} {b(enabled)} = Phase.{actual} := by decide")
    for vin in (1,12,24,100):
        for duty in (0,250,500,750,1000):
            actual=round(calculate("buck-ideal",{"input_v":vin,"duty_ratio":duty/1000})["outputs"]["output_v"]*1000)
            lines.append(f"example : buckMilli {vin*1000} {duty} = {actual} := by decide")
    for bw in (1,1000,1000000):
        actual=int(calculate("nyquist",{"bandwidth_hz":bw})["outputs"]["nyquist_minimum_hz"])
        lines.append(f"example : nyquist {bw} = {actual} := by decide")
    Path(sys.argv[1]).write_text("\n".join(lines)+"\n",encoding="utf-8")
    print(f"Generated {len(lines)-2} Lean conformance obligations.")


if __name__=="__main__":
    main()
