"""Verify uncertain helper responses retain the exact submitted context."""
import sys
import json
import subprocess
import os
import tempfile
import sqlite3
import time
from pathlib import Path
import unittest
from unittest.mock import patch
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"app/desktop"))
from manager import ManagerWindow, decode_helper_output
from gi.repository import Gio, GLib
from native_receipts import ReceiptJournal

def stable_revision(native,child):
    deadline=time.monotonic()+5
    while time.monotonic()<deadline:
        if child.poll() is not None:
            raise AssertionError("Disposable process exited")
        row=native.process(child.pid,native.boot(),{})
        if row and row["action_revision"] and native.action_revision(child.pid,int(row["start"]))==row["action_revision"]:
            return row["id"],row["action_revision"]
        time.sleep(.025)
    raise AssertionError("Disposable process revision did not stabilize")

class FakeProcess:
    def __init__(self,output,success=True):
        self.output=output
        self.success=success
    def communicate_utf8_finish(self,_):
        return True,self.output,""
    def get_successful(self):
        return self.success

class BridgeProof(unittest.TestCase):
    def setUp(self):
        # Keep fixtures independent of the operator's login session and
        # prevent disposable actions from contending with live Manager use.
        runtime=self.enterContext(tempfile.TemporaryDirectory(prefix="manager-proof-runtime-"))
        self.enterContext(patch.dict(os.environ,{"XDG_RUNTIME_DIR":runtime}))

    def test_helper_parser_rejects_ambiguous_and_oversized_payloads(self):
        for raw in ('{"a":1,"a":2}','{"n":NaN}','{"n":1e999}','{"n":9007199254740993}','{"n":9007199254740993.0}', '['*33+'0'+']'*33, '"'+'a'*65537+'"'):
            with self.subTest(size=len(raw)):
                with self.assertRaises(ValueError):
                    decode_helper_output(raw)
        self.assertEqual(decode_helper_output('{"x":"9007199254740993"}'),{"x":"9007199254740993"})

    def test_failed_helper_retains_receipt(self):
        context={"id":"request-1","target":"process:fixture:123:1","operation":"set-priority","requested":"5"}
        for output,success in [("bad json",True),("{}",True),('{"target":"wrong","operation":"set-priority","result":"SUCCESS"}',True),("{}",False),('{"target":"process:fixture:123:1","operation":"set-priority","result":"FUTURE_ENUM"}',True)]:
            with self.subTest(output=output,success=success):
                w=ManagerWindow.__new__(ManagerWindow)
                p=FakeProcess(output,success)
                w.process=p;w.job="action";w.job_context=context;w.closed=False
                results=[];w.native_reply=results.append
                w.finish_result(p,output,success)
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
            target,revision=stable_revision(native,child)
            context={"id":"lost-response","target":target,"operation":"suspend"}
            wrapper="import subprocess,sys; subprocess.run(sys.argv[1:],stdout=subprocess.DEVNULL,check=True); sys.exit(7)"
            w=ManagerWindow.__new__(ManagerWindow)
            w.closed=False;w.process=None;w.job=None;w.job_context=None
            results=[]
            loop=GLib.MainLoop()
            w.native_reply=lambda value:(results.append(value),loop.quit())
            w.start_job([sys.executable,"-c",wrapper,sys.executable,str(provider),"action",target,"suspend","--revision",revision],"action",context)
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

    def test_durable_receipt_survives_close_after_real_effect(self):
        provider=Path(__file__).resolve().parents[1]/"app/providers/linux_native.py"
        sys.path.insert(0,str(provider.parent))
        import linux_native as native
        child=subprocess.Popen(["sleep","30"])
        try:
            target,revision=stable_revision(native,child)
            context={"id":"closed-client","target":target,"operation":"suspend"}
            wrapper="import subprocess,sys,time; subprocess.run(sys.argv[1:],stdout=subprocess.DEVNULL,check=True); time.sleep(20)"
            with tempfile.TemporaryDirectory() as d:
                path=Path(d)/"receipts.sqlite3"
                w=ManagerWindow.__new__(ManagerWindow)
                w.closed=False;w.process=None;w.job=None;w.job_context=None
                w.receipts=ReceiptJournal(path)
                w.native_reply=lambda value:None
                w.start_job([sys.executable,"-c",wrapper,sys.executable,str(provider),"action",target,"suspend","--revision",revision],"action",context)
                deadline=time.monotonic()+5
                while time.monotonic()<deadline and native.proc_stat(child.pid)["state"] not in {"T","t"}:
                    time.sleep(.02)
                self.assertIn(native.proc_stat(child.pid)["state"],{"T","t"})
                helper=w.process
                w.close()
                helper.wait(None)
                reopened=ReceiptJournal(path)
                rows=reopened.list()
                self.assertEqual(len(rows),1)
                self.assertEqual(rows[0]["id"],context["id"])
                self.assertEqual(rows[0]["result"],"UNKNOWN_FINAL_STATE")
                self.assertTrue(rows[0]["historical"])
                with self.assertRaises(ValueError):reopened.begin(context)
                self.assertIn(native.proc_stat(child.pid)["state"],{"T","t"})
        finally:
            child.kill()
            child.wait(timeout=3)

    def test_receipt_capacity_and_failed_storage(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"receipts.sqlite3"
            j=ReceiptJournal(path,limit=2)
            a={"id":"a","operation":"stop","target":"unit-a"}
            b={"id":"b","operation":"stop","target":"unit-b"}
            c={"id":"c","operation":"stop","target":"unit-c"}
            j.begin(a);j.begin(b)
            with self.assertRaises(ValueError):j.begin(c)
            j.finish(b,{"result":"SUCCESS","reason":"Observed"})
            j.begin(c)
            self.assertEqual({x["id"] for x in j.list()},{"a","c"})
            self.assertTrue(all(x["result"]=="UNKNOWN_FINAL_STATE" for x in j.list()))
            w=ManagerWindow.__new__(ManagerWindow)
            w.closed=False;w.process=None;w.job=None;w.job_context=None
            w.receipts=ReceiptJournal(Path(d)/"missing"/"receipts.sqlite3")
            # A file in place of the parent directory is a real storage error.
            (Path(d)/"missing").write_text("not a directory")
            results=[];w.native_reply=results.append
            w.start_job(["/bin/false"],"action",a)
            self.assertIsNone(w.process)
            self.assertEqual(results[0]["result"],"UNAVAILABLE")
            self.assertEqual(results[0]["id"],a["id"])

    def test_read_only_and_database_full_never_launch_effect(self):
        class ReadOnly(ReceiptJournal):
            def connect(self):
                return sqlite3.connect(self.path.as_uri()+"?mode=ro",uri=True,timeout=1)
        class Full(ReceiptJournal):
            def connect(self):
                c=super().connect()
                pages=c.execute("PRAGMA page_count").fetchone()[0]
                c.execute("PRAGMA max_page_count="+str(pages))
                return c
        with tempfile.TemporaryDirectory() as d:
            for cls,error in ((ReadOnly,sqlite3.SQLITE_READONLY),(Full,sqlite3.SQLITE_FULL)):
                with self.subTest(database=cls.__name__):
                    path=Path(d)/(cls.__name__+".sqlite3")
                    normal=ReceiptJournal(path)
                    self.assertEqual(normal.list(),[])
                    journal=cls(path)
                    context={"id":"storage-failure","operation":"stop","target":"unit-a","requested":"x"*6500}
                    with self.assertRaises(sqlite3.Error) as raised:
                        journal.begin(context)
                    self.assertEqual(raised.exception.sqlite_errorcode & 255,error)
                    self.assertEqual(normal.list(),[])
                    w=ManagerWindow.__new__(ManagerWindow)
                    w.closed=False;w.process=None;w.job=None;w.job_context=None
                    w.receipts=journal
                    results=[];w.native_reply=results.append
                    marker=Path(d)/"should-not-launch"
                    w.start_job([sys.executable,"-c","from pathlib import Path;Path("+repr(str(marker))+").touch()"],"action",context)
                    self.assertIsNone(w.process)
                    self.assertFalse(marker.exists())
                    self.assertEqual(results[0]["result"],"UNAVAILABLE")
                    self.assertEqual(normal.list(),[])

    def test_helper_deadline_keeps_uncertain_receipt_without_replay(self):
        with tempfile.TemporaryDirectory() as d:
            w=ManagerWindow.__new__(ManagerWindow)
            w.closed=False;w.process=None;w.job=None;w.job_context=None
            w.job_deadline_ms=250
            w.receipts=ReceiptJournal(Path(d)/"receipts.sqlite3")
            context={"id":"deadline","target":"unit-a","operation":"stop"}
            loop=GLib.MainLoop()
            results=[]
            w.native_reply=lambda value:(results.append(value),loop.quit())
            # Disposable helper only; no operating-system mutation.
            w.start_job([sys.executable,"-c","import time;time.sleep(30)"],"action",context)
            helper=w.process
            timer=GLib.timeout_add_seconds(4,lambda:(loop.quit(),False)[1])
            loop.run()
            GLib.source_remove(timer)
            helper.wait(None)
            self.assertIsNone(w.process)
            self.assertEqual(len(results),1)
            self.assertEqual(results[0]["result"],"UNKNOWN_FINAL_STATE")
            self.assertEqual(results[0]["id"],context["id"])
            self.assertIn("deadline",results[0]["reason"])
            self.assertEqual(w.receipts.list()[0]["result"],"UNKNOWN_FINAL_STATE")
            # A late completion must not replace or replay the timed-out action.
            w.finish_result(helper,"",False)
            self.assertEqual(len(results),1)

    def test_helper_flood_is_bounded_before_collection(self):
        with tempfile.TemporaryDirectory() as d:
            w=ManagerWindow.__new__(ManagerWindow)
            w.closed=False;w.process=None;w.job=None;w.job_context=None
            w.helper_max_bytes=8192
            w.job_deadline_ms=3000
            w.receipts=ReceiptJournal(Path(d)/"receipts.sqlite3")
            context={"id":"flood","target":"unit-a","operation":"stop"}
            loop=GLib.MainLoop()
            results=[]
            w.native_reply=lambda value:(results.append(value),loop.quit())
            w.start_job([sys.executable,"-c","import os,time;os.write(1,b'x'*1048576);time.sleep(30)"],"action",context)
            helper=w.process
            reader=w.job_reader
            timer=GLib.timeout_add_seconds(5,lambda:(loop.quit(),False)[1])
            loop.run()
            GLib.source_remove(timer)
            helper.wait(None)
            self.assertIsNone(w.process)
            self.assertIsNone(w.job_reader)
            self.assertEqual(len(reader["bytes"]),0)
            self.assertEqual(len(results),1)
            self.assertEqual(results[0]["result"],"UNKNOWN_FINAL_STATE")
            self.assertEqual(w.receipts.list()[0]["result"],"UNKNOWN_FINAL_STATE")
            self.assertIn("usable result",results[0]["reason"])

    def test_native_refresh_expiry_and_duplicates_invalidate_actions(self):
        w=ManagerWindow.__new__(ManagerWindow)
        w.backend="linux";w.instance="fixture";w.closed=False
        w.native_targets=set();w.native_revisions={}
        received=[];w.deliver=received.append
        def send(clock,boot="b",generation="b"):
            data={"schema":"manager.desktop.view.v1",
                "source":{"host":{"id":"h","generation":generation},"transport":{"kind":"LINUX_NATIVE"}},
                "nativeSample":{"boot":boot,"clock":str(clock)},
                "pages":{"Processes":{"rows":[{"nativeTarget":"process:fixture","nativeRevision":"revision"}]}}}
            p=FakeProcess("",True)
            w.process=p;w.job="refresh";w.job_context=None
            w.finish_result(p,json.dumps(data),True)
        stamp=time.monotonic_ns()
        send(stamp)
        self.assertIsNotNone(received[-1]);self.assertEqual(w.native_targets,{"process:fixture"})
        for value in (stamp,stamp-1,stamp-40_000_000_000,stamp+40_000_000_000):
            send(value)
            self.assertIsNone(received[-1]);self.assertFalse(w.native_targets);self.assertFalse(w.native_revisions)
        send(time.monotonic_ns(),boot="other")
        self.assertIsNone(received[-1])
        send(time.monotonic_ns())
        self.assertIsNotNone(received[-1])

    def test_final_receipt_precedes_client_delivery(self):
        with tempfile.TemporaryDirectory() as d:
            w=ManagerWindow.__new__(ManagerWindow)
            context={"id":"delivery-loss","target":"unit-a","operation":"stop"}
            w.receipts=ReceiptJournal(Path(d)/"receipts.sqlite3")
            w.receipts.begin(context)
            value={**context,"result":"SUCCESS","reason":"Observed"}
            result=w.record_result(context,value)
            self.assertEqual(result,value)
            # Simulate client delivery loss by never invoking native_reply.
            reopened=ReceiptJournal(w.receipts.path)
            self.assertEqual(reopened.list()[0]["result"],"SUCCESS")
            with self.assertRaises(ValueError):reopened.begin(context)

    def test_duplicate_request_and_conflicting_terminal_result(self):
        with tempfile.TemporaryDirectory() as d:
            j=ReceiptJournal(Path(d)/"receipts.sqlite3")
            c={"id":"request","target":"unit-a","operation":"stop"}
            j.begin(c)
            with self.assertRaises(ValueError):j.begin({**c,"operation":"start"})
            with self.assertRaises(ValueError):j.finish({**c,"target":"unit-b"},{"result":"SUCCESS"})
            observed={"result":"SUCCESS","observed":"fixture-time","reason":"Observed"}
            j.finish(c,observed)
            j.finish(c,observed)
            with self.assertRaises(ValueError):j.finish(c,{**observed,"result":"FAILED"})
            self.assertEqual(j.list()[0]["result"],"SUCCESS")

if __name__=="__main__":unittest.main()
