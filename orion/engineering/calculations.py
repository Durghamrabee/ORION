"""Bounded, pure calculations. No eval, simulation, external tools or hardware I/O."""
import math
from types import MappingProxyType

# Values use SI units. Positive inputs have a conservative numerical range.
MIN_POSITIVE=1e-15
MAX_INPUT=1e12


def ohm(v,r):
    return {"current_a":v/r,"power_w":v*v/r}


def rc(r,c):
    tau=r*c
    return {"time_constant_s":tau,"cutoff_hz":1/(2*math.pi*tau)}


def buck(vin,duty):
    return {"output_v":vin*duty}


def lc(l,c):
    return {"resonance_hz":1/(2*math.pi*math.sqrt(l*c))}


def sample(f):
    return {"nyquist_minimum_hz":2*f}


# Formula, input keys, function, assumptions. Metadata is also the UI catalog.
FORMULAS=MappingProxyType({
    "ohms-law":(("voltage_v","resistance_ohm"),ohm,
        "Ideal DC resistor; voltage magnitude and positive resistance."),
    "rc-lowpass":(("resistance_ohm","capacitance_f"),rc,
        "Unloaded first-order ideal RC low-pass filter."),
    "buck-ideal":(("input_v","duty_ratio"),buck,
        "Ideal steady-state buck in continuous conduction; duty ratio 0..1."),
    "lc-resonance":(("inductance_h","capacitance_f"),lc,
        "Ideal undamped LC resonant frequency."),
    "nyquist":(("bandwidth_hz",),sample,
        "Theoretical Nyquist lower bound for baseband band-limited sampling; practical sampling requires margin."),
})


def catalog():
    return [{"formula":key,"inputs":list(spec[0]),"assumptions":spec[2]}
            for key,spec in FORMULAS.items()]


def calculate(formula,inputs):
    if not isinstance(formula,str) or formula not in FORMULAS or not isinstance(inputs,dict):
        raise ValueError("Unknown formula or inputs")
    keys,func,assumptions=FORMULAS[formula]
    if set(inputs)!=set(keys):
        raise ValueError("Provide exactly the named SI inputs")
    values=[]
    for key in keys:
        value=inputs[key]
        if type(value) not in (int,float) or not math.isfinite(value):
            raise ValueError("Inputs must be finite numeric values")
        if key=="duty_ratio":
            valid=0<=value<=1
        elif key in {"voltage_v","input_v"}:
            valid=0<=value<=MAX_INPUT
        else:
            valid=MIN_POSITIVE<=value<=MAX_INPUT
        if not valid:
            raise ValueError("Input outside supported range")
        values.append(float(value))
    result=func(*values)
    if not all(math.isfinite(v) for v in result.values()):
        raise ValueError("Non-finite result")
    return {"formula":formula,"inputs":dict(zip(keys,values,strict=True)),"outputs":result,
            "assumptions":assumptions,"method":"deterministic_formula"}
