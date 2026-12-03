"""Resource input/readback contract and opt-in live proof on an isolated user unit."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import uuid
from unittest.mock import patch

sys.dont_write_bytecode=True
spec=importlib.util.spec_from_file_location("linux_native",Path(__file__).resolve().parents[1]/"app/providers/linux_native.py")
native=importlib.util.module_from_spec(spec)
spec.loader.exec_module(native)

class ResourceContract(unittest.TestCase):
    def test_native_typed_values(self):
        self.assertEqual(native.resource_request("CPUQuota","25"),("25%",25))
        self.assertEqual(native.resource_request("MemoryMax","max"),("infinity","max"))
        self.assertEqual(native.resource_request("TasksMax","64"),("64",64))
        self.assertEqual(native.resource_request("AllowedCPUs","0-2,5"),("0-2,5",{0,1,2,5}))
        for k,v in [("ExecStart","sleep"),("CPUWeight","0"),("CPUQuota","1%; echo"),("TasksMax","0"),
                    ("MemoryMax","-1"),("AllowedCPUs","5-2"),("AllowedCPUs","1-99999"),
                    ("IOReadBandwidthMax","/etc/passwd 10")]:
            with self.subTest(key=k,value=v),self.assertRaises(ValueError):
                native.resource_request(k,v)
    def test_runtime_duration_typed_contract(self):
        self.assertEqual(native.runtime_request("2"),("2s","2000000"))
        self.assertEqual(native.runtime_request("max"),("infinity","18446744073709551615"))
        for value in ("0","-1","1.5","1s","1;false","99999999999999"):
            with self.assertRaises(ValueError):native.runtime_request(value)

    def test_runtime_editor_capability_and_dispatch_guard(self):
        old="     --drop-in=NAME      Edit unit files\n"
        new=old+"     --stdin             Read new contents\n"
        for help_text,expected in ((old,False),(new,True),(None,False),("--stdin text only",False)):
            with patch.object(native,"command",return_value=help_text):
                self.assertEqual(native.runtime_editor_supported(),expected)
        with patch.object(native,"runtime_editor_supported",return_value=False),patch.object(native.subprocess,"run") as run:
            result=native.runtime_duration_action("fixture","3")
            self.assertEqual(result["result"],"UNAVAILABLE")
            run.assert_not_called()

    def test_runtime_editor_inventory_capability(self):
        def command(args,timeout=2):
            return "fixture.service loaded inactive dead Fixture" if "list-units" in args else ""
        facts={"Id":"fixture.service","Type":"exec","RuntimeMaxUSec":"infinity"}
        for supported in (False,True):
            with patch.object(native,"command",side_effect=command),patch.object(native,"unit_records",return_value={"fixture.service":facts.copy()}),patch.object(native,"unit_token",return_value="fixture"),patch.object(native,"runtime_editor_supported",return_value=supported) as probe:
                services,_,_=native.systemd_inventory()
            self.assertEqual(probe.call_count,1)
            for svc in services:
                self.assertEqual(any(x["property"]=="RuntimeMaxSec" for x in svc.get("resource_choices",[])),supported)

    def test_runtime_override_ownership(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); managed=root/"fixture.service.d"/native.RUNTIME_DROPIN
            managed.parent.mkdir()
            values={"DropInPaths":""}
            self.assertTrue(native.runtime_override_owned(values,managed))
            managed.write_text("[Service]\nExecStart=/usr/bin/false\n")
            self.assertFalse(native.runtime_override_owned(values,managed))
            values["DropInPaths"]=str(managed)
            self.assertFalse(native.runtime_override_owned(values,managed))
            managed.write_text(native.RUNTIME_HEADER+"\n[Service]\nRuntimeMaxSec=3s\n")
            self.assertTrue(native.runtime_override_owned(values,managed))
            inherited=root/"service.d"/native.RUNTIME_DROPIN
            self.assertFalse(native.runtime_override_owned({"DropInPaths":str(inherited)},managed))
            managed.unlink()
            managed.symlink_to(inherited)
            self.assertFalse(native.runtime_override_owned(values,managed))

    def test_kernel_readback_not_command_success(self):
        self.assertTrue(native.resource_matches("CPUQuota",25,"25000 100000"))
        self.assertFalse(native.resource_matches("CPUQuota",25,"max 100000"))
        self.assertTrue(native.resource_matches("MemoryMax",native.PAGE*32,str(native.PAGE*32)))
        self.assertFalse(native.resource_matches("MemoryMax",native.PAGE*32,"max"))
        self.assertTrue(native.resource_matches("AllowedCPUs",{0,1,2,5},"0-2,5"))
        self.assertTrue(native.resource_matches("IOWeight",100,"default 100\n8:0 50"))
        self.assertTrue(native.resource_matches("IOReadBandwidthMax",("8:0","1024"),"8:0 rbps=1024 wbps=max riops=max wiops=max"))

def live_proof():
    # No existing service is edited. Every test artifact is scoped to this UUID.
    name="ttg-prime-manager-proof-"+uuid.uuid4().hex+".service"
    root=Path.home()/".config/systemd/user"
    root.mkdir(parents=True,exist_ok=True)
    definition=root/name
    runtime=Path(os.environ.get("XDG_RUNTIME_DIR",f"/run/user/{os.getuid()}"))
    own_dirs=[root/(name+".d"),root.parent/"user.control"/(name+".d"),
              runtime/"systemd/user.control"/(name+".d"),runtime/"systemd/user"/(name+".d")]
    assert all(not p.exists() for p in [definition,*own_dirs])
    def ctl(*args,check=True):
        return subprocess.run(["systemctl","--user","--no-ask-password",*args],check=check,
                              stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,timeout=18)
    def current():
        v=native.unit_records("user",[name]).get(name,{})
        token=native.unit_token("user",v)
        if not token:
            raise RuntimeError("Disposable unit unavailable: "+str(v))
        return v,token
    def action(op):
        _,token=current()
        result=native.service_action(token,op)
        assert result["result"]=="SUCCESS",result
        return {"operation":op,"result":result["result"],"reason":result["reason"]}
    receipt={"unit":name,"host":native.socket.gethostname(),"boot":native.boot(),"lifecycle":[],"resource":[],"unavailable":[]}
    try:
        with definition.open("x") as f:
            f.write("[Unit]\nDescription=Disposable Prime Manager native proof\n[Service]\nExecStart=/usr/bin/sleep 180\nCPUAccounting=yes\nMemoryAccounting=yes\nTasksAccounting=yes\nTimeoutStopSec=5\n[Install]\nWantedBy=default.target\n")
        ctl("daemon-reload")
        for op in ("enable-service","disable-service","start-service"):
            receipt["lifecycle"].append(action(op))
        values={"CPUWeight":"137","CPUQuota":"25","MemoryHigh":str(96*1024*1024),"MemoryMax":str(128*1024*1024),
                "MemorySwapMax":str(64*1024*1024),"TasksMax":"32"}
        # Controller availability differs by host and cgroup delegation.
        unit,token=current()
        _,choices=native.group_facts(unit)
        available={x["property"] for x in choices}
        receipt["controllers"]=(native.read(native.group_path(unit).parent/"cgroup.controllers") or "").split()
        if "AllowedCPUs" in available:
            effective=native.read(native.group_path(unit)/"cpuset.cpus.effective")
            if effective:
                values["AllowedCPUs"]=str(min(native.cpus(effective)))
        if "IOWeight" in available:
            values["IOWeight"]="137"
        for key,val in values.items():
            if key not in available:
                receipt["unavailable"].append({"property":key,"reason":"controller not delegated to disposable user service"})
                continue
            unit,token=current()
            result=native.resource_action(token,key,val)
            assert result["result"]=="SUCCESS",result
            actual=native.read(native.group_path(unit)/native.RESOURCE_FIELDS[key][1])
            expected=native.resource_request(key,val)[1]
            assert native.resource_matches(key,expected,actual),result
            receipt["resource"].append({**result,"independent_readback":actual})
        for key in native.RESOURCE_FIELDS:
            if key not in values:
                receipt["unavailable"].append({"property":key,"reason":"controller unavailable or no disposable physical block target selected"})
        # Required baseline for a Linux cgroup-v2 host.
        assert {"CPUWeight","CPUQuota","MemoryMax","TasksMax"}<={r["property"] for r in receipt["resource"]},receipt
        unit,token=current()
        if (native.group_path(unit)/"cgroup.freeze").exists():
            for op in ("freeze-service","thaw-service"):
                receipt["lifecycle"].append(action(op))
        unit,token=current()
        assert native.resource_action(token,"ExecStart","/bin/false")["result"]=="UNAVAILABLE"
        stale=token
        receipt["lifecycle"].append(action("restart-service"))
        assert native.resource_action(stale,"TasksMax","64")["result"]=="UNAVAILABLE"
        receipt["stale_target_rejected"]=True
        receipt["lifecycle"].append(action("stop-service"))
        receipt["status"]="PASS"
    finally:
        ctl("disable","--",name,check=False)
        ctl("stop","--",name,check=False)
        ctl("reset-failed","--",name,check=False)
        definition.unlink(missing_ok=True)
        for p in own_dirs:
            if p.is_dir() and not p.is_symlink():
                shutil.rmtree(p)
        ctl("daemon-reload")
        receipt["cleanup"]=not definition.exists() and all(not p.exists() for p in own_dirs)
    assert receipt["cleanup"],receipt
    print(json.dumps(receipt,ensure_ascii=True,sort_keys=True))

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--live",action="store_true")
    args=parser.parse_args()
    if args.live:
        live_proof()
    else:
        unittest.main(argv=[sys.argv[0]])
