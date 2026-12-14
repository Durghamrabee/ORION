"""Operator-only MATLAB integration; fixed batch command, no supplied code."""
import shutil
import subprocess
from pathlib import Path

if __name__=="__main__":
    executable=shutil.which("matlab")
    if not executable:
        raise SystemExit("Install licensed MATLAB and Simulink first.")
    result=subprocess.run([executable,"-batch","orion_rc_demo()"],
                          cwd=Path(__file__).resolve().parent,timeout=180,check=False)
    raise SystemExit(result.returncode)
