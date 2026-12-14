"""Opt-in model proposal gateway. No database reads, tool calls, or implicit fallback."""
import json
import os
import re
import urllib.request
from .cognition import Proposal, Step, MAX_STEPS, READ_TOOLS, WRITE_TOOLS

ENDPOINTS = {"ollama":"http://127.0.0.1:11434/api/chat",
             "openai":"https://api.openai.com/v1/chat/completions"}
MAX_RESPONSE = 65536
MODEL_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}\Z")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def http_json(url, payload, headers, timeout, *, limit=MAX_RESPONSE):
    req = urllib.request.Request(url,data=json.dumps(payload).encode("utf-8"),
                                 headers=headers,method="POST")
    # Do not forward credentials or local requests through environment proxies or redirects.
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    with opener.open(req,timeout=timeout) as response:
        raw = response.read(limit+1)
    if len(raw)>limit:
        raise ValueError("Provider response too large")
    return json.loads(raw.decode("utf-8"))


def unique(pairs):
    result = {}
    for key,value in pairs:
        if key in result:
            raise ValueError("Duplicate response key")
        result[key]=value
    return result


def decode_proposal(content):
    if not isinstance(content,str) or len(content)>16384:
        raise ValueError("Invalid proposal")
    data = json.loads(content,object_pairs_hook=unique)
    if data is None:
        return None
    if not isinstance(data,dict) or set(data)!={"intent","steps"}:
        raise ValueError("Invalid proposal object")
    if data["intent"]=="clarify" and data["steps"]==[]:
        return None
    if not isinstance(data["intent"],str) or not isinstance(data["steps"],list) or not 1<=len(data["steps"])<=MAX_STEPS:
        raise ValueError("Invalid proposal fields")
    steps=[]
    for item in data["steps"]:
        if (not isinstance(item,dict) or set(item)!={"tool","args"} or not isinstance(item["tool"],str)
                or not isinstance(item["args"],list) or len(item["args"])>3
                or not all(isinstance(v,str) for v in item["args"])):
            raise ValueError("Invalid step")
        steps.append(Step(item["tool"],tuple(item["args"])))
    return Proposal(data["intent"],tuple(steps))


class ModelPlanner:
    def __init__(self, provider, model, tools, *, api_key=None, timeout=20, transport=http_json):
        if provider not in ENDPOINTS or not isinstance(model,str) or not MODEL_NAME.fullmatch(model):
            raise ValueError("Invalid provider/model")
        if type(timeout) is not int or not 1<=timeout<=60:
            raise ValueError("Invalid provider timeout")
        self.provider=provider
        self.model=model
        self.tools=tuple(sorted(set(tools) & (READ_TOOLS | WRITE_TOOLS)))
        self.timeout=timeout
        self.transport=transport
        self.api_key=(api_key if api_key is not None else os.environ.get("OPENAI_API_KEY")) if provider=="openai" else None
        if provider=="openai" and (not self.api_key or not self.api_key.isascii() or any(c.isspace() for c in self.api_key)):
            raise ValueError("OPENAI_API_KEY missing or invalid")

    def propose(self,text):
        from .cognition import clean
        if not clean(text) or not self.tools:
            return None
        from .core import COMMANDS
        specs = {name:COMMANDS[name].usage for name in self.tools}
        instruction = ("Return ONLY a JSON object with intent and steps; each step has tool and args (array of strings). "
                       "At most 8 steps. Use only the listed tools. Each argument is a separate string; never combine commands. "
                       'No mixed read/write plans. If unclear return {"intent":"clarify","steps":[]}. '
                       "Do not invent records, claim execution, or request secrets. Tool usage: "+json.dumps(specs))
        messages=[{"role":"system","content":instruction},{"role":"user","content":text}]
        payload={"model":self.model,"messages":messages,"stream":False}
        headers={"Content-Type":"application/json"}
        if self.provider=="ollama":
            payload.update({"format":"json","options":{"num_predict":768}})
        else:
            payload.update({"response_format":{"type":"json_object"},"max_completion_tokens":768,"store":False})
            headers["Authorization"]="Bearer "+self.api_key
        result=self.transport(ENDPOINTS[self.provider],payload,headers,self.timeout)
        if self.provider=="ollama":
            content=result["message"]["content"]
        else:
            content=result["choices"][0]["message"]["content"]
        proposal=decode_proposal(content)
        if proposal is not None and any(s.tool not in self.tools for s in proposal.steps):
            raise ValueError("Provider proposed unavailable tool")
        return proposal
