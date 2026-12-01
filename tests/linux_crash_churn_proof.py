"""Bounded disposable user-unit crash storm and concurrent reader proof."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import uuid
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"app/providers"))
import linux_native as native

def main():
    name="ttg-prime-manager-crash-"+uuid.uuid4().hex+".service"
    receipt={"unit":name,"host":native.socket.gethostname()}
    readers=[]
    with tempfile.TemporaryDirectory(prefix="manager-crash-proof-") as directory:
        root=Path(directory)
        def ctl(*args,check=True):
            return subprocess.run(["systemctl","--user","--no-ask-password",*args],
                check=check,capture_output=True,text=True,timeout=12)
        try:
            # At most four starts; no persistent definition or machine-wide stress.
            code="import subprocess,time; c=subprocess.Popen(['/usr/bin/sleep','.10']); c.wait(); time.sleep(.35); raise SystemExit(1)"
            launch=subprocess.run(["systemd-run","--user","--unit",name,
                "--property=Restart=on-failure","--property=RestartSec=200ms",
                "--property=StartLimitIntervalSec=30s","--property=StartLimitBurst=4",
                "--property=CPUQuota=25%","--property=MemoryMax=64M","--property=TasksMax=8",
                sys.executable,"-c",code],capture_output=True,text=True,timeout=12)
            assert launch.returncode==0,launch.stderr
            before=native.boot()
            started=time.monotonic()
            for i in range(4):
                readers.append((subprocess.Popen(["node",str(ROOT/"app/providers/linux-read.mjs")],
                    stdout=subprocess.PIPE,stderr=subprocess.PIPE),i))
            observed=[]
            for p,i in readers:
                raw,err=p.communicate(timeout=25)
                assert p.returncode==0,err.decode()
                v=json.loads(raw)
                assert v["source"]["transport"]["kind"]=="LINUX_NATIVE"
                assert v["source"]["host"]["generation"]==before
                observed.append({"reader":i,"processes":len(v["pages"]["Processes"]["rows"]),"host":v["source"]["host"]})
            deadline=time.monotonic()+10
            while time.monotonic()<deadline:
                props=dict(line.split("=",1) for line in ctl("show",name,"-p","NRestarts","-p","Result","-p","ActiveState").stdout.splitlines() if "=" in line)
                if props.get("ActiveState")=="failed":break
                time.sleep(.1)
            assert props.get("ActiveState")=="failed" and props.get("Result") in {"start-limit-hit","exit-code"} and 3<=int(props["NRestarts"])<=4,props
            time.sleep(1)
            stable=dict(line.split("=",1) for line in ctl("show",name,"-p","NRestarts","-p","Result","-p","ActiveState").stdout.splitlines() if "=" in line)
            assert stable==props,(props,stable)
            r=subprocess.run(["node",str(ROOT/"app/providers/linux-read.mjs")],capture_output=True,text=True,timeout=25)
            assert r.returncode==0,r.stderr
            view=json.loads(r.stdout)
            assert any(row["cells"][0]["value"]==name for row in view["pages"]["Diagnostics"]["rows"])
            receipt.update(status="PASS",reader_count=len(observed),readers=observed,failed_unit=props,
                elapsed_seconds=round(time.monotonic()-started,3),diagnostics_visible=True,scope="BOUNDED_USER_UNIT_CRASH_AND_PROCESS_CHURN")
        finally:
            for p,_ in readers:
                if p.poll() is None:p.kill();p.wait(timeout=3)
            ctl("stop",name,check=False)
            ctl("reset-failed",name,check=False)
            receipt["cleanup"]=ctl("is-active",name,check=False).returncode!=0
    assert receipt["cleanup"]
    print(json.dumps(receipt,sort_keys=True))

if __name__=="__main__":main()
