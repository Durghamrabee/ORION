"""Simulation-only two-direction traffic controller. No PLC I/O."""
from dataclasses import dataclass

PHASES=("A_GREEN","A_YELLOW","ALL_RED_AB","B_GREEN","B_YELLOW","ALL_RED_BA")
OUTPUTS={
    "A_GREEN":("green","red"),"A_YELLOW":("yellow","red"),
    "ALL_RED_AB":("red","red"),"B_GREEN":("red","green"),
    "B_YELLOW":("red","yellow"),"ALL_RED_BA":("red","red"),
}


@dataclass(frozen=True)
class Timing:
    green_s:int=10
    yellow_s:int=3
    all_red_s:int=2

    def __post_init__(self):
        if any(type(v) is not int or not 1<=v<=60
               for v in (self.green_s,self.yellow_s,self.all_red_s)):
            raise ValueError("Durations must be integer seconds 1..60")

    @property
    def durations(self):
        return (self.green_s,self.yellow_s,self.all_red_s)*2


def state_at(elapsed_s,timing,enabled=True):
    if type(elapsed_s) is not int or not 0<=elapsed_s<=86400 or type(enabled) is not bool:
        raise ValueError("Invalid simulation time or enable")
    if not enabled:
        return {"phase":"STOPPED","a":"red","b":"red"}
    remaining=elapsed_s%sum(timing.durations)
    for phase,length in zip(PHASES,timing.durations,strict=True):
        if remaining<length:
            a,b=OUTPUTS[phase]
            return {"phase":phase,"a":a,"b":b}
        remaining-=length
    raise AssertionError("Unreachable phase")


def simulate(seconds,green_s=10,yellow_s=3,all_red_s=2,enabled=True):
    if type(seconds) is not int or not 1<=seconds<=360 or type(enabled) is not bool:
        raise ValueError("Use 1..360 seconds and a Boolean enable")
    timing=Timing(green_s,yellow_s,all_red_s)
    # Each sample is one second; pure trace, no actuator.
    trace=[{"t_s":t,**state_at(t,timing,enabled)} for t in range(seconds+1)]
    return {"method":"plc_discrete_simulation","trace":trace,"physical_io":False,
            "interlock_ok":all(x["a"]=="red" or x["b"]=="red" for x in trace),
            "cycle_s":sum(timing.durations)}
