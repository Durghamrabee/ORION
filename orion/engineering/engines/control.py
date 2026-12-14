"""Generic proper continuous-time SISO transfer-function analysis."""
from .common import number,integer,sequence
from ..science import DependencyMissing


def analyze(numerator,denominator,duration_s,samples):
    num=[number(x,-1e6,1e6) for x in sequence(numerator,1,5)]
    den=[number(x,-1e6,1e6) for x in sequence(denominator,2,5)]
    duration=number(duration_s,1e-5,1000)
    samples=integer(samples,2,201)
    if den[0]==0 or num[0]==0 or len(num)>len(den):
        raise ValueError("Require a proper transfer function with nonzero leading coefficients")
    try:
        import numpy as np
        import control
    except ImportError as exc:
        raise DependencyMissing("Install ORION engineering extra for control analysis.") from exc
    system=control.tf(num,den)
    poles=control.poles(system)
    t=np.linspace(0,duration,samples)
    with np.errstate(over="ignore",invalid="ignore"):
        response=control.step_response(system,t)
        y=np.asarray(response.outputs).reshape(-1)
    if len(y)!=samples or not np.all(np.isfinite(y)) or not np.all(np.isfinite(poles)):
        raise ValueError("Nonfinite or invalid numerical response")
    return {"method":"continuous_siso_transfer_function","stable":bool(all(p.real < -1e-9 for p in poles)),
            "poles":[{"real":float(p.real),"imag":float(p.imag)} for p in poles],
            "time_s":t.tolist(),"response":y.tolist(),
            "assumptions":"Proper continuous LTI SISO model; pole test uses numerical tolerance; no pole-zero cancellation."}
