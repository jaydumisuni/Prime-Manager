"""Real GTK/JS desktop with synthetic native snapshots; no host effects."""
import json
from pathlib import Path
import subprocess
import sys
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"app/desktop"))
from manager import ManagerWindow,Gtk
from gi.repository import GLib

# Actual native projection, not a fabricated desktop substitute.
projection=r"""
import fs from 'node:fs';
import {nativeView} from './app/providers/linux-view.mjs';
const matrix=JSON.parse(fs.readFileSync('docs/PM0_UI_AUTHORITY_MATRIX.json'));
const s={schema:'manager.native.linux.v1',boot:'fixture-boot',machine_id:'fixture-host',hostname:'fixture',os:'Linux',kernel:'fixture',architecture:'x86_64',clock_ticks:100,monotonic_ns:'1000',cpu:{},memory_kib:{},processes:[],process_coverage:'PARTIAL',services:[],activation:[],service_coverage:{},hardware:[],accessories:[],network:[],power:[],mounts:[],disk_sectors:{}};
const device=(id,label,kind,instance,facts)=>({id,label,kind,instance,facts});
s.accessories=[device('USB:2-7','Fixture USB','USB','usb-1',{'Vendor':'152d','Product ID':'0583'})];
s.network=[device('Network:eth0','eth0','Network','net-1',{Carrier:'1',State:'up'})];
s.hardware=[device('Display:card1-HDMI-A-1','card1-HDMI-A-1','Display','connector-1',{'Connector state':'connected'})];
s.services=[{id:'service:user:test.service',name:'test.service',scope:'user',load:'loaded',active:'active',sub:'running',target:'service:fixture:user:test.service:revision1',facts:{MainPID:'42'}}];
s.processes=[{id:'process:fixture:42:1',pid:42,ppid:1,start:'1',ticks:'100',rss:'1000',virtual:'2000',sampled_ns:'1000',name:'worker',state:'S',action_revision:'a'.repeat(64)}];
const v=nativeView(matrix,s);
v.clientInstance='fixture-client';
v.receivedAt='2026-12-03T00:00:00Z';
console.log(JSON.stringify(v));
"""
base=json.loads(subprocess.check_output(["node","--input-type=module","-e",projection],cwd=ROOT,timeout=15))
class FixtureWindow(ManagerWindow):
    # Accept no host operation; refreshes are driven only by synthetic snapshots.
    def on_message(self,manager,message):
        if message.get_js_value().to_string().startswith("copy:"):
            super().on_message(manager,message)
        else:
            self.requests.append(message.get_js_value().to_string())
    def __init__(self):
        self.requests=[]
        super().__init__(backend="linux")

