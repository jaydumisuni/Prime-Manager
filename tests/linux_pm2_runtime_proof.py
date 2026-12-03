"""Definition-scoped RuntimeMaxSec with actual enforcement on a disposable unit."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import uuid
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"app/providers"))
import linux_native as n

def main():
    name="ttg-prime-manager-duration-"+uuid.uuid4().hex+".service"
    root=Path.home()/".config/systemd/user"
    root.mkdir(parents=True,exist_ok=True)
    path=root/name
    runtime=Path(os.environ.get("XDG_RUNTIME_DIR",f"/run/user/{os.getuid()}"))/"systemd/user"/(name+".d")
    dropin=runtime/n.RUNTIME_DROPIN
    assert not path.exists() and not runtime.exists()
    receipt={"host":n.socket.gethostname(),"unit":name}
    def ctl(*args,check=True):
        return subprocess.run(["systemctl","--user","--no-ask-password",*args],check=check,capture_output=True,text=True,timeout=15)
    def current():
        v=n.unit_records("user",[name])[name]
        token=n.unit_token("user",v)
        assert token,v
        return v,token
    try:
        with path.open("x") as f:f.write("[Service]\nType=exec\nExecStart=/usr/bin/sleep 60\n")
        ctl("daemon-reload")
        before,token=current()
        assert before["ActiveState"]=="inactive"
        result=n.dispatch_action(token,"set-resource","RuntimeMaxSec","3")
        assert result["result"]=="SUCCESS",result
        after,new=current()
        assert after["ActiveState"]=="inactive" and before["InvocationID"]==after["InvocationID"]
        assert token!=new
        assert n.dispatch_action(token,"set-resource","RuntimeMaxSec","max")["result"]=="UNAVAILABLE"
        assert dropin.is_file()
        assert n.runtime_readback("user",name)=="3000000"
        started=time.monotonic()
        assert n.dispatch_action(new,"start-service")["result"]=="SUCCESS"
        deadline=started+15
        while time.monotonic()<deadline:
            facts,_=current()
            if facts["ActiveState"]=="failed":break
            time.sleep(.15)
        assert facts["ActiveState"]=="failed" and facts["Result"]=="timeout",facts
        receipt["duration_enforced"]={"elapsed_seconds":round(time.monotonic()-started,3),"result":facts["Result"],"readback":result["readback"]}
        ctl("reset-failed","--",name)
        before,new=current()
        result=n.dispatch_action(new,"set-resource","RuntimeMaxSec","max")
        assert result["result"]=="SUCCESS",result
        assert n.runtime_readback("user",name)=="18446744073709551615"
        after,_=current()
        assert after["ActiveState"]==before["ActiveState"] and after["InvocationID"]==before["InvocationID"]
        receipt.update(status="PASS",no_implicit_start_or_restart=True,stale_token_rejected=True,cleared_limit=result["readback"])
    finally:
        ctl("stop","--",name,check=False)
        ctl("reset-failed","--",name,check=False)
        dropin.unlink(missing_ok=True)
        if runtime.exists():runtime.rmdir()
        path.unlink(missing_ok=True)
        ctl("daemon-reload")
        receipt["cleanup"]=not path.exists() and not runtime.exists() and ctl("is-active",name,check=False).returncode!=0
    assert receipt["cleanup"]
    print(json.dumps(receipt,sort_keys=True))
if __name__=="__main__":main()
