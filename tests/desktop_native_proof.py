"""Native WebKit launch and operator interaction proof on an isolated display."""
import json
from pathlib import Path
import sys
import tempfile
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app/desktop"))
from manager import ManagerWindow, Gtk
from gi.repository import GLib

scratch = tempfile.TemporaryDirectory(prefix="prime-manager-native-")
result = {}
attempts = 0
window = ManagerWindow(str(Path(scratch.name) / "missing.sock"))
script = """(() => {
 const q=s=>document.querySelector(s);
 if(q('#online')?.textContent!=='CORE UNAVAILABLE')return JSON.stringify({ready:false,source:q('#online')?.textContent});
 const nav=[...document.querySelectorAll('#nav button')];
 const names=nav.map(x=>x.dataset.page);
 if(names.length!==13||names.includes('Security'))throw Error('navigation');
 if(!document.body.innerText.includes('Source inventory unavailable'))throw Error('offline inventory');
 q('[data-page="Processes"]').click();
 const deep=[...document.querySelectorAll('.deep-list summary')].map(x=>x.textContent);
 if(!deep.some(x=>x.startsWith('Threads'))||!deep.every(x=>x.endsWith('UNAVAILABLE')))throw Error('deep surface');
 if([...document.querySelectorAll('.actions button')].some(x=>!x.disabled))throw Error('action unexpectedly enabled');
 q('#search').value='test';q('#search').dispatchEvent(new Event('input'));
 q('#theme').click();if(document.documentElement.dataset.theme!=='light')throw Error('light theme');
 q('#pause').click();if(q('#online').textContent!=='PAUSED')throw Error('pause');
 q('[data-page="Overview"]').click();
 return JSON.stringify({ready:true,pages:names.length,deep_sections:deep.length,controls_disabled:true,
   offline_truth:true,light_theme:true,paused:true,mode:'CONTRACT_FIXTURE_ABSENT_SOCKET'});
})()"""
def done(web, res, _data):
    global attempts
    try:
        data = json.loads(web.evaluate_javascript_finish(res).to_string())
        if data["ready"]:
            result.update(data)
            window.window.destroy()
        elif attempts >= 35:
            result.update(error="UI did not reach expected source state", detail=data)
            window.window.destroy()
        else:
            GLib.timeout_add(200, poll)
    except Exception as e:
        result["error"] = str(e)
        window.window.destroy()

def poll():
    global attempts
    attempts += 1
    window.web.evaluate_javascript(script, -1, None, None, None, done, None)
    return False
def deadline():
    result["error"] = "native proof deadline"
    window.window.destroy()
    return False
GLib.timeout_add(300, poll)
GLib.timeout_add_seconds(15, deadline)
Gtk.main()
scratch.cleanup()
print(json.dumps(result, sort_keys=True))
sys.exit(0 if result.get("ready") and not result.get("error") else 1)
