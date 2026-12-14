"""Finite Boolean equivalence checks on user-defined acyclic logic.

Exhaustively checks all assignments to up to eight Boolean input variables.
Not a claim of Lean compilation or arbitrary source-code verification.
"""
from itertools import product
from .common import fields,name,sequence
from .plc import validate,simulate


def equivalent(left,right):
    for program in (left,right):
        inputs,blocks,outputs,pairs=validate(program)
        if len(inputs)>8 or len(outputs)!=1 or pairs or any(b["op"] not in {"AND","OR","XOR","NOT"} for b in blocks):
            raise ValueError("Use combinational logic, at most eight inputs and one output")
    inputs=left["inputs"]
    if set(inputs)!=set(right["inputs"]):
        raise ValueError("Both circuits need the same input names")
    count=0
    for bits in product((False,True),repeat=len(inputs)):
        sample=dict(zip(inputs,bits))
        a=simulate(left,[sample],1)["trace"][0]["outputs"][left["outputs"][0]]
        b=simulate(right,[sample],1)["trace"][0]["outputs"][right["outputs"][0]]
        count+=1
        if a!=b:
            return {"method":"exhaustive_boolean_equivalence","equivalent":False,
                    "assignments_checked":count,"counterexample":sample}
    return {"method":"exhaustive_boolean_equivalence","equivalent":True,
            "assignments_checked":count,"counterexample":None}
