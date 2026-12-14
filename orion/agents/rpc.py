"""Explicit lab operations; isolated from cognitive tools and stored missions."""
from .registry import catalog as agent_catalog
from .local import ask,valid_prompt
from .coding import check_python
from ..engineering.calculations import calculate,catalog as formula_catalog

from ..engineering.science import polynomial,step_response,DependencyMissing
from ..engineering.plc import simulate
from ..engineering.telemetry import parse_line
from ..engineering.engines.registry import catalog as engine_catalog, run as run_engine

METHODS=frozenset({"lab-catalog","agent-ask","engineering-calculate","coding-check",
                   "engineering-symbolic","engineering-control","engineering-plc","engineering-telemetry",
                   "engineering-engine"})


def dispatch_lab(core,data):
    def result(ok,code,text,**extra):
        return {"protocol":1,"ok":ok,"code":code,"text":text,**extra}
    if not core.policy.allows("lab","read") or "cognitive" in core.policy.denied:
        return result(False,"permission_denied","Lab access denied by local policy.")
    method=data["method"]
    base={"protocol","method"}
    if method=="lab-catalog" and set(data)==base:
        return result(True,"ok","Local AI and engineering lab.",
                      agents=agent_catalog(),formulas=formula_catalog(),engines=engine_catalog())
    if method=="engineering-engine" and set(data)==base|{"operation","inputs"}:
        try:
            value=run_engine(data["operation"],data["inputs"])
        except DependencyMissing as exc:
            return result(False,"dependency_missing",str(exc))
        import json
        return result(True,"analyzed",json.dumps(value,ensure_ascii=False,indent=2),analysis=value)
    if method=="engineering-calculate" and set(data)==base|{"formula","inputs"}:
        calculation=calculate(data["formula"],data["inputs"])
        text="\n".join(f"{key} = {value:.10g}" for key,value in calculation["outputs"].items())
        return result(True,"calculated",text+"\n"+calculation["assumptions"],calculation=calculation)
    if method in {"engineering-symbolic","engineering-control","engineering-plc","engineering-telemetry"}:
        try:
            if method=="engineering-symbolic" and set(data)==base|{"coefficients"}:
                value=polynomial(data["coefficients"])
                text="Exact roots: "+", ".join(value["roots"])
            elif method=="engineering-control" and set(data)==base|{"wn","zeta"}:
                value=step_response(data["wn"],data["zeta"])
                text=f"Stable: {value['stable']}; DC gain: {value['dc_gain']:.5g}; sampled overshoot: {value['sampled_overshoot_percent']:.5g}%"
            elif method=="engineering-plc" and set(data)==base|{"seconds","green_s","yellow_s","all_red_s","enabled"}:
                value=simulate(data["seconds"],data["green_s"],data["yellow_s"],data["all_red_s"],data["enabled"])
                text="Simulation only; interlock: "+str(value["interlock_ok"])+"; cycle: "+str(value["cycle_s"])+" s"
                # Show phase transitions, not every repeated sample.
                trace=value["trace"]
                text+="\n"+"\n".join(f"{v['t_s']} s: {v['phase']} / {v['a']} / {v['b']}"
                        for i,v in enumerate(trace) if i==0 or v["phase"]!=trace[i-1]["phase"])
            elif method=="engineering-telemetry" and set(data)==base|{"line"}:
                value=parse_line(data["line"])
                text=f"ADC raw: {value['adc_raw']}; sequence: {value['seq']}; uptime: {value['uptime_ms']} ms (submitted data, not live hardware)"
            else:
                raise ValueError("Invalid engineering fields")
        except DependencyMissing as exc:
            return result(False,"dependency_missing",str(exc))
        return result(True,"analyzed",text,analysis=value)
    if method=="coding-check" and set(data)==base|{"source"}:
        check=check_python(data["source"])
        return result(check["valid"],"parsed" if check["valid"] else "syntax_error",
                      check["message"],check=check)
    if method=="agent-ask" and set(data)==base|{"role","text","confirmed"}:
        if data["confirmed"] is not True:
            return result(False,"approval_required","Explicitly confirm sending this prompt to local Ollama.")
        from .registry import PROFILES
        if not isinstance(data["role"],str) or data["role"] not in PROFILES or not valid_prompt(data["text"]):
            raise ValueError("Invalid agent request")
        try:
            answer=ask(data["role"],data["text"])
        except Exception:
            return result(False,"model_error","Local model unavailable, timed out or returned an invalid answer. No actions executed.")
        return result(True,"advisory",answer["text"],agent=answer)
    raise ValueError("Invalid lab request")
