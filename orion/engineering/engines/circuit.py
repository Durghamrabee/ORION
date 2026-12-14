"""General resistive DC nodal analysis with ideal fixed-voltage boundaries."""
from fractions import Fraction
from .common import fields,name,integer,sequence
from .numerical import solve_exact


def dc_network(nodes,fixed_mv,resistors):
    nodes=[name(x) for x in sequence(nodes,2,16)]
    if len(set(nodes))!=len(nodes) or type(fixed_mv) is not dict or not fixed_mv:
        raise ValueError("Unique nodes and voltage boundaries required")
    if not set(fixed_mv)<=set(nodes) or 0 not in fixed_mv.values():
        raise ValueError("Require a declared zero-voltage reference")
    fixed={k:Fraction(integer(v,-1000000,1000000),1000) for k,v in fixed_mv.items()}
    unknown=[k for k in nodes if k not in fixed]
    positions={k:i for i,k in enumerate(unknown)}
    n=len(unknown)
    a=[[Fraction(0) for _ in range(n)] for _ in range(n)]
    rhs=[Fraction(0) for _ in range(n)]
    branches=[]
    for resistor in sequence(resistors,1,64):
        fields(resistor,{"a","b","ohm"})
        u,v=name(resistor["a"]),name(resistor["b"])
        r=integer(resistor["ohm"],1,100000000)
        if u==v or u not in nodes or v not in nodes:
            raise ValueError("Invalid resistor endpoints")
        g=Fraction(1,r)
        branches.append((u,v,r))
        for left,right in ((u,v),(v,u)):
            if left not in positions:
                continue
            i=positions[left]
            a[i][i]+=g
            if right in positions:
                a[i][positions[right]]-=g
            else:
                rhs[i]+=g*fixed[right]
    voltages={**fixed,**dict(zip(unknown,solve_exact(a,rhs) if n else []))}
    currents=[(voltages[u]-voltages[v])/r for u,v,r in branches]
    net={node:Fraction(0) for node in nodes}
    for (u,v,_),i in zip(branches,currents):
        net[u]+=i
        net[v]-=i
    return {"method":"exact_dc_nodal","voltage_v":{k:str(v) for k,v in voltages.items()},
            "branches":[{"a":u,"b":v,"ohm":r,"current_a":str(i)}
                        for (u,v,r),i in zip(branches,currents)],
            "kcl_verified":all(net[k]==0 for k in unknown),
            "assumptions":"Ideal resistors and fixed DC node voltages; no active devices or AC dynamics."}
