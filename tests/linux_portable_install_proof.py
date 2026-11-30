"""Verify the exact Builder runtime archive and launch extracted native application."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile

artifact=Path(sys.argv[1]).resolve()
report=json.load(open(sys.argv[2]))
assert hashlib.sha256(artifact.read_bytes()).hexdigest()==report["artifactSha256"]
with tempfile.TemporaryDirectory(prefix="prime-manager-installed-") as temp:
    root=Path(temp)
    with tarfile.open(artifact) as tar:
        tar.extractall(root,filter="data")
    manifest=json.load(open(root/"runtime-manifest.json"))
    for f in manifest["files"]:
        path=root/f["path"]
        assert path.is_file() and path.stat().st_size==f["size"]
        assert hashlib.sha256(path.read_bytes()).hexdigest()==f["sha256"]
    env={**os.environ,"PYTHONDONTWRITEBYTECODE":"1"}
    help_result=subprocess.run([str(root/"prime-manager"),"--help"],cwd=root,env=env,text=True,capture_output=True,timeout=10)
    assert help_result.returncode==0 and "--backend" in help_result.stdout
    code="""import sys,json
sys.path.insert(0,sys.argv[1])
from manager import ManagerWindow,Gtk
from gi.repository import GLib
w=ManagerWindow()
receipt={}
script=\"\"\"JSON.stringify({ready:document.querySelector('#online')?.textContent==='NATIVE LINUX'&&!!view,processes:typeof view!=='undefined'?view?.pages?.Processes?.rows?.length:0,pages:document.querySelectorAll('#nav button').length})\"\"\"
def done(web,res,_):
 try:
  v=json.loads(web.evaluate_javascript_finish(res).to_string())
  if v['ready'] and v['processes']>0 and v['pages']==13:
   receipt.update(v);w.window.destroy()
  else:GLib.timeout_add(200,poll)
 except Exception as e:receipt['error']=str(e);w.window.destroy()
def poll():
 w.web.evaluate_javascript(script,-1,None,None,None,done,None)
 return False
def deadline():
 receipt['error']='timeout';w.window.destroy();return False
GLib.timeout_add(300,poll)
GLib.timeout_add_seconds(35,deadline)
Gtk.main()
print(json.dumps(receipt))
sys.exit(0 if receipt.get('ready') and not receipt.get('error') else 1)
"""
    r=subprocess.run(["xvfb-run","-a","-s","-screen 0 1600x900x24","/usr/bin/python3","-B","-c",code,str(root/"app/desktop")],cwd=root,env=env,text=True,capture_output=True,timeout=45)
    assert r.returncode==0,r.stderr+r.stdout
    app=json.loads(r.stdout)
    assert app["ready"] and app["processes"]>0 and app["pages"]==13
    receipt={"status":"PASS","artifact":str(artifact),"sha256":report["artifactSha256"],"files":len(manifest["files"]),
             "launcher_help":True,"installed_view":app,"kind":"BUILDER_PORTABLE_RUNTIME_EXTRACTION","system_wide_install":False}
receipt["cleanup"]=not root.exists()
print(json.dumps(receipt,sort_keys=True))
