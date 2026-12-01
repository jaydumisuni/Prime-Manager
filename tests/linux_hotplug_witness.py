"""Operator-witnessed native USB/link/display transitions in one live window.

Run locally on KRATOS (not over a connection whose cable will be removed).
No device, interface, display or power writes. Physically attach/disconnect
and restore the chosen hardware while the native Manager window stays open.
"""
import argparse
import json
from pathlib import Path
import sys
import time
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"app/desktop"))
from manager import ManagerWindow, Gtk
from gi.repository import GLib

def read(path):
    try:return path.read_text().strip()
    except OSError:return None

def hardware(kind):
    """Independent direct sysfs observations; no Manager view data."""
    result={}
    if kind=="usb":
        for p in Path("/sys/bus/usb/devices").glob("*"):
            vendor=read(p/"idVendor")
            product=read(p/"idProduct")
            if vendor is not None and product is not None:
                result["USB:"+p.name]=[vendor,product]
    elif kind=="network":
        for p in Path("/sys/class/net").glob("*"):
            if p.name!="lo":
                result["Network:"+p.name]=[read(p/"carrier"),read(p/"operstate")]
    else:
        for p in Path("/sys/class/drm").glob("card*-*"):
            status=read(p/"status")
            if status is not None:result["Display:"+p.name]=[status]
    return result

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind",choices=("usb","network","display"))
    parser.add_argument("--seconds",type=int,default=120)
    args=parser.parse_args()
    if not 15<=args.seconds<=300:parser.error("Use a 15–300 second local witness window")
    kind=args.kind
    page={"usb":"Accessories","network":"Network","display":"Hardware"}[kind]
    prefix={"usb":"USB:","network":"Network:","display":"Display:"}[kind]
    keys={"usb":["Vendor","Product ID"],"network":["Carrier","State"],"display":["Connector state"]}[kind]
    window=ManagerWindow()
    receipt={"mode":"LIVE_NATIVE_HOTPLUG_WITNESS","kind":kind,"transitions":[],"status":"NOT_YET_PROVEN"}
    baseline=None
    changed=False
    last_receipt=None
    source=None
    deadline=time.monotonic()+args.seconds
    script="""(() => {
      if(!view||view.source.transport.kind!=='LINUX_NATIVE')return JSON.stringify(null);
      if(page!==PAGE)document.querySelector('[data-page="'+PAGE+'"]').click();
      const rows=view.pages[PAGE].rows.filter(r=>r.id.startsWith(PREFIX)&&r.id!=='Network:lo'&&(PREFIX!=='Display:'||r.detail['Connector state']!=null));
      return JSON.stringify({source:view.source.host,client:view.clientInstance,receipt:view.receivedAt,
       rows:Object.fromEntries(rows.map(r=>[r.id,KEYS.map(k=>r.detail[k]??null)]))});
    })()"""
    source_js=script.replace("PAGE",json.dumps(page)).replace("PREFIX",json.dumps(prefix)).replace("KEYS",json.dumps(keys))
    def stop():
        if not window.closed:window.window.destroy()
    def done(web,res,_):
        nonlocal baseline,changed,last_receipt,source
        try:
            value=json.loads(web.evaluate_javascript_finish(res).to_string())
            if value and value["receipt"]!=last_receipt:
                last_receipt=value["receipt"]
                identity=[value["source"],value["client"]]
                if source is not None and identity!=source:
                    raise ValueError("Source or Manager instance changed")
                # Skip racing samples; only accept exact independent agreement.
                observed=hardware(kind)
                if observed==value["rows"]:
                    if baseline is None:
                        source=identity;baseline=observed
                        receipt["source"]=identity
                        receipt["baseline"]=baseline
                        print("Baseline agreed. Physically change and restore "+kind+".",file=sys.stderr,flush=True)
                    elif observed!=baseline and not changed:
                        changed=True
                        receipt["transitions"].append({"receipt":last_receipt,"state":observed})
                        print("Change observed by Manager and sysfs; restore hardware.",file=sys.stderr,flush=True)
                    elif changed and observed==baseline:
                        receipt["transitions"].append({"receipt":last_receipt,"state":observed})
                        receipt["status"]="PASS"
                        stop();return
        except Exception as e:
            receipt["error"]=str(e);stop();return
        if time.monotonic()>=deadline:
            receipt["reason"]="Physical change and restoration were not both independently witnessed"
            stop();return
        GLib.timeout_add(300,poll)
    def poll():
        if window.closed:return False
        window.web.evaluate_javascript(source_js,-1,None,None,None,done,None)
        return False
    GLib.timeout_add(300,poll)
    Gtk.main()
    print(json.dumps(receipt,sort_keys=True))
    return 0 if receipt["status"]=="PASS" else 1
if __name__=="__main__":sys.exit(main())
