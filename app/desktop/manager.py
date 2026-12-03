#!/usr/bin/env python3
"""Native Manager window with standalone Linux and explicit Prime backends."""
import argparse
import json
import math
import time
import os
from pathlib import Path
import shutil
import uuid
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("WebKit2", "4.1")
from gi.repository import Gtk, WebKit2, Gio, Gdk, GLib
from native_receipts import ReceiptJournal
import sqlite3

ROOT = Path(__file__).resolve().parent
HELPER_MAX_BYTES = 16 * 1024 * 1024
HELPER_READ_CHUNK = 65536
NATIVE_RESULTS = frozenset({"SUCCESS","FAILED","DENIED","ALREADY_SATISFIED","NO_CHANGE","PARTIAL","UNKNOWN_FINAL_STATE","UNAVAILABLE","CANCELLED"})

def decode_helper_output(stdout):
    if not isinstance(stdout,str) or len(stdout)>16*1024*1024:
        raise ValueError("Native helper response limit")
    def unique(pairs):
        result={}
        for k,v in pairs:
            if k in result:
                raise ValueError("Duplicate native helper member")
            result[k]=v
        return result
    def invalid_constant(value):
        raise ValueError("Non-finite native helper value")
    data=json.loads(stdout,object_pairs_hook=unique,parse_constant=invalid_constant)
    stack=[(data,0)]
    count=0
    while stack:
        value,depth=stack.pop()
        count+=1
        if depth>32 or count>600000:
            raise ValueError("Native helper shape limit")
        if isinstance(value,(list,dict)):
            if len(value)>16384:
                raise ValueError("Native helper cardinality limit")
            children=value.values() if isinstance(value,dict) else value
            if count+len(stack)+len(value)>600000:
                raise ValueError("Native helper shape limit")
            stack.extend((child,depth+1) for child in children)
        elif isinstance(value,str) and len(value)>65536:
            raise ValueError("Native helper string limit")
        elif isinstance(value,float) and (not math.isfinite(value) or (value.is_integer() and abs(value)>9007199254740991)):
            raise ValueError("Non-finite or inexact native helper number")
        elif type(value) is int and abs(value)>9007199254740991:
            raise ValueError("Native helper integer must use exact decimal string")
    return data

