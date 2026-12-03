"""Disposable native service accounting and exit proof. No existing units modified."""
import json
from pathlib import Path
import subprocess
import sys
import time
import uuid
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"app/providers"))
import linux_native as native

def main():
    name="ttg-prime-manager-pm2-"+uuid.uuid4().hex+".service"
    root=Path.home()/".config/systemd/user"
    root.mkdir(parents=True,exist_ok=True)
    path=root/name
    def ctl(*args,check=True):
        return subprocess.run(["systemctl","--user","--no-ask-password",*args],check=check,
            capture_output=True,text=True,timeout=15)
    receipt={"unit":name,"host":native.socket.gethostname()}
    try:
        with path.open("x") as file:
            file.write("[Unit]\nDescription=Disposable PM2 accounting proof\nAfter=basic.target\n[Service]\nType=exec\nExecStart=/usr/bin/sleep 60\nCPUAccounting=yes\nMemoryAccounting=yes\nTasksAccounting=yes\n")
        ctl("daemon-reload")
        ctl("start",name)
        current=native.unit_records("user",[name])[name]
        detail=native.service_detail(native.unit_token("user",current))
        sections={x["title"]:x for x in detail["sections"]}
        assert detail["state"]=="PARTIAL",detail
        accounting=sections["Resource attribution"]["facts"]
        assert int(accounting["TasksCurrent"])>=1
        assert int(accounting["MemoryCurrent"])>0
        assert "CPUUsageNSec" in accounting
        direct=ctl("show","-p","TasksCurrent","--value",name).stdout.strip()
        assert accounting["TasksCurrent"]==direct
        assert "basic.target" in sections["Dependencies / failure graph"]["facts"]["After"]
        assert sections["Activation and exit accounting"]["facts"]["InvocationID"]==current["InvocationID"]
        receipt["active"]={"tasks":accounting["TasksCurrent"],"memory":accounting["MemoryCurrent"],"cpu_ns":accounting["CPUUsageNSec"],"dependency":True}
        ctl("stop",name)
        path.write_text("[Unit]\nDescription=Disposable PM2 exit proof\n[Service]\nType=oneshot\nExecStart=/usr/bin/false\n")
        ctl("daemon-reload")
        assert ctl("start",name,check=False).returncode!=0
        failed=native.unit_records("user",[name])[name]
        token=native.unit_token("user",failed)
        assert token and failed["ActiveState"]=="failed"
        detail=native.service_detail(token)
        sections={x["title"]:x for x in detail["sections"]}
        exit=sections["Activation and exit accounting"]["facts"]
        assert exit["Result"]=="exit-code" and exit["ExecMainStatus"]=="1",exit
        assert exit["ExecMainStatus"]==ctl("show","-p","ExecMainStatus","--value",name).stdout.strip()
        history=sections["Activation history"]
        receipt["failure"]={"result":exit["Result"],"status":exit["ExecMainStatus"],"history_rows":len(history["rows"]),"history_state":history["state"]}
        assert history["rows"],"No accessible selected-unit journal evidence"
        assert len(history["rows"])<=64
        receipt["status"]="PASS"
    finally:
        ctl("stop",name,check=False)
        ctl("reset-failed",name,check=False)
        path.unlink(missing_ok=True)
        ctl("daemon-reload")
        receipt["cleanup"]=not path.exists() and ctl("is-active",name,check=False).returncode!=0
    assert receipt["cleanup"]
    print(json.dumps(receipt,sort_keys=True))
if __name__=="__main__":main()
