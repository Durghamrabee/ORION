"""Fixed child-process IPC probe; no database, network or command execution."""
import json
import os
import sys


def main():
    print(json.dumps({"protocol":1,"pid":os.getpid(),"python_major":sys.version_info.major}))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
