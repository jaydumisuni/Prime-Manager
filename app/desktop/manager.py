#!/usr/bin/env python3
"""Native Manager window using installed GTK/WebKit and the P1 read adapter."""
import argparse
import json
import os
from pathlib import Path
import shutil
import uuid
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("WebKit2", "4.1")
from gi.repository import Gtk, WebKit2, Gio, Gdk

ROOT = Path(__file__).resolve().parent

class ManagerWindow:
    def __init__(self, socket_path):
        self.socket_path = socket_path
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
        self.web.load_uri((ROOT / "index.html").as_uri())
        self.window.show_all()

    def deliver(self, value):
        if not self.closed:
            # Source data is JSON, not JavaScript source or markup.
            script = "window.managerReceive(" + json.dumps(value, ensure_ascii=True) + ");"
            self.web.evaluate_javascript(script, -1, None, None, None, None, None)

    def on_message(self, _manager, message):
        if self.closed:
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
        if self.process is not None or request != "refresh":
            return
        node = shutil.which("node")
        if not node:
            self.deliver(None)
            return
        try:
            self.process = Gio.Subprocess.new(
                [node, str(ROOT / "read-source.mjs"), self.socket_path],
                Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_PIPE,
            )
            self.process.communicate_utf8_async(None, None, self.on_result, None)
        except Exception:
            self.process = None
            self.deliver(None)

    def on_result(self, process, result, _data):
        if self.process != process:
            return
        self.process = None
        if self.closed:
            return
        try:
            _, stdout, _stderr = process.communicate_utf8_finish(result)
            if not process.get_successful() or len(stdout) > 16 * 1024 * 1024:
                raise ValueError("reader failed")
            data = json.loads(stdout)
            data["clientInstance"] = self.instance
            self.deliver(data)
        except Exception:
            self.deliver(None)

    def close(self, *_args):
        self.closed = True
        if self.process is not None:
            self.process.force_exit()
            self.process = None
        if Gtk.main_level():
            Gtk.main_quit()

def main():
    parser = argparse.ArgumentParser(description="Prime Manager native application")
    parser.add_argument("--socket", default=os.environ.get("PRIME_CORE_SOCKET", "/run/prime/core.sock"))
    args = parser.parse_args()
    if not os.path.isabs(args.socket):
        parser.error("Core socket must be an absolute path")
    ManagerWindow(args.socket)
    Gtk.main()

if __name__ == "__main__":
    main()
