"""Standalone Linux backend proof. Effects target only disposable child processes."""
import importlib.util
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

    def test_systemd_descriptor_rejects_changed_activation(self):
        before={"Id":"proof.service","LoadState":"loaded","NeedDaemonReload":"no","FragmentPath":"/fixture/proof.service",
                "DropInPaths":"","UnitFileState":"disabled","ActiveState":"active","InvocationID":"old"}
        with patch.object(native,"boot",return_value="fixture-boot"):
            target=native.unit_token("user",before)
            after={**before,"InvocationID":"new"}
            self.assertNotEqual(target,native.unit_token("user",after))
            with patch.object(native,"unit_records",return_value={"proof.service":after}),patch.object(native.subprocess,"run") as call:
                result=native.service_action(target,"stop-service")
                self.assertEqual(result["result"],"UNAVAILABLE")
                call.assert_not_called()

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
