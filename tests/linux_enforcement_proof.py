"""Bounded real CPU quota and task-limit enforcement on a disposable user unit."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"app/providers"))
import linux_native as native

WORKER=r"""
import json, threading, time
from pathlib import Path
import sys
root=Path(sys.argv[1])
deadline=time.monotonic()+25
while not (root/'go').exists() and time.monotonic()<deadline: time.sleep(.05)
if not (root/'go').exists(): raise SystemExit(2)
end=time.monotonic()+2
n=0
while time.monotonic()<end: n+=1
gate=threading.Event()
threads=[]
rejected=False
for _ in range(12):
    t=threading.Thread(target=gate.wait,args=(5,))
    try: t.start();threads.append(t)
    except RuntimeError: rejected=True;break
(root/'result').write_text(json.dumps({'work':n,'threads_started':len(threads),'thread_limit_rejected':rejected}))
gate.set()
for t in threads:t.join()
deadline=time.monotonic()+10
while not (root/'stop').exists() and time.monotonic()<deadline:time.sleep(.1)
"""

def facts(path):
    return {k:int(v) for k,v in (line.split() for line in path.read_text().splitlines())}
def main():
    name="ttg-prime-manager-enforce-"+uuid.uuid4().hex+".service"
    runtime=Path(os.environ.get("XDG_RUNTIME_DIR",f"/run/user/{os.getuid()}"))
    dirs=[runtime/"systemd/user.control"/(name+".d"),runtime/"systemd/user"/(name+".d")]
    assert all(not p.exists() for p in dirs)
    receipt={"unit":name,"host":native.socket.gethostname()}
    def ctl(*a,check=True):
        return subprocess.run(["systemctl","--user","--no-ask-password",*a],check=check,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=15)
    with tempfile.TemporaryDirectory(prefix="prime-manager-enforce-") as d:
        root=Path(d)
        try:
            subprocess.run(["systemd-run","--user","--unit",name,"--property=CPUAccounting=yes","--property=TasksAccounting=yes",
                            "/usr/bin/python3","-c",WORKER,d],check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=15)
            for key,value in (("CPUQuota","25"),("TasksMax","4")):
                unit=native.unit_records("user",[name])[name]
                token=native.unit_token("user",unit)
                result=native.resource_action(token,key,value)
                assert result["result"]=="SUCCESS",result
                receipt[key]=result["readback"]
            group=native.group_path(unit)
            assert native.read(group/"pids.max")=="4"
            assert native.resource_matches("CPUQuota",25,native.read(group/"cpu.max"))
            before=facts(group/"cpu.stat")
            pids_before=facts(group/"pids.events")
            (root/"go").touch()
            deadline=time.monotonic()+10
            while not (root/"result").exists() and time.monotonic()<deadline:
                time.sleep(.05)
            worker=json.loads((root/"result").read_text())
            after=facts(group/"cpu.stat")
            pids_after=facts(group/"pids.events")
            assert worker["work"]>0 and worker["thread_limit_rejected"],worker
            assert worker["threads_started"]<=3,worker
            assert after["nr_throttled"]>before["nr_throttled"],(before,after)
            assert pids_after["max"]>pids_before["max"],(pids_before,pids_after)
            receipt.update(status="PASS",cpu_throttled_periods=after["nr_throttled"]-before["nr_throttled"],
                           task_limit_rejections=pids_after["max"]-pids_before["max"],worker=worker)
        finally:
            (root/"stop").touch()
            ctl("stop","--",name,check=False)
            ctl("reset-failed","--",name,check=False)
            for p in dirs:
                if p.is_dir() and not p.is_symlink():shutil.rmtree(p)
            ctl("daemon-reload")
            receipt["cleanup"]=all(not p.exists() for p in dirs)
    assert receipt["cleanup"]
    print(json.dumps(receipt,sort_keys=True))
if __name__=="__main__":main()
