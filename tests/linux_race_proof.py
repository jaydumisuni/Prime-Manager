"""Adversarial native races against disposable processes only.

The process instance stays constant across exec. Revisions detect observed
image/credential/placement changes, not an atomic syscall-side exec fence.
Captured-tree coverage never includes an unobserved concurrent descendant.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"app/providers"))
import linux_native as native

def target(child):
    b=native.boot()
    def stable():
        if child.poll() is not None:
            raise AssertionError("Disposable target exited before observation")
        row=native.process(child.pid,b,{})
        if row and row["action_revision"] and native.action_revision(child.pid,int(row["start"]))==row["action_revision"]:
            return row
        return None
    return wait_for(stable)

def wait_for(predicate,seconds=5):
    deadline=time.monotonic()+seconds
    while time.monotonic()<deadline:
        value=predicate()
        if value:return value
        time.sleep(.025)
    raise AssertionError("Timed out waiting for disposable target")

class RaceProof(unittest.TestCase):
    def setUp(self):
        # Keep fixtures independent of the operator's login session and
        # prevent disposable actions from contending with live Manager use.
        runtime=self.enterContext(tempfile.TemporaryDirectory(prefix="manager-proof-runtime-"))
        self.enterContext(patch.dict(os.environ,{"XDG_RUNTIME_DIR":runtime}))

    def test_real_exec_rejects_old_observation(self):
        with tempfile.TemporaryDirectory(prefix="manager-exec-proof-") as directory:
            go=Path(directory)/"go"
            worker="import os,sys,time; from pathlib import Path; p=Path(sys.argv[1]); print('ready',flush=True); exec('while not p.exists(): time.sleep(.02)'); os.execv('/usr/bin/sleep',['sleep','30'])"
            child=subprocess.Popen([sys.executable,"-c",worker,str(go)],stdout=subprocess.PIPE,text=True)
            try:
                self.assertEqual(child.stdout.readline().strip(),"ready")
                before=target(child)
                go.touch()
                wait_for(lambda:native.link(native.PROC/str(child.pid)/"exe")==str(Path("/usr/bin/sleep").resolve()))
                after=target(child)
                self.assertEqual(before["id"],after["id"])
                self.assertNotEqual(before["action_revision"],after["action_revision"])
                result=native.dispatch_action(before["id"],"suspend",revision=before["action_revision"])
                self.assertEqual(result["result"],"UNAVAILABLE",result)
                self.assertNotIn(native.proc_stat(child.pid)["state"],{"T","t"})
                result=native.dispatch_action(after["id"],"suspend",revision=after["action_revision"])
                self.assertEqual(result["result"],"SUCCESS",result)
                self.assertIn(native.proc_stat(child.pid)["state"],{"T","t"})
            finally:
                child.kill();child.wait(timeout=3);child.stdout.close()

    def test_observed_credentials_placement_change_rejects_dispatch(self):
        child=subprocess.Popen(["sleep","30"])
        try:
            before=target(child)
            real_kv=native.kv
            real_read=native.read
            status_path=native.PROC/str(child.pid)/"status"
            cgroup_path=native.PROC/str(child.pid)/"cgroup"
            def different_status(path):
                result=real_kv(path)
                if Path(path)==status_path:
                    result["Uid"]="99999 99999 99999 99999"
                return result
            def different_placement(path,*a,**kw):
                if Path(path)==cgroup_path:return "0::/fixture-replacement.scope"
                return real_read(path,*a,**kw)
            for context in (patch.object(native,"kv",side_effect=different_status),
                            patch.object(native,"read",side_effect=different_placement)):
                with context,patch.object(native.signal,"pidfd_send_signal") as signal:
                    result=native.process_action(before["id"],"suspend",before["action_revision"])
                    self.assertEqual(result["result"],"UNAVAILABLE")
                    signal.assert_not_called()
            self.assertEqual(native.dispatch_action(before["id"],"suspend")["result"],"UNAVAILABLE")
        finally:
            child.kill();child.wait(timeout=3)

    def test_external_signal_changes_state_without_false_success(self):
        child=subprocess.Popen(["sleep","30"])
        try:
            before=target(child)
            real_signal=native.signal.pidfd_send_signal
            def competing_signal(fd,sig):
                real_signal(fd,sig)
                # An independent caller resumes the same disposable target.
                os.kill(child.pid,native.signal.SIGCONT)
            with patch.object(native.signal,"pidfd_send_signal",side_effect=competing_signal):
                result=native.process_action(before["id"],"suspend",before["action_revision"])
            self.assertEqual(result["result"],"UNKNOWN_FINAL_STATE",result)
            self.assertNotIn(native.proc_stat(child.pid)["state"],{"T","t"})
        finally:
            child.kill();child.wait(timeout=3)

    def test_fork_after_capture_reports_captured_scope(self):
        # The disposable root handles a trigger and starts a new child after
        # Manager's initial enumeration. Pin the new child for safe cleanup.
        with tempfile.TemporaryDirectory(prefix="manager-fork-proof-") as directory:
            root=Path(directory)
            worker="""import os,subprocess,sys,time
from pathlib import Path
root=Path(sys.argv[1])
print('ready',flush=True)
while not (root/'fork').exists():time.sleep(.01)
c=subprocess.Popen(['/usr/bin/sleep','30'])
(root/'child').write_text(str(c.pid))
time.sleep(30)
"""
            parent=subprocess.Popen([sys.executable,"-c",worker,directory],stdout=subprocess.PIPE,text=True)
            leaf_fd=None
            try:
                self.assertEqual(parent.stdout.readline().strip(),"ready")
                before=target(parent)
                real_entries=native.entries
                def after_capture(path,maximum):
                    nonlocal leaf_fd
                    values=real_entries(path,maximum)
                    if path==native.PROC and leaf_fd is None:
                        (root/"fork").touch()
                        wait_for(lambda:(root/"child").exists() and (root/"child").stat().st_size>0)
                        leaf=int((root/"child").read_text())
                        leaf_fd=os.pidfd_open(leaf)
                    return values
                with patch.object(native,"entries",side_effect=after_capture):
                    result=native.process_tree_action(before["id"],before["action_revision"])
                self.assertEqual(result["result"],"SUCCESS",result)
                self.assertEqual(result["coverage"],"CAPTURED_TREE_ONLY")
                self.assertEqual(result["captured"],1)
                self.assertIsNotNone(leaf_fd)
                self.assertFalse(native.pidfd_exited(leaf_fd))
                parent.wait(timeout=3)
            finally:
                if parent.poll() is None:parent.kill();parent.wait(timeout=3)
                if leaf_fd is not None:
                    if not native.pidfd_exited(leaf_fd):
                        native.signal.pidfd_send_signal(leaf_fd,native.signal.SIGKILL)
                    os.close(leaf_fd)
                parent.stdout.close()

if __name__=="__main__":unittest.main()
