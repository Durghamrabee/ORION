"""Fixed registry of general engineering operations with typed contracts."""
from dataclasses import dataclass
from types import MappingProxyType
from .common import fields
from . import plc,numerical,circuit,control,embedded,formal


@dataclass(frozen=True)
class Operation:
    description:str
    keys:tuple
    handler:object


OPERATIONS=MappingProxyType({
    "plc-scan":Operation("General Boolean block scan with timers, counters and latches",
        ("program","scans","scan_ms"),plc.simulate),
    "linear-solve":Operation("Exact rational solution of a square linear system",
        ("matrix","rhs"),numerical.linear),
    "signal-spectrum":Operation("One-sided spectrum of real sampled signals",
        ("samples","sample_hz"),numerical.spectrum),
    "dc-network":Operation("Exact DC resistive nodal analysis",
        ("nodes","fixed_mv","resistors"),circuit.dc_network),
    "control-transfer":Operation("Proper continuous-time SISO transfer function",
        ("numerator","denominator","duration_s","samples"),control.analyze),
    "embedded-packet":Operation("Validate telemetry against user-defined numeric/Boolean schema",
        ("schema","line"),embedded.validate_packet),
    "logic-equivalence":Operation("Exhaustive finite Boolean equivalence and counterexample",
        ("left","right"),formal.equivalent),
})


def catalog():
    return [{"operation":key,"description":op.description,"inputs":list(op.keys)}
            for key,op in OPERATIONS.items()]


def run(operation,inputs):
    if not isinstance(operation,str) or operation not in OPERATIONS:
        raise ValueError("Unknown engineering operation")
    op=OPERATIONS[operation]
    fields(inputs,op.keys)
    return op.handler(**inputs)
