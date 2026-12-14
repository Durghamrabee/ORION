"""Generate Lean checks from actual Python results; sampled conformance only."""
from itertools import product
from pathlib import Path
import sys
from orion.policy import Policy
from orion.cognition import READ_TOOLS, WRITE_TOOLS
from orion.risk import classify, SENSITIVE_READS
from orion.engineering.plc import Timing, state_at
from orion.engineering.calculations import calculate
from orion.engineering.engines.plc import simulate as block_simulate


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
    # General reset-dominant latch: exhaust all previous/set/reset combinations.
    model={"inputs":["set","reset"],"blocks":[{"id":"Q","op":"SR","args":["set","reset"]}],
           "outputs":["Q"],"interlocks":[]}
    for previous,enabled,reset in product((False,True),repeat=3):
        trace=block_simulate(model,[{"set":previous,"reset":False},
                             {"set":enabled,"reset":reset}],100)["trace"]
        actual=trace[-1]["outputs"]["Q"]
        lines.append(f"example : resetLatch {b(previous)} {b(enabled)} {b(reset)} = {b(actual)} := by decide")
    model={"inputs":["signal"],"blocks":[{"id":"Q","op":"RISING","args":["signal"]}],
           "outputs":["Q"],"interlocks":[]}
    for previous,current in product((False,True),repeat=2):
        actual=block_simulate(model,[{"signal":previous},{"signal":current}],100)["trace"][-1]["outputs"]["Q"]
        lines.append(f"example : risingEdge {b(previous)} {b(current)} = {b(actual)} := by decide")
    # Timer and counter model output comparisons over varied presets/scan patterns.
    for preset in (1,100,250,60000):
        model={"inputs":["signal"],"blocks":[{"id":"Q","op":"TON","args":["signal"],"preset":preset}],
               "outputs":["Q"],"interlocks":[]}
        for scan in (1,100,1000):
            for bits in product((False,True),repeat=3):
                actual=block_simulate(model,[{"signal":v} for v in bits],scan)["trace"][-1]["outputs"]["Q"]
                expr="0"
                for bit in bits:
                    expr=f"(timerNext {expr} {scan} {preset} {b(bit)})"
                lines.append(f"example : decide ({expr} ≥ {preset}) = {b(actual)} := by decide")
    for preset in (1,2,3):
        model={"inputs":["signal","reset"],"blocks":[{"id":"Q","op":"CTU","args":["signal","reset"],"preset":preset}],
               "outputs":["Q"],"interlocks":[]}
        for bits in product((False,True),repeat=3):
            for reset in (False,True):
                scans=[{"signal":bit,"reset":reset and i==2} for i,bit in enumerate(bits)]
                actual=block_simulate(model,scans,10)["trace"][-1]["outputs"]["Q"]
                expr="0"
                previous=False
                for state in scans:
                    expr=f"(counterNext {expr} {preset} {b(previous)} {b(state['signal'])} {b(state['reset'])})"
                    previous=state["signal"]
                lines.append(f"example : decide ({expr} ≥ {preset}) = {b(actual)} := by decide")
    Path(sys.argv[1]).write_text("\n".join(lines)+"\n",encoding="utf-8")
    print(f"Generated {len(lines)-2} Lean conformance obligations.")


if __name__=="__main__":
    main()
