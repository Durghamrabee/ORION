"""Generic offline telemetry validation; no port, firmware upload or device I/O."""
from .common import fields,name,sequence,integer,number,boolean
from ...gateway import unique
import json


def validate_packet(schema,line):
    if not isinstance(line,str) or not 1<=len(line)<=4096:
        raise ValueError("Invalid telemetry JSON line")
    if type(schema) is not dict or not 1<=len(schema)<=32:
        raise ValueError("Invalid schema")
    data=json.loads(line,object_pairs_hook=unique)
    fields(data,schema)
    result={}
    for key,spec in schema.items():
        name(key)
        if type(spec) is not dict or "type" not in spec:
            raise ValueError("Invalid field schema")
        kind=spec["type"]
        if kind=="bool":
            fields(spec,{"type"})
            result[key]=boolean(data[key])
        elif kind in ("int","float"):
            fields(spec,{"type","min","max"})
            bound=integer if kind=="int" else number
            lo=bound(spec["min"],-1000000000,1000000000)
            hi=bound(spec["max"],lo,1000000000)
            result[key]=bound(data[key],lo,hi)
        else:
            raise ValueError("Unsupported telemetry field type")
    return {"method":"typed_json_validation","data":result,"hardware_verified":False}
