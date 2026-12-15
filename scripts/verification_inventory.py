"""Classify and hash each tracked file; not a whole-program proof."""
import ast
import hashlib
import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
KINDS={
    ".java":"Android build and runtime checks",
    ".xml":"Android resource packaging",
    ".kts":"Android Gradle build",
    ".lock":"Dependency lockfile",
    ".lean":"Lean model compilation",
    ".py":"Python AST and applicable CI tests",
    ".dart":"Flutter analysis and tests",
    ".m":"MATLAB runtime acceptance required",
    ".ino":"Firmware compile and device acceptance required",
    ".ps1":"Windows integration tests",
    ".cmd":"Windows launcher validation",
    ".iss":"Installer build and lifecycle tests",
    ".json":"JSON parsing",
    ".toml":"TOML parsing",
    ".yml":"Workflow execution",
    ".yaml":"Configuration/build validation",
    ".md":"Documentation review",
}


def main():
    raw=subprocess.check_output(["git","ls-files","-z"],cwd=ROOT)
    files=[]
    for rel in sorted(set(raw.decode("utf-8").split("\0"))-{""}):
        p=ROOT/rel
        if p.is_symlink() or not p.is_file():
            raise ValueError(f"Not a regular tracked file: {rel}")
        kind=KINDS.get(p.suffix)
        if p.name in {".gitignore","MANIFEST.in","lean-toolchain","LICENSE","NOTICE"}:
            kind="Repository/build metadata"
        if kind is None:
            raise ValueError(f"Unclassified tracked file: {rel}")
        data=p.read_bytes()
        if p.suffix==".py":
            ast.parse(data,filename=rel)
        elif p.suffix==".json":
            json.loads(data)
        elif p.suffix==".toml":
            tomllib.loads(data.decode("utf-8"))
        elif p.suffix==".lean":
            if re.search(r"\b(?:sorry|admit|axiom)\b",data.decode("utf-8")):
                raise ValueError(f"Unaccepted proof declaration: {rel}")
        files.append({"path":rel,"sha256":hashlib.sha256(data).hexdigest(),"verification":kind})
    report={"commit":subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),
            "tracked_files":len(files),"scope":"Inventory and syntax checks; not whole-program proof",
            "files":files}
    Path(sys.argv[1]).write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print(f"Classified and hashed {len(files)} tracked files.")


if __name__=="__main__":
    main()
