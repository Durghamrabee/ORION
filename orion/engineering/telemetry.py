"""Strict offline parser for the ESP32 demonstration's JSON line protocol."""
import json
import math
from ..gateway import unique


def parse_line(line):
    if not isinstance(line,str) or not 1<=len(line)<=512:
        raise ValueError("Invalid telemetry line")
    data=json.loads(line,object_pairs_hook=unique)
    if not isinstance(data,dict) or set(data)!={"protocol","seq","uptime_ms","adc_raw"}:
        raise ValueError("Unexpected telemetry fields")
    if type(data["protocol"]) is not int or data["protocol"]!=1:
        raise ValueError("Unsupported telemetry protocol")
    for key,limit in (("seq",2**32-1),("uptime_ms",2**32-1),("adc_raw",4095)):
        if type(data[key]) is not int or not 0<=data[key]<=limit:
            raise ValueError("Telemetry field outside range")
    return {**data,"source":"submitted_json","hardware_verified":False}
