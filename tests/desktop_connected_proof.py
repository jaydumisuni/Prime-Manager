"""Exercise the actual native window, read helper and Unix HTTP transport.
The socket supplies explicitly synthetic contract fixtures, not a Prime OS boot.
"""
import http.server
import json
from pathlib import Path
import socketserver
import sys
import tempfile
import threading
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app/desktop"))
from manager import ManagerWindow, Gtk, Gdk
from gi.repository import GLib

scratch = tempfile.TemporaryDirectory(prefix="prime-manager-connected-")
host = "00000000-0000-4000-8000-000000000001"
interface = "prime.capability.v1"
scope = {"interface": interface, "interface_version": "1.0", "host_id": host, "generation_id": "fixture-g"}
observed = "2026-11-30T00:00:00Z"
totals = dict(total_bytes=1000, free_bytes=400, available_bytes=350, used_bytes=600, reserved_bytes=50)
responses = {
    "/v1/versions": {"interface": interface, "supported_versions": ["1.0"]},
    "/v1/host": {**scope, "host": {"host_id": host, "generation_id": "fixture-g", "host_arch": "x86_64", "hardware_graph_revision": 1}},
    "/v1/hardware": {**scope, "graph": {"schema": "prime.hardware-graph.v1", "revision": 1, "observed_at": observed,
        "inventory": {"host_arch": "x86_64", "cpu": {"logical_cpus": 16, "model": "Fixture CPU"}, "memory": {"total_bytes": 4096}, "firmware": {"bios_version": "fixture-fw"},
        "usb_devices": [{"kernel_name": "1-1", "product": "Fixture USB", "speed_mbps": "480"}]}}},
    "/v1/storage": {**scope, "inventory": {"schema": "prime.storage-inventory.v1", "observed_at": observed, "mounts": [
        {"mount_id": n, "mount_point": "/fixture/" + str(n), "filesystem_type": "ext4", "filesystem_key": "fs-" + str(n), "scope": "LOCAL_PHYSICAL", "capacity": totals}
        for n in range(1, 82)], "local_physical_totals": totals, "pressure": {"state": "NORMAL"}}},
    "/v1/health": {**scope, "status": "DEGRADED", "observed_at": observed},
    "/v1/capabilities": {**scope, "capabilities": [
        {"capability_id": "prime.system.status", "capability_version": "1.0.0", "availability": "AVAILABLE", "health": {"status": "HEALTHY"},
         "provider": {"generation_id": "fixture-g"}, "placement": {"host_id": host},
         "resources": {"schema": "prime.system-status.v1", "observed_at": observed, "network_links": [{"interface": "fixture-eth0", "wireless": False, "carrier": True, "oper_state": "up"}],
                       "power_supplies": [], "thermal_zones": []}},
        {"capability_id": "prime.generation.current", "capability_version": "1.0.0", "availability": "AVAILABLE", "health": {"status": "UNKNOWN"},
         "provider": {"generation_id": "fixture-g"}, "placement": {"host_id": host},
         "resources": {"state": "HEALTH_PROVING", "boot_attempts_remaining": 2}}
    ]}
}
requests = []
class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_args):
        pass
    def do_GET(self):
        requests.append((self.command, self.path, self.headers.get("Prime-Interface-Accept")))
        payload = responses.get(self.path)
        status = 200 if payload is not None else 404
        if self.path != "/v1/versions" and self.headers.get("Prime-Interface-Accept") != "1.0":
            status, payload = 400, {}
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
socket = str(Path(scratch.name) / "core.sock")
server = socketserver.UnixStreamServer(socket, Handler)
thread = threading.Thread(target=server.serve_forever, daemon=True)
thread.start()
result = {}
window = ManagerWindow(socket)
stage = 0
script = """(() => {
 const q=s=>document.querySelector(s);
 if(q('#online')?.textContent!=='CORE CONNECTED')return JSON.stringify({ready:false});
 if(!document.body.innerText.includes('HEALTH_PROVING'))throw Error('generation state');
 q('[data-page="Network"]').click();
 const headers=[...document.querySelectorAll('#inventory th button')].map(x=>x.textContent);
 if(headers.join(',')!=='Interface,Wireless,Carrier,Link state')throw Error('network labels');
 if(!q('#inventory').innerText.includes('fixture-eth0'))throw Error('link missing');
 q('[data-page="Storage"]').click();
 if(document.querySelectorAll('#inventory tbody tr').length!==80)throw Error('bounded rows');
 q('#inventory .row-select').focus();
 q('#inventory .row-select').dispatchEvent(new KeyboardEvent('keydown',{key:'End',bubbles:true}));
 if(document.activeElement!==q('#inventory .row-select'))throw Error('keyboard focus not retained');
 if(q('#inventory table').getAttribute('aria-rowcount')!=='82')throw Error('accessible virtual row count');
 if(document.querySelectorAll('#inventory tbody tr').length!==1)throw Error('last row unreachable');
 q('#inventory .row-select').click();
 if(!q('#inspect').innerText.includes('/fixture/81'))throw Error('selected row mismatch');
 const selectedId=selected,baseline=structuredClone(view);
 const expanded=structuredClone(view),r=expanded.pages.Storage.rows[0];
 expanded.pages.Storage.rows=Array.from({length:4096},(_,i)=>({...structuredClone(r),id:'virtual:'+i,cells:r.cells.map((c,j)=>j===0?{...c,value:'/large/'+i}:c)}));
 managerReceive(expanded);
 q('#search').focus();q('#search').value='/large/4095';q('#search').dispatchEvent(new Event('input'));
 if(document.querySelectorAll('#inventory .row-select').length!==1)throw Error('large inventory search');
 q('#search').value='';q('#search').dispatchEvent(new Event('input'));
 if(document.querySelectorAll('#inventory .row-select').length!==80)throw Error('large inventory DOM bound');
 q('#inventory .row-select').focus();q('#inventory .row-select').dispatchEvent(new KeyboardEvent('keydown',{key:'End',bubbles:true}));
 if(document.querySelectorAll('#inventory .row-select').length!==16)throw Error('last large window');
 if(!document.activeElement.textContent.includes('/large/4095'))throw Error('keyboard end of 4096 rows');
 managerReceive(baseline);
 if(!q('#inspect').innerText.includes('/fixture/81'))throw Error('historical selection recovery');
 q('#search').focus();q('#search').value='81';q('#search').dispatchEvent(new Event('input'));
 managerReceive(structuredClone(view));
 if(document.activeElement!==q('#search')||q('#search').value!=='81')throw Error('refresh search focus');
 const absent=structuredClone(view);absent.pages.Storage.rows=absent.pages.Storage.rows.filter(x=>x.id!==selectedId);
 managerReceive(absent);
 if(!q('#inspect').innerText.includes('Historical selection'))throw Error('tombstone absent');
 managerReceive(baseline);
 q('#pause').click();
 const ignored=structuredClone(view);ignored.pages.Storage.rows=[];
 managerReceive(ignored);
 if(view.pages.Storage.rows.length!==81)throw Error('pause replaced view');
 q('#copy-report').click();
 return JSON.stringify({ready:true,network_labels:true,generation_state:true,page_count:81,selected_row:true,keyboard_window:true,large_inventory_rows:4096,search_focus:true,historical_selection:true,pause_preserved:true});
})()"""
def finish():
    window.window.destroy()
