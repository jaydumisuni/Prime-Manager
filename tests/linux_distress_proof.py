"""Bounded real native collection during disposable CPU, memory and I/O load.

No machine-wide OOM, filesystem filling, link changes or unbounded stress.
Two concurrent readers see the same host while a short-lived user unit runs.
"""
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

WORKER=r"""
import os,sys,time
from pathlib import Path
root=Path(sys.argv[1])
memory=bytearray(64*1024*1024)
for i in range(0,len(memory),4096):memory[i]=1
(root/'ready').touch()
end=time.monotonic()+18
with (root/'io').open('wb') as f:
 for _ in range(8):
  f.write(memory[:1024*1024])
 f.flush();os.fsync(f.fileno())
while time.monotonic()<end and not (root/'stop').exists():
 for i in range(25000):i*i
"""

def main():
    name="ttg-prime-manager-distress-"+uuid.uuid4().hex+".service"
    receipt={"host":native.socket.gethostname(),"unit":name,"source_scope":"DISPOSABLE_BOUNDED_LOAD"}
    def ctl(*a,check=True):
        return subprocess.run(["systemctl","--user","--no-ask-password",*a],check=check,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=15)
    with tempfile.TemporaryDirectory(prefix="prime-manager-distress-") as d:
        root=Path(d)
        readers=[]
        try:
            subprocess.run(["systemd-run","--user","--unit",name,"--property=CPUQuota=25%","--property=MemoryMax=128M",
                "--property=TasksMax=8","--property=MemoryAccounting=yes","--property=CPUAccounting=yes",
                sys.executable,"-c",WORKER,d],check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=15)
            deadline=time.monotonic()+8
            while not (root/'ready').exists() and time.monotonic()<deadline:time.sleep(.05)
            assert (root/'ready').exists()
            unit=native.unit_records("user",[name])[name]
            group=native.group_path(unit)
            assert group
            memory=int(native.read(group/"memory.current"))
            assert memory>=64*1024*1024
            start=time.monotonic()
            for _ in range(2):
                readers.append(subprocess.Popen(["node",str(ROOT/"app/providers/linux-read.mjs")],stdout=subprocess.PIPE,stderr=subprocess.PIPE))
            views=[]
            for p in readers:
                raw,err=p.communicate(timeout=25)
                assert p.returncode==0,err.decode()
                view=json.loads(raw)
                assert view["source"]["transport"]["kind"]=="LINUX_NATIVE"
                assert any(name in r["cells"][0]["value"] for r in view["pages"]["Services"]["rows"])
                views.append({"host":view["source"]["host"],"processes":len(view["pages"]["Processes"]["rows"])})
            assert views[0]["host"]==views[1]["host"]
            assert (root/"io").stat().st_size==8*1024*1024
            cpu=dict(line.split(None,1) for line in native.read(group/"cpu.stat").splitlines())
            assert int(cpu["nr_throttled"])>0
            receipt.update(status="PASS",readers=views,elapsed_seconds=round(time.monotonic()-start,3),
                memory_current=memory,temporary_io_bytes=8*1024*1024,cpu_throttled_periods=int(cpu["nr_throttled"]))
        finally:
            for p in readers:
                if p.poll() is None:p.kill();p.wait(timeout=3)
            (root/'stop').touch()
            ctl("stop","--",name,check=False)
            ctl("reset-failed","--",name,check=False)
            receipt["unit_inactive"]=ctl("is-active",name,check=False).returncode!=0
    receipt["cleanup"]=not root.exists() and receipt["unit_inactive"]
    assert receipt["cleanup"]
    print(json.dumps(receipt,sort_keys=True))

if __name__=="__main__":main()
