"""Verify uncertain helper responses retain the exact submitted context."""
import sys
from pathlib import Path
import unittest
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"app/desktop"))
from manager import ManagerWindow

class FakeProcess:
    def __init__(self,output,success=True):
        self.output=output
        self.success=success
    def communicate_utf8_finish(self,_):
        return True,self.output,""
    def get_successful(self):
        return self.success

class BridgeProof(unittest.TestCase):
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

if __name__=="__main__":unittest.main()
