"""General Boolean/FBD-style scan interpreter, not a vendor PLC runtime.

Ordered acyclic blocks; every source refers to a declared input or an earlier
block. Stateful TON, CTU and reset-dominant latch blocks retain state across
scans. No external I/O, address mappings, generated code or upload.
"""
from .common import fields,name,integer,sequence,boolean

ARITY={"NOT":1,"AND":2,"OR":2,"XOR":2,"TON":1,"CTU":2,"SR":2,"RISING":1}


def gate(op,values):
    if op=="NOT": return not values[0]
    if op=="AND": return values[0] and values[1]
    if op=="OR": return values[0] or values[1]
    if op=="XOR": return values[0]!=values[1]
    raise ValueError("Unsupported combinational block")


def validate(program):
    fields(program,{"inputs","blocks","outputs","interlocks"})
    inputs=[name(x) for x in sequence(program["inputs"],1,32)]
    if len(set(inputs))!=len(inputs):
        raise ValueError("Duplicate inputs")
    seen=set(inputs)
    blocks=[]
    for node in sequence(program["blocks"],1,64):
        if type(node) is not dict or "op" not in node:
            raise ValueError("Invalid block")
        op=node["op"]
        if not isinstance(op,str) or op not in ARITY:
            raise ValueError("Unsupported block")
        fields(node,{"id","op","args","preset"} if op in {"TON","CTU"} else {"id","op","args"})
        target=name(node["id"])
        args=[name(x) for x in sequence(node["args"],ARITY[op],ARITY[op])]
        if target in seen or any(x not in seen for x in args):
            raise ValueError("Duplicate block or forward/unknown reference")
        item={"id":target,"op":op,"args":args}
        if op in {"TON","CTU"}:
            item["preset"]=integer(node["preset"],1,60000)
        blocks.append(item)
        seen.add(target)
    outputs=[name(x) for x in sequence(program["outputs"],1,32)]
    if len(set(outputs))!=len(outputs) or not set(outputs)<=seen-set(inputs):
        raise ValueError("Outputs must be unique block IDs")
    pairs=[]
    for pair in sequence(program["interlocks"],0,32):
        a,b=[name(x) for x in sequence(pair,2,2)]
        if a==b or a not in outputs or b not in outputs:
            raise ValueError("Invalid interlock")
        pairs.append((a,b))
    return inputs,blocks,outputs,pairs


def simulate(program,scans,scan_ms):
    inputs,blocks,outputs,pairs=validate(program)
    scan_ms=integer(scan_ms,1,1000)
    sequence(scans,1,128)
    memory={}
    trace=[]
    violations=[]
    for index,snapshot in enumerate(scans):
        fields(snapshot,inputs)
        values={k:boolean(v) for k,v in snapshot.items()}
        for node in blocks:
            key,op=node["id"],node["op"]
            args=[values[x] for x in node["args"]]
            old=memory.get(key,0)
            if op=="TON":
                elapsed=min(old+scan_ms,node["preset"]) if args[0] else 0
                memory[key]=elapsed
                out=elapsed>=node["preset"]
            elif op=="CTU":
                count,previous=memory.get(key,(0,False))
                count=0 if args[1] else min(count+int(args[0] and not previous),node["preset"])
                memory[key]=(count,args[0])
                out=count>=node["preset"]
            elif op=="RISING":
                out=args[0] and not bool(old)
                memory[key]=args[0]
            elif op=="SR":
                out=(bool(old) or args[0]) and not args[1]
                memory[key]=out
            else:
                out=gate(op,args)
            values[key]=out
        observed={k:values[k] for k in outputs}
        conflicts=[[a,b] for a,b in pairs if observed[a] and observed[b]]
        trace.append({"scan":index+1,"elapsed_ms":(index+1)*scan_ms,"outputs":observed})
        if conflicts:
            violations.append({"scan":index+1,"pairs":conflicts})
    return {"method":"generic_discrete_scan","trace":trace,"interlock_ok":not violations,
            "violations":violations,"physical_io":False,
            "semantics":"Ordered blocks; TON uses fixed scan interval; CTU counts rising edges; reset dominates."}