def copied():
    try:
        value = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).wait_for_text()
        report=json.loads(value)
        assert report["schema"]=="manager.selection.report.v1"
        assert report["observation"]=="HISTORICAL"
        assert report["source"]["host"]==host and report["source"]["generation"]=="fixture-g"
        assert report["receipt"] and "/fixture/81" in json.dumps(report["facts"])
        result["json_report_clipboard"]=True
        event=Gdk.Event.new(Gdk.EventType.KEY_PRESS)
        event.keyval=Gdk.KEY_plus
        event.state=Gdk.ModifierType.CONTROL_MASK
        assert window.on_zoom_key(window.window,event)
        assert abs(window.web.get_zoom_level()-1.1)<.01
        event.keyval=Gdk.KEY_0
        assert window.on_zoom_key(window.window,event)
        assert window.web.get_zoom_level()==1.0
        result["native_zoom"]=True
        result["mode"] = "CONTRACT_FIXTURE_CONNECTED"
        if not requests or any(m != "GET" or (p != "/v1/versions" and v != "1.0") for m,p,v in requests):
            raise ValueError("unexpected source request")
        result["read_only_requests"] = len(requests)
    except Exception as e:
        result["error"] = str(e)
    if result.get("error"):
        finish()
    else:
        window.web.evaluate_javascript("document.querySelector('#copy-detail').click(); true;", -1, None, None, None, copied_detail_start, None)
    return False

def copied_detail_start(web,res,_):
    try:
        assert web.evaluate_javascript_finish(res).to_boolean()
        GLib.timeout_add(300,copied_detail)
    except Exception as e:
        result["error"]=str(e)
        finish()

def copied_detail():
    try:
        value=Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).wait_for_text()
        assert value and "/fixture/81" in value and "fixture-g" in value and "PAUSED DISPLAY" in value
        result["clipboard"]=True
    except Exception as e:
        result["error"]=str(e)
    finish()
    return False

def done(web, res, _data):
    try:
        data = json.loads(web.evaluate_javascript_finish(res).to_string())
        if data["ready"]:
            result.update(data)
            GLib.timeout_add(300, copied)
        else:
            GLib.timeout_add(200, poll)
    except Exception as e:
        result["error"] = str(e)
        finish()
def poll():
    window.web.evaluate_javascript(script, -1, None, None, None, done, None)
    return False
def deadline():
    result["error"] = "native connected proof deadline"
    finish()
    return False
GLib.timeout_add(300, poll)
GLib.timeout_add_seconds(15, deadline)
try:
    Gtk.main()
finally:
    server.shutdown()
    server.server_close()
    thread.join(timeout=2)
    scratch.cleanup()
print(json.dumps(result, sort_keys=True))
sys.exit(0 if result.get("clipboard") and not result.get("error") else 1)