window=FixtureWindow()
result={}
script=r"""(() => {
 if(typeof managerReceive!=='function'||typeof nav!=='function')return JSON.stringify({ready:false});
 const base=BASE, q=s=>document.querySelector(s);
 let clock=1000n;
 const checks={};
 const apply=(p=base,change=()=>{})=>{const v=structuredClone(p);clock+=1000n;v.nativeSample.clock=String(clock);v.receivedAt='fixture-receipt-'+clock;change(v);managerReceive(v);return v;};
 const choose=(pageName,id)=>{q('[data-page="'+pageName+'"]').click();const r=[...document.querySelectorAll('#inventory tr[data-identity]')].find(x=>x.dataset.identity===id);if(!r)throw Error('row missing '+id);r.querySelector('.row-select').click();};
 const check=(key,value)=>{checks[key]=Boolean(value);};
 apply();
 choose('Accessories','USB:2-7');
 apply(base,v=>{v.pages.Accessories.rows=[];});
 check('usb-removal-tombstone',q('#inspect').innerText.includes('Historical selection'));
 apply(base,v=>{v.pages.Accessories.rows[0].sourceInstance='usb-2';v.pages.Accessories.rows[0].detail['Product ID']='9999';});
 check('usb-replacement-clears-selection',selected===null&&!q('#inspect').innerText.includes('0583'));
 choose('Accessories','USB:2-7');
 check('usb-replacement-fresh-selection',q('#inspect').innerText.includes('9999'));
 apply(base,v=>{v.pages.Accessories.rows[0].sourceInstance=null;});
 check('unknown-device-identity-clears',selected===null);
 apply();
 choose('Network','Network:eth0');
 apply(base,v=>{const r=v.pages.Network.rows[0];r.detail.Carrier='0';r.detail.State='down';r.cells[2].value='0';r.cells[3].value='down';});
 check('ethernet-down-retains-instance',selected==='Network:eth0'&&q('#inspect').innerText.includes('down'));
 apply();
 check('ethernet-restoration-retains-instance',selected==='Network:eth0'&&q('#inspect').innerText.includes('up'));
 choose('Hardware','Display:card1-HDMI-A-1');
 apply(base,v=>{v.pages.Hardware.rows[0].detail['Connector state']='disconnected';});
 check('display-disconnect-visible',selected==='Display:card1-HDMI-A-1'&&q('#inspect').innerText.includes('disconnected'));
 apply();
 check('display-restore-visible',selected==='Display:card1-HDMI-A-1'&&q('#inspect').innerText.includes('connected'));
 choose('Services','service:user:test.service');
 const priorTarget=view.pages.Services.rows[0].nativeTarget;
 nativeDetails.set(priorTarget,[{title:'Old detail',state:'PARTIAL',facts:{Old:'old activation'}}]);
 apply(base,v=>{v.pages.Services.rows[0].nativeTarget='service:fixture:user:test.service:revision2';});
 check('service-activation-replacement-clears',selected===null&&!q('#inspect [data-native]')&&!nativeDetails.has(priorTarget));
 choose('Processes','process:fixture:42:1');
 const proc=view.pages.Processes.rows[0].nativeTarget;
 nativeDetails.set(proc,[{title:'Old detail',state:'PARTIAL',facts:{Old:'old image'}}]);
 apply(base,v=>{v.pages.Processes.rows[0].nativeRevision='b'.repeat(64);});
 check('process-image-replacement-clears',selected===null&&!q('#inspect [data-native]')&&!nativeDetails.has(proc));
 apply();
 choose('Processes','process:fixture:42:1');
 nativeDetails.set(proc,[{title:'Old detail',state:'PARTIAL',facts:{Old:'old image'}}]);
 apply(base,v=>{v.pages.Processes.rows=[];});
 check('process-disappearance-no-action',q('#inspect').innerText.includes('Historical selection')&&!q('#inspect [data-native]')&&!nativeDetails.has(proc));
 apply();
 choose('Processes','process:fixture:42:1');
 apply(base,v=>{v.clientInstance='replacement-client';});
 check('client-restart-clears-selection',selected===null&&!q('#inspect [data-native]'));
 apply();
 choose('Processes','process:fixture:42:1');
 apply(base,v=>{v.source.host.generation='replacement-boot';v.nativeSample.boot='replacement-boot';});
 check('boot-restart-clears-selection',selected===null&&!q('#inspect [data-native]'));
 apply();
 choose('Accessories','USB:2-7');
 managerReceive(null);
 check('provider-loss-clears-view',view===null&&selected===null&&q('#online').textContent==='READER ERROR');
 apply();
 check('provider-recovery-no-auto-selection',view!==null&&selected===null);
 choose('Services','service:user:test.service');
 apply(base,v=>{v.pages.Services.rows[0].nativeTarget=null;});
 check('service-degradation-clears-action',selected===null&&!q('#inspect [data-native]'));
 apply();
 choose('Processes','process:fixture:42:1');
 const prior=structuredClone(view);
 check('native-history-started',(nativeHistory.get('Memory usage')??[]).length>0);
 const alternate=structuredClone(view);
 delete alternate.nativeSample;alternate.source.transport={kind:'PRIME_UNIX',socket:'/fixture/provider'};
 managerReceive(alternate);
 check('provider-switch-clears-native-context',selected===null&&nativeHistory.size===0&&nativeSourceIdentity===null&&!q('#inspect [data-native]'));
 apply();
 check('return-to-native-starts-new-history',(nativeHistory.get('CPU usage')??[]).length===1);
 const stale=structuredClone(view);
 stale.pages.Processes.rows=[];
 managerReceive(stale);
 check('duplicate-snapshot-does-not-replace-view',view.pages.Processes.rows.length===1);
 choose('Processes','process:fixture:42:1');
 q('#pause').click();
 const replacement=structuredClone(view);replacement.nativeSample.clock=String(clock+1000n);replacement.clientInstance='later-client';
 managerReceive(replacement);
 check('paused-view-not-replaced',view.clientInstance==='fixture-client'&&selected==='process:fixture:42:1');
 check('paused-native-actions-disabled',[...q('#inspect').querySelectorAll('[data-native]')].every(b=>b.disabled));
 q('#pause').click();
 apply(base,v=>{v.clientInstance='later-client';});
 check('resumed-new-client-clears-selection',selected===null);

 return JSON.stringify({ready:true,checks,passed:Object.values(checks).filter(Boolean).length,total:Object.keys(checks).length});
})()""".replace("BASE",json.dumps(base))
def finish():
    if not window.closed:window.window.destroy()
def done(web,response,_):
    try:
        data=json.loads(web.evaluate_javascript_finish(response).to_string())
        if not data["ready"]:GLib.timeout_add(100,poll);return
        result.update(data)
        result["no_native_requests"]=not any(x.startswith("native:") for x in window.requests)
    except Exception as e:result["error"]=str(e)
    finish()
def poll():
    if not window.closed:window.web.evaluate_javascript(script,-1,None,None,None,done,None)
    return False
def deadline():
    result["error"]="desktop contract deadline";finish();return False
GLib.timeout_add(300,poll)
GLib.timeout_add_seconds(15,deadline)
Gtk.main()
print(json.dumps(result,sort_keys=True))
sys.exit(0 if result.get("passed")==result.get("total") and result.get("total") and result.get("no_native_requests") and not result.get("error") else 1)
