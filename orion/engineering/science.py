"""Bounded symbolic and control analysis; optional scientific packages."""
import math


class DependencyMissing(Exception):
    pass


def finite(value,lo,hi):
    if type(value) not in (int,float) or not lo<=value<=hi or not math.isfinite(value):
        raise ValueError("Numeric input outside supported range")
    return float(value)


def polynomial(coefficients):
    # Construct a degree 1..2 polynomial from integers; never parse expressions.
    if (type(coefficients) is not list or len(coefficients) not in (2,3)
            or any(type(x) is not int or abs(x)>1000000 for x in coefficients)
            or coefficients[0]==0):
        raise ValueError("Use two or three bounded integer coefficients, leading coefficient nonzero")
    try:
        import sympy as sp
    except ImportError as exc:
        raise DependencyMissing("Install the engineering extra for SymPy.") from exc
    x=sp.Symbol("x")
    expr=sp.Poly.from_list(coefficients,x).as_expr()
    roots=sp.solve(expr,x)
    return {"method":"sympy_exact","polynomial":str(expr),
            "roots":[str(r) for r in roots],
            "verified":all(sp.simplify(expr.subs(x,r))==0 for r in roots),
            "domain":"complex numbers; distinct exact roots"}


def step_response(wn,zeta):
    """Stable normalized second-order system: wn²/(s²+2*zeta*wn*s+wn²)."""
    wn=finite(wn,0.1,1000)
    zeta=finite(zeta,0.05,5)
    try:
        import numpy as np
        import control
    except ImportError as exc:
        raise DependencyMissing("Install the engineering extra for python-control.") from exc
    system=control.tf([wn**2],[1,2*zeta*wn,wn**2])
    poles=control.poles(system)
    slowest=min(-float(p.real) for p in poles)
    duration=8/slowest
    # Explicit fixed grid; report sampled peak, not a guaranteed exact peak.
    t=np.linspace(0,duration,401)
    response=control.step_response(system,t)
    y=np.asarray(response.outputs).reshape(-1)
    if len(y)!=len(t) or not np.all(np.isfinite(y)):
        raise ValueError("Invalid simulation result")
    return {"method":"python-control_scipy","stable":bool(all(p.real<0 for p in poles)),
            "poles":[{"real":float(p.real),"imag":float(p.imag)} for p in poles],
            "dc_gain":float(control.dcgain(system)),
            "sampled_overshoot_percent":max(0.0,float(y.max()-1)*100),
            "duration_s":float(duration),"time_s":t[::4].tolist(),
            "response":y[::4].tolist(),
            "assumptions":"Ideal normalized continuous-time LTI second-order model; sampled response."}
