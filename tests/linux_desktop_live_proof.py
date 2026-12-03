"""Native GTK/WebKit application + real Linux backend, on a disposable unit.
Run explicitly on KRATOS with an isolated display; no Prime socket or fixture.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import uuid
sys.dont_write_bytecode=True
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/"app/desktop"))
sys.path.insert(0,str(root/"app/providers"))
from manager import ManagerWindow, Gtk
import linux_native as native
from gi.repository import GLib

name="ttg-prime-manager-ui-proof-"+uuid.uuid4().hex+".service"
runtime=Path(os.environ.get("XDG_RUNTIME_DIR",f"/run/user/{os.getuid()}"))
dirs=[runtime/"systemd/user.control"/(name+".d"),runtime/"systemd/user"/(name+".d")]
assert all(not p.exists() for p in dirs)
receipt={"unit":name,"host":native.socket.gethostname(),"mode":"LIVE_NATIVE_LINUX_ISOLATED_DISPLAY"}
def ctl(*args,check=True):
    return subprocess.run(["systemctl","--user","--no-ask-password",*args],check=check,
                          stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,timeout=15)
def cleanup():
    ctl("stop","--",name,check=False)
    ctl("reset-failed","--",name,check=False)
    for p in dirs:
        if p.is_dir() and not p.is_symlink():
            shutil.rmtree(p)
    ctl("daemon-reload")
    receipt["cleanup"]=all(not p.exists() for p in dirs)
try:
    subprocess.run(["systemd-run","--user","--unit",name,"--property=CPUAccounting=yes",
                    "--property=MemoryAccounting=yes","--property=TasksAccounting=yes",
                    "/usr/bin/sleep","120"],check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=15)
    unit=native.unit_records("user",[name])[name]
    pid=unit["MainPID"]
    group=native.group_path(unit)
    assert group and pid!="0"
    window=ManagerWindow()
    stage=0
    script=r"""(() => {
      const q=s=>document.querySelector(s), name=UNIT, pid=PID;
      if(q('#online')?.textContent!=='NATIVE LINUX'||!view)return JSON.stringify({ready:false});
      if(view.source.transport.kind!=='LINUX_NATIVE')throw Error('wrong provider');
      if(STAGE===3){
        if(!operationLog.some(x=>x.operation==='set-resource'&&x.result==='SUCCESS'))throw Error('receipt lost after reader recovery');
        q('[data-page="Logs & Audit"]').click();
        if(!q('#inventory').innerText.includes('set-resource'))throw Error('receipt not rendered after recovery');
        return JSON.stringify({ready:true,receiptSurvivedReaderFailure:true});
      }
      if(STAGE===0){
        if(document.querySelectorAll('#nav button').length!==13)throw Error('page count');
        q('[data-page="Services"]').click();
        q('#search').value=name;q('#search').dispatchEvent(new Event('input'));
        const row=[...document.querySelectorAll('#inventory .row-select')].find(x=>x.textContent===name);
        if(!row)throw Error('live service absent');
        row.click();
        if(!q('#resource-property')||![...q('#resource-property').options].some(x=>x.value==='TasksMax'))throw Error('no native resource control');
        if(pending||nativePending)return JSON.stringify({ready:false});
        window.proofSubmittedTarget=view.pages.Services.rows.find(r=>r.id===selected)?.nativeTarget;
        if(!window.proofSubmittedTarget)throw Error('missing submitted target');
        q('#resource-property').value='TasksMax';q('#resource-value').value='48';
        q('[data-native="set-resource"]').click();
        return JSON.stringify({ready:true,pages:13,liveService:true,resourceControl:true});
      }
      if(STAGE===1){
        if(nativePending||pending)return JSON.stringify({ready:false});
        const recorded=operationLog.find(x=>x.operation==='set-resource'&&x.target===window.proofSubmittedTarget);
        if(!recorded)return JSON.stringify({ready:false});
        if(recorded.result!=='SUCCESS'||recorded.readback!=='48')throw Error(JSON.stringify(recorded));
        const durable=(view.nativeReceipts??[]).find(x=>x.id===recorded.id);
        if(!durable)return JSON.stringify({ready:false});
        if(durable.result!=='SUCCESS'||durable.target!==recorded.target||durable.readback!=='48')throw Error('durable receipt mismatch');
        const current=view.pages.Services.rows.find(x=>x.cells[0].value===name);
        if(!current)throw Error('updated service missing');
        if(current.nativeTarget!==window.proofSubmittedTarget&&selected!==null)throw Error('stale activation remains selected');
        if(!view.history.some(g=>g.label==='CPU usage'&&g.values?.some(x=>Number.isFinite(x))))return JSON.stringify({ready:false});
        const net=view.pages.Network.rows.find(r=>r.id==='Network:lo');
        if(!net||!/^\d+ B\/s$/.test(net.cells[4]?.value??''))throw Error('live interface rate missing');
        const disk=view.pages.Hardware.rows.find(r=>r.id.startsWith('Block:')&&r.detail['Read rate']!=null);
        if(!disk||!/^\d+ B\/s$/.test(disk.detail['Read rate']))throw Error('live block rate missing');
        const replacementCleared=current.nativeTarget===window.proofSubmittedTarget?null:selected===null;
        q('[data-page="Processes"]').click();
        q('#search').value=pid;q('#search').dispatchEvent(new Event('input'));
        const row=[...document.querySelectorAll('#inventory tbody tr')].find(x=>x.cells[1]?.textContent===pid);
        if(!row)throw Error('live process missing');
        row.querySelector('.row-select').click();
        q('[data-native="detail"]').click();
        return JSON.stringify({ready:true,kernelReadback:recorded.readback,durableReceipt:true,activationReplacementCleared:replacementCleared,cpuHistory:true,liveProcess:true,networkRate:net.cells[4].value,blockRate:disk.detail['Read rate'],blockDevice:disk.id});
      }
      if(nativePending||pending||!nativeReply?.sections)return JSON.stringify({ready:false});
      if(!nativeReply.sections.some(x=>x.title==='Threads'&&x.rows?.length))throw Error('thread observation absent');
      if(!nativeReply.sections.some(x=>x.title==='Memory maps'&&x.rows?.length))throw Error('memory map absent');
      q('[data-page="Logs & Audit"]').click();
      if(!q('#inventory').innerText.includes('set-resource'))throw Error('operation receipt missing');
      managerReceive(null);request();
      return JSON.stringify({ready:true,deepInspection:true,operationReceipt:true,readerFailureInjected:true});
    })()"""
    def finish(error=None):
        if error:receipt["error"]=str(error)
        window.window.destroy()
    def confirm():
        if window.closed:return False
        for w in Gtk.Window.list_toplevels():
            if isinstance(w,Gtk.MessageDialog):
                text=w.get_property("secondary-text") or ""
                if name in text and "TasksMax = 48" in text:
                    w.response(Gtk.ResponseType.OK)
                else:
                    w.response(Gtk.ResponseType.CANCEL)
                    finish("Unexpected confirmation")
                    return False
        return True
    def done(web,res,_data):
        global stage
        try:
            value=json.loads(web.evaluate_javascript_finish(res).to_string())
            if value["ready"]:
                receipt["stage_"+str(stage)]=value
                if stage==1:
                    assert native.read(group/"pids.max")=="48"
                    receipt["independent_readback"]="48"
                if stage==3:
                    receipt["status"]="PASS"
                    finish()
                    return
                stage+=1
            GLib.timeout_add(200,poll)
        except Exception as exc:
            finish(exc)
    def poll():
        source=script.replace("UNIT",json.dumps(name)).replace("PID",json.dumps(pid)).replace("STAGE",str(stage))
        window.web.evaluate_javascript(source,-1,None,None,None,done,None)
        return False
    def deadline():
        finish("Native desktop proof deadline, stage "+str(stage))
        return False
    GLib.timeout_add(100,confirm)
    GLib.timeout_add(300,poll)
    GLib.timeout_add_seconds(40,deadline)
    Gtk.main()
finally:
    cleanup()
print(json.dumps(receipt,sort_keys=True))
sys.exit(0 if receipt.get("status")=="PASS" and receipt["cleanup"] and not receipt.get("error") else 1)
