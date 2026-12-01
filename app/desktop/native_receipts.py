"""Local native operation receipts, not a source of current machine state.

A request is recorded before launching its helper. An interrupted request is
never replayed; a later reader sees UNKNOWN_FINAL_STATE unless a correlated
final response was durably recorded. Old terminal receipts may be evicted;
unresolved receipts are retained. Storage errors are explicit.
"""
import datetime
import json
import os
from pathlib import Path
import sqlite3

LIMIT = 512
MAX_RECORD = 8192

def utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()

class ReceiptJournal:
    def __init__(self, path=None, limit=LIMIT):
        self.path = Path(path or (Path(os.environ.get("XDG_STATE_HOME", str(Path.home()/".local/state")))/"prime-manager"/"native-operations.sqlite3"))
        self.limit = limit
        if not 1 <= limit <= LIMIT:
            raise ValueError("Invalid receipt capacity")

    def connect(self):
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        c = sqlite3.connect(self.path, timeout=1)
        try:
            c.execute("PRAGMA synchronous=FULL")
            c.execute("CREATE TABLE IF NOT EXISTS receipts (seq INTEGER PRIMARY KEY, id TEXT UNIQUE NOT NULL, unresolved INTEGER NOT NULL, body TEXT NOT NULL)")
            return c
        except Exception:
            c.close()
            raise

    @staticmethod
    def encode(value):
        raw=json.dumps(value,ensure_ascii=True,separators=(",",":"),allow_nan=False)
        if len(raw)>MAX_RECORD:
            raise ValueError("Receipt exceeds local retention limit")
        return raw

    def begin(self, context):
        body={**context,"result":"UNKNOWN_FINAL_STATE","reason":"Helper launch recorded; final outcome not yet recorded","observed":utc(),"historical":True}
        raw=self.encode(body)
        c=self.connect()
        try:
            with c:
                c.execute("BEGIN IMMEDIATE")
                if c.execute("SELECT 1 FROM receipts WHERE id=?",(context["id"],)).fetchone():
                    raise ValueError("Duplicate operation identity; no effect submitted")
                count=c.execute("SELECT count(*) FROM receipts").fetchone()[0]
                if count>=self.limit:
                    old=c.execute("SELECT seq FROM receipts WHERE unresolved=0 ORDER BY seq LIMIT 1").fetchone()
                    if old is None:
                        raise ValueError("Receipt history full of unresolved outcomes")
                    c.execute("DELETE FROM receipts WHERE seq=?",(old[0],))
                c.execute("INSERT INTO receipts(id,unresolved,body) VALUES(?,1,?)",(context["id"],raw))
        finally:
            c.close()

    def finish(self, context, reply):
        # Keep the target and requested parameters from the submitted context.
        # Full large inspection payloads are not retained in the receipt store.
        fields=("result","reason","readback","observed","scope","coverage","captured","property","requested")
        final={**{k:reply[k] for k in fields if k in reply},**context,"historical":True}
        final.setdefault("observed",utc())
        for k in ("reason","readback"):
            if isinstance(final.get(k),str) and len(final[k])>512:
                final[k]=final[k][:512]+"… (receipt truncated)"
        raw=self.encode(final)
        c=self.connect()
        try:
            with c:
                c.execute("BEGIN IMMEDIATE")
                old=c.execute("SELECT body,unresolved FROM receipts WHERE id=?",(context["id"],)).fetchone()
                if old is None:
                    raise ValueError("Submitted receipt missing")
                previous=json.loads(old[0])
                if any(previous.get(k)!=v for k,v in context.items()):
                    raise ValueError("Receipt context mismatch")
                if not old[1] and old[0]!=raw:
                    raise ValueError("Conflicting terminal receipt")
                c.execute("UPDATE receipts SET body=?,unresolved=? WHERE id=?",(raw,int(final.get("result")=="UNKNOWN_FINAL_STATE"),context["id"]))
        finally:
            c.close()

    def list(self):
        c=self.connect()
        try:
            return [json.loads(x[0]) for x in c.execute("SELECT body FROM receipts ORDER BY seq DESC LIMIT ?",(self.limit,))]
        finally:
            c.close()
