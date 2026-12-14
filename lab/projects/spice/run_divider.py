"""Explicit local ngspice demo, run from the source checkout."""
import json
from orion.engineering.spice import divider

if __name__=="__main__":
    result=divider(12,1000,2000)
    print(json.dumps(result,indent=2))
    raise SystemExit(0 if result["verified"] else 1)
