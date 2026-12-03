"""Standalone Linux backend proof. Effects target only disposable child processes."""
import importlib.util
import fcntl
import json
import tempfile
import os
from pathlib import Path
import subprocess
import sys
import time
import unittest
from unittest.mock import patch

sys.dont_write_bytecode=True
spec=importlib.util.spec_from_file_location("linux_native",Path(__file__).resolve().parents[1]/"app/providers/linux_native.py")
native=importlib.util.module_from_spec(spec)
spec.loader.exec_module(native)

def stable_revision(child):
    deadline=time.monotonic()+5
    while time.monotonic()<deadline:
        if child.poll() is not None:
            raise AssertionError("Disposable target exited")
        row=native.process(child.pid,native.boot(),{})
        if row and row["action_revision"] and native.action_revision(child.pid,int(row["start"]))==row["action_revision"]:
            return row["id"],row["action_revision"]
        time.sleep(.025)
    raise AssertionError("Disposable revision did not stabilize")

class NativeProof(unittest.TestCase):
    def test_own_process_and_deep_inspection(self):
        b=native.boot()
        self.assertTrue(b)
        p=native.process(os.getpid(),b,{})
        self.assertIsNotNone(p)
        self.assertEqual(p["pid"],os.getpid())
        self.assertEqual(native.parse_target(p["id"]),(os.getpid(),int(p["start"])))
        detail=native.deep_process(p["id"])
        self.assertEqual(detail["target"],p["id"])
        self.assertEqual(detail["state"],"PARTIAL")
        self.assertTrue(any(s["title"]=="Threads" and s["rows"] for s in detail["sections"]))
        self.assertTrue(any(s["title"]=="Memory maps" for s in detail["sections"]))

    def test_stale_target_and_invalid_scope(self):
        s=native.proc_stat(os.getpid())
        wrong=f"process:{native.boot()}:{os.getpid()}:{s['start']+1}"
        self.assertNotEqual(native.process_action(wrong,"force-stop")["result"],"SUCCESS")
        with self.assertRaises(ValueError):
            native.parse_target("process:wrong:1:1")
        with self.assertRaises(ValueError):
            native.parse_unit("service:wrong:system:sample.service:abc")

    @unittest.skipUnless(hasattr(os,"pidfd_open") and hasattr(native.signal,"pidfd_send_signal"),"pidfd support required")
    def test_disposable_child_suspend_resume_terminate(self):
        child=subprocess.Popen(["sleep","30"],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            target=native.identity(native.boot(),native.proc_stat(child.pid))
            self.assertEqual(native.process_action(target,"suspend")["result"],"SUCCESS")
            self.assertIn(native.proc_stat(child.pid)["state"],{"T","t"})
            self.assertEqual(native.process_action(target,"resume")["result"],"SUCCESS")
            self.assertEqual(native.process_action(target,"terminate")["result"],"SUCCESS")
            child.wait(timeout=3)
            self.assertIsNotNone(child.returncode)
        finally:
            if child.poll() is None:
                child.kill()
                child.wait(timeout=3)

    @unittest.skipUnless(hasattr(os,"pidfd_open") and hasattr(native.signal,"pidfd_send_signal"),"pidfd support required")
    def test_disposable_child_force_stop(self):
        child=subprocess.Popen(["sleep","30"],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            target=native.identity(native.boot(),native.proc_stat(child.pid))
            self.assertEqual(native.process_action(target,"force-stop")["result"],"SUCCESS")
            self.assertEqual(child.wait(timeout=3),-native.signal.SIGKILL)
            self.assertNotEqual(native.process_action(target,"force-stop")["result"],"SUCCESS")
        finally:
            if child.poll() is None:
                child.kill()
                child.wait(timeout=3)

    @unittest.skipUnless(hasattr(os,"pidfd_open"),"pidfd support required")
    def test_disposable_leader_scheduling(self):
        child=subprocess.Popen(["sleep","30"])
        try:
            target=native.identity(native.boot(),native.proc_stat(child.pid))
            nice=os.getpriority(os.PRIO_PROCESS,child.pid)
            requested=min(19,nice+3)
            result=native.scheduling_action(target,"set-priority",str(requested))
            self.assertEqual(result["result"],"SUCCESS",result)
            self.assertEqual(os.getpriority(os.PRIO_PROCESS,child.pid),requested)
            cpu=min(os.sched_getaffinity(child.pid))
            result=native.scheduling_action(target,"set-affinity",str(cpu))
            self.assertEqual(result["result"],"SUCCESS",result)
            self.assertEqual(os.sched_getaffinity(child.pid),{cpu})
            self.assertEqual(native.scheduling_action(target,"set-affinity","bad")["result"],"UNAVAILABLE")
        finally:
            child.kill()
            child.wait(timeout=3)

    @unittest.skipUnless(hasattr(os,"pidfd_open"),"pidfd support required")
    def test_disposable_captured_tree(self):
        child=subprocess.Popen([sys.executable,"-c","import subprocess,time; c=subprocess.Popen(['sleep','30']); print(c.pid,flush=True); time.sleep(30)"],stdout=subprocess.PIPE,text=True)
        leaf=int(child.stdout.readline())
        fd=os.pidfd_open(leaf)
        try:
            target=native.identity(native.boot(),native.proc_stat(child.pid))
            result=native.process_tree_action(target)
            self.assertEqual(result["result"],"SUCCESS",result)
            self.assertEqual(result["coverage"],"CAPTURED_TREE_ONLY")
            self.assertEqual(result["captured"],2)
            self.assertTrue(native.pidfd_exited(fd))
            child.wait(timeout=3)
        finally:
            if child.poll() is None:
                child.kill()
                child.wait(timeout=3)
            if not native.pidfd_exited(fd):
                native.signal.pidfd_send_signal(fd,native.signal.SIGKILL)
            os.close(fd)
            child.stdout.close()

    def test_conflicting_manager_effects_are_not_dispatched(self):
        child=subprocess.Popen(["sleep","30"])
        try:
            target,revision=stable_revision(child)
            with tempfile.TemporaryDirectory(prefix="manager-lock-proof-") as root:
                env={**os.environ,"XDG_RUNTIME_DIR":root}
                path=Path(root)/"prime-manager-native-actions.lock"
                with path.open("x") as lock:
                    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
                    cmd=[sys.executable,str(Path(native.__file__)),"action",target,"suspend","--revision",revision]
                    blocked=json.loads(subprocess.check_output(cmd,env=env,text=True,timeout=5))
                    self.assertEqual(blocked["result"],"UNAVAILABLE")
                    self.assertIn("Another Manager",blocked["reason"])
                    self.assertNotIn(native.proc_stat(child.pid)["state"],{"T","t"})
                allowed=json.loads(subprocess.check_output(cmd,env=env,text=True,timeout=5))
                self.assertEqual(allowed["result"],"SUCCESS")
                self.assertIn(native.proc_stat(child.pid)["state"],{"T","t"})
        finally:
            child.kill()
            child.wait(timeout=3)

    def test_systemd_descriptor_rejects_changed_activation(self):
        before={"Id":"proof.service","LoadState":"loaded","NeedDaemonReload":"no","FragmentPath":"/fixture/proof.service",
                "DropInPaths":"","UnitFileState":"disabled","ActiveState":"active","InvocationID":"old"}
        with patch.object(native,"boot",return_value="fixture-boot"),patch.object(native,"unit_definition_revision",return_value="fixture-definition"):
            target=native.unit_token("user",before)
            after={**before,"InvocationID":"new"}
            self.assertNotEqual(target,native.unit_token("user",after))
            with patch.object(native,"unit_records",return_value={"proof.service":after}),patch.object(native.subprocess,"run") as call:
                result=native.service_action(target,"stop-service")
                self.assertEqual(result["result"],"UNAVAILABLE")
                call.assert_not_called()

    def test_optional_startup_deferred_after_essential_scopes(self):
        calls=[]
        def command(args,timeout=2):
            calls.append(args)
            return "sample.service loaded active running Fixture" if "list-units" in args else ""
        with patch.object(native,"command",side_effect=command),patch.object(native,"unit_records",return_value={}):
            services,activation,coverage=native.systemd_inventory(lambda:False)
        self.assertEqual({r["scope"] for r in services},{"system","user"})
        self.assertTrue(coverage["system"] and coverage["user"])
        self.assertFalse(coverage["system_startup"] or coverage["user_startup"])
        self.assertEqual(activation,[])
        self.assertTrue(all("list-units" in a for a in calls))
        self.assertEqual(len(calls),2)

    def test_dormant_and_deferred_optional_device_reads(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            for runtime,allowed in (("suspended",True),("active",False),("active",True)):
                with self.subTest(runtime=runtime,allowed=allowed):
                    paths=[]
                    def entries(path,maximum):
                        return (["card1"],True) if path==root/"class/drm" else (["0000:00:02.0"],True) if path==root/"bus/pci/devices" else ([],True)
                    def read(path,limit=native.MAX_TEXT):
                        paths.append(str(path))
                        if str(path).endswith("runtime_status"):return runtime
                        if str(path).endswith("freq_mhz"):return "350"
                        return None
                    with patch.object(native,"SYS",root),patch.object(native,"entries",side_effect=entries),patch.object(native,"read",side_effect=read),patch.object(native,"link",return_value="/fixture/i915"),patch.object(native,"device_identity",return_value="fixture-instance"):
                        hardware,*_=native.devices(lambda:allowed)
                    gpu=next(x for x in hardware if x["id"]=="Display:card1")
                    observed=runtime=="active" and allowed
                    self.assertEqual(gpu["facts"]["Actual GPU frequency (MHz)"],"350" if observed else None)
                    self.assertEqual(any(x.endswith("gt_act_freq_mhz") for x in paths),observed)
                    self.assertEqual(any(x.endswith("current_link_speed") for x in paths),observed)
                    self.assertIsNone(gpu["facts"]["GPU utilization (%)"])

    def test_native_snapshot_source(self):
        s=native.snapshot()
        self.assertEqual(s["schema"],"manager.native.linux.v1")
        self.assertTrue(s["cpu"].get("cpu"))
        self.assertTrue(s["memory_kib"].get("MemTotal"))
        self.assertTrue(any(p["pid"]==os.getpid() for p in s["processes"]))
        self.assertTrue(s["mounts"])
        self.assertTrue(s["network"])

if __name__=="__main__":
    unittest.main()
