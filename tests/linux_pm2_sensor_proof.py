"""Selected native sensor readback, no machine mutation or stress workload."""
import json
from pathlib import Path
import sys
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"app/providers"))
import linux_native as n

def main():
    hardware,accessories,_,power=n.devices()
    rows=[]
    for item in power+accessories+hardware:
        kind=item["kind"]
        if kind not in {"Hwmon","CPU","Power supply","USB","PCI"}:continue
        target=item.get("detail_target")
        if not target:continue
        if kind=="CPU" and item["id"]!="CPU:cpu0":continue
        if kind=="PCI" and item.get("driver")!="i915":continue
        if kind=="USB" and item["id"].startswith("USB:usb"):continue
        if kind=="Hwmon" and item["facts"].get("Sensor driver") not in {"coretemp","hp","nvme"}:continue
        _,name,path,_=n.device_detail_path(target)
        result=n.device_detail(target)
        assert result["state"]=="PARTIAL",result
        primary=result["sections"][0]["facts"]
        if kind=="CPU":
            for k,v in result["sections"][1]["facts"].items():
                now=n.numeric_observation(path/"thermal_throttle"/k)
                assert now is not None and int(now)>=int(v),(k,v,now)
        if kind=="USB":
            assert primary["Device number"]==n.read(path/"devnum",128)
            assert primary["Negotiated speed (Mb/s)"]==n.read(path/"speed",128)
        if kind=="PCI":
            assert primary["Bound driver"]=="i915"
        if kind=="Hwmon":
            assert primary["Sensor driver"]==n.read(path/"name",128)
            for row in result["sections"][1]["rows"]:
                assert (path/(row["id"]+"_input")).is_file()
        # Keep only mechanical evidence, not unrelated device personal metadata.
        rows.append({"kind":kind,"name":name,"sections":result["sections"]})
    assert any(x["kind"]=="CPU" and x["sections"][1]["facts"] for x in rows)
    assert any(x["kind"]=="Hwmon" and x["sections"][1]["rows"] for x in rows)
    assert any(x["kind"]=="USB" for x in rows)
    print(json.dumps({"status":"PASS","host":n.socket.gethostname(),"scope":"SELECTED_NATIVE_READ_ONLY",
                      "devices":rows,"battery_present":any(x["kind"]=="Power supply" for x in power),
                      "fan_rpm_reported":any(r["values"]["Unit"]=="RPM" for x in rows if x["kind"]=="Hwmon" for r in x["sections"][1]["rows"])},sort_keys=True))
if __name__=="__main__":main()