class ManagerWindow:
    def __init__(self, socket_path=None, backend=None):
        self.backend = backend or ("prime" if socket_path else "linux")
        self.socket_path = socket_path or "/run/prime/core.sock"
        self.native_targets = set()
        self.native_revisions = {}
        self.receipts = ReceiptJournal()
        self.job = None
        self.job_context = None
        self.job_timer = None
        self.job_reader = None
        self.confirming = False
        self.instance = str(uuid.uuid4())
        self.process = None
        self.closed = False
        self.window = Gtk.Window(title="Prime Manager")
        self.window.set_default_size(1500, 850)
        self.window.connect("destroy", self.close)
        self.manager = WebKit2.UserContentManager()
        self.manager.register_script_message_handler("manager")
        self.manager.connect("script-message-received::manager", self.on_message)
        self.web = WebKit2.WebView.new_with_user_content_manager(self.manager)
        self.window.add(self.web)
        self.window.connect("key-press-event",self.on_zoom_key)
        self.web.load_uri((ROOT / "index.html").as_uri())
        self.window.show_all()

    def on_zoom_key(self, _window, event):
        modifiers=event.state & Gtk.accelerator_get_default_mod_mask()
        if modifiers not in (Gdk.ModifierType.CONTROL_MASK,Gdk.ModifierType.CONTROL_MASK|Gdk.ModifierType.SHIFT_MASK):
            return False
        key=Gdk.keyval_name(event.keyval)
        if key in {"plus","equal","KP_Add"}:
            zoom=min(2.0,round(self.web.get_zoom_level()+.1,2))
        elif key in {"minus","KP_Subtract"}:
            zoom=max(.8,round(self.web.get_zoom_level()-.1,2))
        elif key in {"0","KP_0"}:
            zoom=1.0
        else:
            return False
        self.web.set_zoom_level(zoom)
        return True

    def deliver(self, value):
        if not self.closed:
            # Source data is JSON, not JavaScript source or markup.
            script = "window.managerReceive(" + json.dumps(value, ensure_ascii=True) + ");"
            self.web.evaluate_javascript(script, -1, None, None, None, None, None)

    def on_message(self, _manager, message):
        if self.closed or self.confirming:
            return
        request = message.get_js_value().to_string()
        if request.startswith("copy:"):
            # Operator-selected display text only; no filesystem or machine action.
            copied = request[5:]
            if len(copied) > 65536:
                self.web.evaluate_javascript("window.managerCopyResult(false);", -1, None, None, None, None, None)
                return
            clipboard = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
            clipboard.set_text(copied, -1)
            self.web.evaluate_javascript("window.managerCopyResult(true);", -1, None, None, None, None, None)
            return
        if request.startswith("native:") and self.backend == "linux":
            if self.process is not None:
                self.native_reply({"result": "UNAVAILABLE", "reason": "Reader busy; retry after refresh"})
                return
            packet = {}
            try:
                packet = json.loads(request[7:]) if len(request) <= 2048 else {}
                target, mode = packet.get("target"), packet.get("mode")
                if not isinstance(target, str) or target not in self.native_targets:
                    raise ValueError("Selection is not current")
                if mode not in {"detail", "action"}:
                    raise ValueError("Unknown typed operation")
                args = ["/usr/bin/python3", str(ROOT.parent / "providers/linux_native.py"), mode, target]
                if mode == "action":
                    operation = packet.get("operation")
                    revision=packet.get("revision")
                    if target.startswith("process:") and (not isinstance(revision,str) or self.native_revisions.get(target)!=revision):
                        raise ValueError("Process action preconditions unavailable or changed; refresh selection")
                    allowed = set() if target.startswith("device:") else {"start-activation","stop-activation","enable-activation","disable-activation"} if target.startswith("activation:") else {"start-service", "stop-service", "restart-service", "enable-service", "disable-service", "set-resource", "freeze-service", "thaw-service"} if target.startswith("service:") else {"terminate", "force-stop", "suspend", "resume", "terminate-tree", "set-priority", "set-affinity"}
                    if operation not in allowed:
                        raise ValueError("Unsupported action")
                    property_name, value = packet.get("property"), packet.get("value")
                    if operation in {"set-resource", "set-priority", "set-affinity"} and (not isinstance(property_name, str) or not isinstance(value, str) or len(property_name)>64 or len(value)>256):
                        raise ValueError("Invalid resource request")
                    dialog = Gtk.MessageDialog(transient_for=self.window, modal=True,
                        message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.OK_CANCEL,
                        text=f"{operation} selected native target?")
                    dialog.format_secondary_text(target + ("\n"+property_name+" = "+value if operation in {"set-resource","set-priority","set-affinity"} else "") + "\nThe native backend will recheck the selected target.")
                    if target.startswith("activation:") and operation=="start-activation":
                        dialog.format_secondary_text(target+"\nStarting this trigger may activate its associated service. The native backend will recheck the selected target.")
                    if operation=="set-resource" and property_name=="RuntimeMaxSec":
                        dialog.format_secondary_text(target+"\nRuntime duration = "+value+"\nEdit the temporary systemd definition; no restart is requested. This can limit the service on its next activation.")
                    self.confirming = True
                    try:
                        accepted = dialog.run() == Gtk.ResponseType.OK
                    finally:
                        self.confirming = False
                        dialog.destroy()
                    if not accepted or self.closed:
                        self.native_reply({"target": target, "result": "CANCELLED", "reason": "Operator cancelled"})
                        return
                    if self.process is not None or target not in self.native_targets:
                        raise ValueError("Selection changed during confirmation")
                    args.append(operation)
                    if operation in {"set-resource", "set-priority", "set-affinity"}:
                        args.extend([property_name,value])
                    if target.startswith("process:"):
                        args.extend(["--revision",revision])
                context = {"id": str(uuid.uuid4()), "target": target, "operation": operation} if mode == "action" else None
                if context and target.startswith("process:"):
                    context["revision"]=revision
                if context and operation in {"set-resource", "set-priority", "set-affinity"}:
                    context.update(property=property_name, requested=value)
                self.start_job(args, mode, context)
            except (ValueError, TypeError, AttributeError) as exc:
                self.native_reply({"target": packet.get("target") if isinstance(packet, dict) else None, "result": "UNAVAILABLE", "reason": str(exc)})
            return
        if self.process is not None or request != "refresh":
            return
        node = shutil.which("node")
        if not node:
            self.deliver(None)
            return
        args = [node, str(ROOT.parent / "providers/linux-read.mjs")] if self.backend == "linux" else [
            node, str(ROOT / "read-source.mjs"), self.socket_path]
        self.start_job(args, "refresh")

    def record_result(self, context, value):
        journal=getattr(self,"receipts",None)
        if context and journal is not None:
            try:
                journal.finish(context,value)
            except (OSError,ValueError,sqlite3.Error) as exc:
                return {**value,"result":"UNKNOWN_FINAL_STATE","reason":"Receipt finalization failed; operation may have taken effect: "+str(exc)}
        return value

    def native_reply(self, value):
        if not self.closed:
            script = "window.managerNativeReply(" + json.dumps(value, ensure_ascii=True) + ");"
            self.web.evaluate_javascript(script, -1, None, None, None, None, None)

    def clear_job_timer(self):
        timer=getattr(self,"job_timer",None)
        self.job_timer=None
        if timer is not None:
            GLib.source_remove(timer)

    def cancel_job_reader(self):
        reader=getattr(self,"job_reader",None)
        self.job_reader=None
        if reader is not None:
            reader["cancel"].cancel()
            reader["bytes"].clear()

    def read_helper_chunk(self, process, reader):
        if self.process != process or self.job_reader is not reader:
            return
        # Read at most one bounded chunk beyond the accepted byte limit.
        remaining=getattr(self,"helper_max_bytes",HELPER_MAX_BYTES)-len(reader["bytes"])
        reader["stream"].read_bytes_async(min(HELPER_READ_CHUNK,remaining+1),GLib.PRIORITY_DEFAULT,
                                          reader["cancel"],self.on_helper_chunk,(process,reader))

    def on_helper_chunk(self, stream, result, user_data):
        process,reader=user_data
        if self.process != process or self.job_reader is not reader:
            return
        try:
            chunk=stream.read_bytes_finish(result).get_data()
            if chunk:
                if len(reader["bytes"])+len(chunk)>getattr(self,"helper_max_bytes",HELPER_MAX_BYTES):
                    raise ValueError("Native helper byte limit")
                reader["bytes"].extend(chunk)
                self.read_helper_chunk(process,reader)
            else:
                process.wait_async(reader["cancel"],self.on_helper_wait,reader)
        except Exception:
            self.fail_helper_read(process)

    def on_helper_wait(self, process, result, reader):
        if self.process != process or self.job_reader is not reader:
            return
        try:
            process.wait_finish(result)
            stdout=reader["bytes"].decode("utf-8","strict")
            successful=process.get_successful()
        except Exception:
            self.fail_helper_read(process)
            return
        self.finish_result(process,stdout,successful)

    def fail_helper_read(self, process):
        if self.process != process:
            return
        # force_exit targets this disposable helper, never the managed target.
        process.force_exit()
        self.finish_result(process,"",False)

    def job_deadline(self, process):
        if self.process != process:
            return False
        self.job_timer=None
        mode,self.job=self.job,None
        context,self.job_context=self.job_context,None
        self.process=None
        self.cancel_job_reader()
        process.force_exit()
        if not self.closed:
            if mode=="refresh":
                self.native_targets.clear()
                self.native_revisions.clear()
                self.deliver(None)
            else:
                value={**(context or {}),"result":"UNKNOWN_FINAL_STATE" if mode=="action" else "UNAVAILABLE",
                       "reason":"Native helper deadline exceeded; no automatic replay"}
                self.native_reply(self.record_result(context,value))
        return False

    def start_job(self, args, mode, context=None):
        launched=False
        journal=getattr(self,"receipts",None)
        if context and journal is not None:
            try:
                journal.begin(context)
            except (OSError,ValueError,sqlite3.Error) as exc:
                self.native_reply({**context,"result":"UNAVAILABLE","reason":"Cannot record action before submission: "+str(exc)})
                return
        try:
            self.job = mode
            self.job_context = context
            self.process = Gio.Subprocess.new(args,
                Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_SILENCE)
            launched=True
            self.job_timer=GLib.timeout_add(getattr(self,"job_deadline_ms",35000),self.job_deadline,self.process)
            reader={"stream":self.process.get_stdout_pipe(),"cancel":Gio.Cancellable(),"bytes":bytearray()}
            self.job_reader=reader
            self.read_helper_chunk(self.process,reader)
        except Exception:
            self.clear_job_timer()
            self.cancel_job_reader()
            if self.process is not None:
                self.process.force_exit()
            self.process = None
            self.job = None
            self.job_context = None
            if mode == "refresh":
                self.native_targets.clear()
                self.native_revisions.clear()
                self.deliver(None)
            else:
                self.native_reply(self.record_result(context,{**(context or {}), "result": "UNKNOWN_FINAL_STATE" if launched and mode=="action" else "UNAVAILABLE", "reason": "Native helper start or response registration failed"}))

    def validate_native_refresh(self, data):
        if data.get("schema")!="manager.desktop.view.v1":
            raise ValueError("Unknown desktop view schema")
        source=data["source"]
        sample=data["nativeSample"]
        if source["transport"]["kind"]!="LINUX_NATIVE" or sample["boot"]!=source["host"]["generation"]:
            raise ValueError("Native source identity mismatch")
        identity=(source["host"]["id"],sample["boot"])
        raw=sample["clock"]
        if not isinstance(raw,str) or not raw.isascii() or not raw.isdecimal() or len(raw)>20:
            raise ValueError("Invalid native sample clock")
        stamp=int(raw)
        now=time.monotonic_ns()
        if not 0<=now-stamp<=35_000_000_000:
            raise ValueError("Native sample expired or not yet observed")
        previous=getattr(self,"native_refresh_stamp",None)
        if previous and previous[0]==identity and stamp<=previous[1]:
            raise ValueError("Duplicate or stale native observation")
        self.native_refresh_stamp=(identity,stamp)

    def finish_result(self, process, stdout, successful):
        if self.process != process:
            return
        self.clear_job_timer()
        self.cancel_job_reader()
        mode, self.job = self.job, None
        context, self.job_context = self.job_context, None
        self.process = None
        if self.closed:
            return
        try:
            if not successful or len(stdout) > HELPER_MAX_BYTES:
                raise ValueError("reader failed")
            data = decode_helper_output(stdout)
            if mode == "refresh":
                if self.backend=="linux":self.validate_native_refresh(data)
                data["clientInstance"] = self.instance
                self.native_targets = {r["nativeTarget"] for page in data["pages"].values()
                                       for r in page["rows"] if isinstance(r.get("nativeTarget"), str)}
                self.native_revisions = {r["nativeTarget"]:r.get("nativeRevision") for page in data["pages"].values()
                                         for r in page["rows"] if isinstance(r.get("nativeTarget"),str)}
                if self.backend=="linux" and getattr(self,"receipts",None) is not None:
                    try:
                        data["nativeReceipts"]=self.receipts.list()
                    except (OSError,ValueError,sqlite3.Error):
                        data["nativeReceiptError"]="Local receipt history unavailable"
                self.deliver(data)
            else:
                if mode == "action" and (not isinstance(data, dict) or data.get("target") != context["target"] or data.get("operation") != context["operation"] or not isinstance(data.get("result"), str) or data["result"] not in NATIVE_RESULTS):
                    raise ValueError("Uncorrelated action result")
                self.native_reply(self.record_result(context,{**data, **({"id": context["id"]} if context else {})}))
        except Exception:
            if mode == "refresh":
                self.native_targets.clear()
                self.native_revisions.clear()
                self.deliver(None)
            else:
                self.native_reply(self.record_result(context,{**(context or {}), "result": "UNKNOWN_FINAL_STATE" if mode == "action" else "UNAVAILABLE",
                                   "reason": "Native helper did not return a usable result"}))

    def close(self, *_args):
        self.closed = True
        self.clear_job_timer()
        self.cancel_job_reader()
        if self.process is not None:
            self.process.force_exit()
            self.process = None
        if Gtk.main_level():
            Gtk.main_quit()

def main():
    parser = argparse.ArgumentParser(description="Prime Manager native application")
    parser.add_argument("--backend", choices=["linux", "prime"], default=None)
    parser.add_argument("--socket", default=None, help="Select Prime adapter explicitly")
    args = parser.parse_args()
    backend = args.backend or ("prime" if args.socket else "linux")
    socket_path = args.socket or os.environ.get("PRIME_CORE_SOCKET", "/run/prime/core.sock")
    if args.socket and backend != "prime":
        parser.error("--socket requires the Prime backend")
    if backend == "prime" and not os.path.isabs(socket_path):
        parser.error("Core socket must be an absolute path")
    ManagerWindow(socket_path if backend == "prime" else None, backend)
    Gtk.main()

if __name__ == "__main__":
    main()
