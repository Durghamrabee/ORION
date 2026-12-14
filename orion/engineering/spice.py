"""Local CLI adapter for a fixed resistor-divider operating-point fixture.

Not an RPC tool. Never accept arbitrary SPICE netlists or commands.
"""
import math
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from .science import finite,DependencyMissing


def divider(vin,r1,r2,*,runner=subprocess.run):
    vin=finite(vin,0.01,100)
    r1=finite(r1,1,1e7)
    r2=finite(r2,1,1e7)
    exe=shutil.which("ngspice")
    if not exe:
        raise DependencyMissing("Install ngspice and make it available on PATH.")
    # Only bounded floats, no user-provided source, path, or shell fragment.
    netlist=(f"ORION divider\nV1 in 0 DC {vin:.17g}\n"
             f"R1 in out {r1:.17g}\nR2 out 0 {r2:.17g}\n"
             ".control\nop\nprint v(out)\nquit\n.endc\n.end\n")
    with tempfile.TemporaryDirectory(prefix="orion-spice-") as folder:
        path=Path(folder)/"divider.cir"
        path.write_text(netlist,encoding="ascii")
        result=runner([exe,"-b",str(path)],cwd=folder,capture_output=True,
                      text=True,errors="replace",timeout=30,check=False)
    if result.returncode or len(result.stdout)>65536:
        raise ValueError("ngspice failed")
    match=re.search(r"(?mi)^\s*v\(out\)\s*=\s*([-+0-9.eE]+)\s*$",result.stdout)
    if not match:
        raise ValueError("No operating-point voltage returned")
    measured=float(match.group(1))
    expected=vin*r2/(r1+r2)
    return {"method":"ngspice_dc_operating_point","output_v":measured,
            "analytic_v":expected,"verified":math.isclose(measured,expected,rel_tol=1e-5,abs_tol=1e-7)}
