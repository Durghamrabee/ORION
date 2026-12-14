"""Versioned local JSON protocol for trusted UI adapters. No network listener."""
import json
from dataclasses import asdict
from .cognition import CognitiveEngine, Plan, Step, MAX_STEPS
from .gateway import unique
from .reflection import reflect
from .brain import RoutedPlanner
from .risk import catalog, review_plan

MAX_REQUEST=65536


def decode_plan(raw):
    if not isinstance(raw,dict) or set(raw)!={"intent","steps","requires_approval","fingerprint"}:
        raise ValueError("Invalid plan fields")
    if type(raw["requires_approval"]) is not bool or not isinstance(raw["steps"],list) or not 1<=len(raw["steps"])<=MAX_STEPS:
        raise ValueError("Invalid plan fields")
    steps=[]
    for step in raw["steps"]:
        if not isinstance(step,dict) or set(step)!={"tool","args"} or not isinstance(step["tool"],str) or not isinstance(step["args"],list) or len(step["args"])>3 or not all(isinstance(a,str) for a in step["args"]):
            raise ValueError("Invalid step fields")
        steps.append(Step(step["tool"],tuple(step["args"])))
    return Plan(raw["intent"],tuple(steps),raw["requires_approval"],raw["fingerprint"])


def response(code,text):
    return {"protocol":1,"ok":False,"code":code,"text":text}


def dispatch(core,raw,*,interaction=None):
    result = _dispatch(core,raw,interaction=interaction)
    if not result["ok"]:
        # Only fixed categories may enter the diagnostic log.
        import sqlite3
        code = result["code"]
        if code in {"model_error","planner_error","device_error","unavailable","dependency_missing","interaction_error"}:
            try:
                with core.memory.transaction() as store:
                    store.audit("desktop-rpc",code)
            except (OSError,sqlite3.Error):
                pass
    return result


def _dispatch(core,raw,*,interaction=None):
    """One bounded request. Capability policy comes only from the local Core."""
    try:
        if not isinstance(raw,bytes) or len(raw)>MAX_REQUEST:
            raise ValueError("Request too large")
        data=json.loads(raw.decode("utf-8"),object_pairs_hook=unique)
        if not isinstance(data,dict) or type(data.get("protocol")) is not int or data["protocol"]!=1:
            raise ValueError("Unsupported protocol")
        engine=CognitiveEngine(core)
        method=data.get("method")
        if not isinstance(method,str):
            raise ValueError("Invalid method")
        from . import intelligence
        if method in intelligence.METHODS:
            return intelligence.dispatch(core,data)
        from .desktop_rpc import METHODS, desktop_dispatch
        if method in METHODS and interaction is not None:
            return desktop_dispatch(interaction,data)
        from .missions import METHODS as MISSION_METHODS, dispatch_mission
        if method in MISSION_METHODS:
            return dispatch_mission(core,data,decode_plan)
        from .agents.rpc import METHODS as LAB_METHODS, dispatch_lab
        if method in LAB_METHODS:
            return dispatch_lab(core,data)
        if method=="system-metrics" and set(data)=={"protocol","method"}:
            return {"protocol":1,**asdict(core.execute("system-metrics"))}
        if method in {"runtime-status","telemetry"} and set(data)=={"protocol","method"}:
            return {"protocol":1,**asdict(core.execute(method))}
        if method=="tools" and set(data)=={"protocol","method"}:
            return {"protocol":1,"ok":True,"code":"ok","tools":list(engine.available_tools())}
        if method=="risk-catalog" and set(data)=={"protocol","method"}:
            return {"protocol":1,"ok":True,"code":"ok","tools":catalog(engine)}
        route=None
        if method=="prepare" and set(data) in ({"protocol","method","text"},
                                                {"protocol","method","text","local_model"}):
            # Explicit per-request opt-in, only fixed loopback Ollama. No cloud.
            if "local_model" in data and data["local_model"] is None:
                raise ValueError("Invalid local model name")
            planner=RoutedPlanner(core,data.get("local_model"))
            engine=CognitiveEngine(core,planner)
            outcome=engine.prepare(data["text"])
            route=planner.route
        elif method=="simulate" and set(data)=={"protocol","method","plan"}:
            outcome=engine.simulate(decode_plan(data["plan"]))
        elif method=="execute" and set(data)<={"protocol","method","plan","approval","request_id"} and "plan" in data:
            outcome=engine.execute(decode_plan(data["plan"]),approval=data.get("approval"),request_id=data.get("request_id"))
        else:
            raise ValueError("Unsupported method or fields")
        result={"protocol":1,**asdict(outcome),"review":asdict(reflect(outcome))}
        if route is not None:
            result["route"]=route
        if outcome.plan is not None:
            result["risk"]=review_plan(engine,outcome.plan)
        return result
    except (ValueError,TypeError,RecursionError,OverflowError):
        return response("invalid","Invalid local protocol request.")
