"""Live same-name definition replacement and restart rejection on a disposable unit."""
import json
from pathlib import Path
import subprocess
import sys
import uuid
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"app/providers"))
import linux_native as native

def main():
    name="ttg-prime-manager-definition-"+uuid.uuid4().hex+".service"
    root=Path.home()/".config/systemd/user"
    root.mkdir(parents=True,exist_ok=True)
    file=root/name
    assert not file.exists()
    def ctl(*args,check=True):
        return subprocess.run(["systemctl","--user","--no-ask-password",*args],check=check,
            capture_output=True,text=True,timeout=15)
    def facts():
        return native.unit_records("user",[name])[name]
    receipt={"host":native.socket.gethostname(),"unit":name}
    try:
        with file.open("x") as f:
            f.write("[Unit]\nDescription=Disposable definition A\n[Service]\nExecStart=/usr/bin/sleep 90\n")
        ctl("daemon-reload")
        ctl("start",name)
        before=facts()
        old=native.unit_token("user",before)
        assert old and before["InvocationID"]
        file.write_text("[Unit]\nDescription=Disposable definition B\n[Service]\nExecStart=/usr/bin/sleep 120\n")
        ctl("daemon-reload")
        after=facts()
        current=native.unit_token("user",after)
        assert current and current!=old and before["InvocationID"]==after["InvocationID"]
        stale=native.service_action(old,"restart-service")
        assert stale["result"]=="UNAVAILABLE",stale
        assert facts()["InvocationID"]==before["InvocationID"]
        result=native.service_action(current,"restart-service")
        assert result["result"]=="SUCCESS",result
        restarted=facts()
        assert restarted["InvocationID"]!=before["InvocationID"]
        assert native.service_action(current,"stop-service")["result"]=="UNAVAILABLE"
        # A fresh independently observed target may be stopped.
        assert native.service_action(native.unit_token("user",restarted),"stop-service")["result"]=="SUCCESS"
        receipt.update(status="PASS",definition_changed=True,invocation_unchanged_until_restart=True,
                       stale_definition_rejected=True,stale_activation_rejected=True,fresh_restart_observed=True)
    finally:
        ctl("stop",name,check=False)
        ctl("reset-failed",name,check=False)
        file.unlink(missing_ok=True)
        ctl("daemon-reload")
        receipt["cleanup"]=not file.exists() and ctl("is-active",name,check=False).returncode!=0
    assert receipt["cleanup"]
    print(json.dumps(receipt,sort_keys=True))
if __name__=="__main__":main()
