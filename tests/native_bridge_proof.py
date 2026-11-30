"""Verify uncertain helper responses retain the exact submitted context."""
import sys
import subprocess
import os
from pathlib import Path
import unittest
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"app/desktop"))
from manager import ManagerWindow, decode_helper_output
from gi.repository import Gio, GLib

class FakeProcess:
    def __init__(self,output,success=True):
        self.output=output
        self.success=success
    def communicate_utf8_finish(self,_):
        return True,self.output,""
    def get_successful(self):
        return self.success

class BridgeProof(unittest.TestCase):
    def test_helper_parser_rejects_ambiguous_and_oversized_payloads(self):
        for raw in ('{"a":1,"a":2}','{"n":NaN}', '['*33+'0'+']'*33, '"'+'a'*65537+'"'):
            with self.subTest(size=len(raw)):
                with self.assertRaises(ValueError):
                    decode_helper_output(raw)
        self.assertEqual(decode_helper_output('{"x":"9007199254740993"}'),{"x":"9007199254740993"})

    def test_failed_helper_retains_receipt(self):
        context={"id":"request-1","target":"process:fixture:123:1","operation":"set-priority","requested":"5"}
        for output,success in [("bad json",True),("{}",True),('{"target":"wrong","operation":"set-priority","result":"SUCCESS"}',True),("{}",False)]:
            with self.subTest(output=output,success=success):
                w=ManagerWindow.__new__(ManagerWindow)
                p=FakeProcess(output,success)
                w.process=p;w.job="action";w.job_context=context;w.closed=False
                results=[];w.native_reply=results.append
                w.on_result(p,None,None)
                self.assertEqual(results,[{**context,"result":"UNKNOWN_FINAL_STATE","reason":"Native helper did not return a usable result"}])
                self.assertIsNone(w.process)
                self.assertIsNone(w.job_context)

    def test_real_effect_lost_helper_response_is_not_redispatched(self):
        # Only a disposable child is signalled. The fixture wrapper performs
        # the real native effect and deliberately drops its response.
        provider=Path(__file__).resolve().parents[1]/"app/providers/linux_native.py"
        sys.path.insert(0,str(provider.parent))
        import linux_native as native
        child=subprocess.Popen(["sleep","30"])
        try:
            target=native.identity(native.boot(),native.proc_stat(child.pid))
            context={"id":"lost-response","target":target,"operation":"suspend"}
            wrapper="import subprocess,sys; subprocess.run(sys.argv[1:],stdout=subprocess.DEVNULL,check=True); sys.exit(7)"
            w=ManagerWindow.__new__(ManagerWindow)
            w.closed=False;w.process=None;w.job=None;w.job_context=None
            results=[]
            loop=GLib.MainLoop()
            w.native_reply=lambda value:(results.append(value),loop.quit())
            w.start_job([sys.executable,"-c",wrapper,sys.executable,str(provider),"action",target,"suspend"],"action",context)
            timer=GLib.timeout_add_seconds(5,lambda:(loop.quit(),False)[1])
            loop.run()
            GLib.source_remove(timer)
            self.assertEqual(len(results),1)
            self.assertEqual(results[0]["id"],context["id"])
            self.assertEqual(results[0]["result"],"UNKNOWN_FINAL_STATE")
            self.assertEqual(results[0]["target"],target)
            self.assertEqual(results[0]["operation"],"suspend")
            self.assertIn(native.proc_stat(child.pid)["state"],{"T","t"})
            self.assertIsNone(w.process)
        finally:
            child.kill()
            child.wait(timeout=3)

if __name__=="__main__":unittest.main()
