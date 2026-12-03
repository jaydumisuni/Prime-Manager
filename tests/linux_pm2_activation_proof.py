"""Real disposable systemd timer, path and socket controls; no existing unit effects."""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import uuid
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"app/providers"))
import linux_native as n

def main():
    stem="ttg-prime-manager-trigger-"+uuid.uuid4().hex
    root=Path.home()/".config/systemd/user"
    root.mkdir(parents=True,exist_ok=True)
    receipt={"host":n.socket.gethostname(),"checks":[]}
    files=[]
    def ctl(*args,check=True):
        return subprocess.run(["systemctl","--user","--no-ask-password",*args],check=check,capture_output=True,text=True,timeout=15)
    def put(name,body):
        path=root/name
        with path.open("x") as f:f.write(body)
        files.append(path)
    def current(name):
        v=n.unit_records("user",[name],n.TRIGGER_FIELDS)[name]
        token=n.activation_token("user",v)
        assert token,v
        return v,token
    def apply(name,op,expected,field):
        _,token=current(name)
        r=n.dispatch_action(token,op)
        assert r["result"]=="SUCCESS",r
        direct=ctl("show","-p",field,"--value",name).stdout.strip()
        assert direct==r["readback"]==expected,(r,direct)
        receipt["checks"].append({"type":name.rsplit(".",1)[-1],"operation":op,"readback":direct})
        return token
    def wait_for(path):
        deadline=time.monotonic()+10
        while not path.exists() and time.monotonic()<deadline:time.sleep(.1)
        assert path.exists(),str(path)
    with tempfile.TemporaryDirectory(prefix="pm2-trigger-") as tmp:
        base=Path(tmp); marker=base/"timer-fired"; watched=base/"watched"; pathmarker=base/"path-fired"; sock=base/"local.sock"
        timer=stem+".timer"; pathunit=stem+"-path.path"; socketunit=stem+"-socket.socket"
        try:
            put(stem+".service","[Service]\nType=oneshot\nExecStart=/usr/bin/touch "+str(marker)+"\n")
            put(timer,"[Timer]\nOnActiveSec=2s\nAccuracySec=100ms\n[Install]\nWantedBy=timers.target\n")
            put(stem+"-path.service","[Service]\nType=oneshot\nExecStart=/usr/bin/touch "+str(pathmarker)+"\nExecStart=/usr/bin/rm -- "+str(watched)+"\n")
            put(pathunit,"[Path]\nPathExists="+str(watched)+"\n[Install]\nWantedBy=paths.target\n")
            put(stem+"-socket.service","[Service]\nType=oneshot\nExecStart=/usr/bin/true\n")
            put(socketunit,"[Socket]\nListenStream="+str(sock)+"\n[Install]\nWantedBy=sockets.target\n")
            ctl("daemon-reload")
            for unit in (timer,pathunit,socketunit):
                old=apply(unit,"enable-activation","enabled","UnitFileState")
                assert n.dispatch_action(old,"start-activation")["result"]=="UNAVAILABLE"
                assert not marker.exists() and not pathmarker.exists() and not sock.exists()
                apply(unit,"disable-activation","disabled","UnitFileState")
            apply(timer,"start-activation","active","ActiveState")
            wait_for(marker)
            _,token=current(timer)
            detail=n.activation_detail(token)
            assert stem+".service" in detail["sections"][1]["facts"]["Triggers"]
            receipt["timer_fired"]=True
            apply(timer,"stop-activation","inactive","ActiveState")
            apply(pathunit,"start-activation","active","ActiveState")
            watched.touch()
            wait_for(pathmarker)
            receipt["path_fired"]=True
            apply(pathunit,"stop-activation","inactive","ActiveState")
            apply(socketunit,"start-activation","active","ActiveState")
            assert sock.is_socket()
            with socket.socket(socket.AF_UNIX) as client:
                client.settimeout(1)
                client.connect(str(sock))
            receipt["socket_connected"]=True
            apply(socketunit,"stop-activation","inactive","ActiveState")
            receipt["stale_token_rejected"]=True
            receipt["status"]="PASS"
        finally:
            for unit in (timer,pathunit,socketunit):
                ctl("disable","--",unit,check=False)
                ctl("stop","--",unit,check=False)
            for path in files:
                ctl("stop","--",path.name,check=False)
                ctl("reset-failed","--",path.name,check=False)
                path.unlink(missing_ok=True)
            ctl("daemon-reload")
            receipt["cleanup"]=all(not p.exists() for p in files) and all(ctl("is-active",u,check=False).returncode!=0 for u in (timer,pathunit,socketunit))
    assert receipt["cleanup"]
    print(json.dumps(receipt,sort_keys=True))
if __name__=="__main__":main()
