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
        events=sections["Memory pressure / OOM evidence"]["facts"]
        group=native.group_path(current)
        assert group is not None
        direct_events=dict(line.split() for line in (group/"memory.events").read_text().splitlines())
        assert events["memory.events oom_kill"]==direct_events["oom_kill"]
        receipt["active"]={"tasks":accounting["TasksCurrent"],"memory":accounting["MemoryCurrent"],"cpu_ns":accounting["CPUUsageNSec"],"dependency":True,"oom_kills":events["memory.events oom_kill"]}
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
        exits=[r["values"] for r in history["rows"] if r["values"].get("Exit code")=="exited" and r["values"].get("Exit status")=="1"]
        assert exits and any(r["Reported unit"]==name for r in exits),history
        receipt["failure"]["structured_exit_events"]=len(exits)
        # A new disposable activation has its own local 32 MiB cgroup and
        # no swap. Do not allocate or stress memory outside that scope.
        ctl("reset-failed",name,check=False)
        path.write_text("[Unit]\nDescription=Disposable PM2 scoped OOM proof\n[Service]\nType=exec\nMemoryAccounting=yes\nMemoryMax=32M\nMemorySwapMax=0\nOOMPolicy=stop\nExecStart=/usr/bin/python3 -c 'x=bytearray(64*1024*1024)'\n")
        ctl("daemon-reload")
        ctl("start",name,check=False)
        deadline=time.monotonic()+8
        while time.monotonic()<deadline:
            failed=native.unit_records("user",[name]).get(name,{})
            if failed.get("ActiveState")=="failed":break
            time.sleep(.1)
        assert failed.get("Result")=="oom-kill",failed
        detail=native.service_detail(native.unit_token("user",failed))
        sections={x["title"]:x for x in detail["sections"]}
        oom=sections["Memory pressure / OOM evidence"]["facts"]
        assert oom["Service result"]=="oom-kill",oom
        assert ctl("show","-p","Result","--value",name).stdout.strip()=="oom-kill"
        receipt["oom"]={"result":oom["Service result"],"policy":oom["OOM policy"],"scope":"disposable service memory limit"}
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
