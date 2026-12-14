"""Explicit lab operations; isolated from cognitive tools and stored missions."""
from .registry import catalog as agent_catalog
from .local import ask,valid_prompt
from .coding import check_python
from ..engineering.calculations import calculate,catalog as formula_catalog

METHODS=frozenset({"lab-catalog","agent-ask","engineering-calculate","coding-check"})


def dispatch_lab(core,data):
    def result(ok,code,text,**extra):
        return {"protocol":1,"ok":ok,"code":code,"text":text,**extra}
    if not core.policy.allows("lab","read") or "cognitive" in core.policy.denied:
        return result(False,"permission_denied","Lab access denied by local policy.")
    method=data["method"]
    base={"protocol","method"}
    if method=="lab-catalog" and set(data)==base:
        return result(True,"ok","Local AI and engineering lab.",
                      agents=agent_catalog(),formulas=formula_catalog())
    if method=="engineering-calculate" and set(data)==base|{"formula","inputs"}:
        calculation=calculate(data["formula"],data["inputs"])
        text="\n".join(f"{key} = {value:.10g}" for key,value in calculation["outputs"].items())
        return result(True,"calculated",text+"\n"+calculation["assumptions"],calculation=calculation)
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
