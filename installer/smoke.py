"""Test the actual bundled interpreter without touching the owner's database."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path


def main():
    executable=Path(sys.argv[1]).resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix="orion-installer-") as directory:
        root=Path(directory)
        db=root/"smoke.sqlite3"

        def call(method,**fields):
            args=[str(executable),"-B","-m","orion","--rpc","--system","--db",str(db)]
            raw=json.dumps({"protocol":1,"method":method,**fields}).encode()
            result=subprocess.run(args,input=raw,capture_output=True,cwd=root,timeout=45)
            response=json.loads(result.stdout.decode("utf-8"))
            assert response["protocol"]==1,response
            return response

        assert call("system-metrics")["ok"]
        assert call("team-route",role="auto",text="PID")["text"]=="engineering"
        assert call("engineering-analysis",tool="pid",inputs={"gain":1,"tau":2,"target":1},
                    confirmed=True,pdf=True)["ok"]
        assert len(list((root/"reports").glob("*.pdf")))==1
        plan=call("prepare",text="add task Installer smoke")["plan"]
        assert call("simulate",plan=plan)["code"]=="simulated"
        assert call("execute",plan=plan)["code"]=="approval_required"
        fields={"plan":plan,"approval":plan["fingerprint"],"request_id":"installer_smoke_00001"}
        assert call("execute",**fields)["ok"]
        assert call("execute",**fields)["code"]=="replayed"
        read=call("prepare",text="show tasks")["plan"]
        assert "Installer smoke" in call("execute",plan=read)["text"]
        assert not call("desktop-launch",confirmed=True,name="notepad")["ok"]
    print("Embedded runtime: metrics, approval, simulation, replay, persistence and deny gate OK.")


if __name__=="__main__":
    main()
