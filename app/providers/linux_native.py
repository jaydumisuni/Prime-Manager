"""Native Linux observations and typed process controls for standalone Manager.

No Prime Core dependency. Sources are Linux procfs/sysfs and systemd.
All collection is bounded; unsupported or failed fields are not invented.
"""
import argparse
import datetime
import hashlib
import fcntl
import json
import os
from pathlib import Path
import platform
import pwd
import re
import select
import shutil
import signal
import socket
import stat
import subprocess
import sys
import time
import uuid

PROC = Path("/proc")
SYS = Path("/sys")
MAX_PROCESSES = 4096
MAX_DEVICES = 1024
MAX_TEXT = 1024 * 1024
CLK = os.sysconf("SC_CLK_TCK")
PAGE = os.sysconf("SC_PAGE_SIZE")

def read(path, limit=MAX_TEXT):
    try:
        with Path(path).open("rb") as f:
            data = f.read(limit + 1)
        return data.decode("utf-8", "replace").strip() if len(data) <= limit else None
    except OSError:
        return None

def integer(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None

def entries(path, maximum):
    try:
        with os.scandir(path) as scan:
            result = []
            for item in scan:
                if len(result) == maximum:
                    return result, False
                result.append(item.name)
            return result, True
    except OSError:
        return [], False

def kv(path):
    raw = read(path)
    return {k.strip():v.strip() for k,v in (line.split(":",1) for line in (raw or "").splitlines() if ":" in line)}

def numfield(value):
    return integer(value.split()[0]) if value and value.split() else None

def utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()

def byte(v):
    return None if v is None else str(v) + " B"

def boot():
    return read(PROC / "sys/kernel/random/boot_id", 128)

def proc_stat(pid, task=None):
    base = PROC / str(pid) if task is None else PROC / str(pid) / "task" / str(task)
    raw = read(base / "stat", 16384)
    if not raw:
        return None
    try:
        left, right = raw.index("("), raw.rindex(")")
        p = raw[right + 2:].split()
        return dict(pid=int(raw[:left].strip()), name=raw[left+1:right], state=p[0],
                    ppid=int(p[1]), minor=int(p[7]), major=int(p[9]),
                    ticks=int(p[11])+int(p[12]), nice=int(p[16]),
                    threads=int(p[17]), start=int(p[19]), virtual=int(p[20]),
                    rss=max(0,int(p[21]))*PAGE, image_layout=p[23:26])
    except (ValueError, IndexError):
        return None

def identity(b, stat):
    return f"process:{b}:{stat['pid']}:{stat['start']}"

def link(path):
    try:
        return os.readlink(path)
    except OSError:
        return None

def revision_facts(pid, current, status, cgroup):
    """Observable action-relevant state, not an atomic Linux exec generation."""
    if not current or not cgroup or not all(status.get(k) for k in ("Uid","Gid")):
        return None
    layout=current.get("image_layout",[])
    if len(layout)!=3 or not any(x not in {"0","1"} for x in layout):
        return None
    try:
        exe=(PROC/str(pid)/"exe").stat()
        return [current["start"],current["ppid"],exe.st_dev,exe.st_ino,layout,
                status["Uid"],status["Gid"],cgroup]
    except OSError:
        return None

def action_revision(pid,start):
    path=PROC/str(pid)
    def sample():
        current=proc_stat(pid)
        if not current or current["start"]!=start:
            return None
        return revision_facts(pid,current,kv(path/"status"),read(path/"cgroup",16384))
    first=sample()
    second=sample()
    if first is None or first!=second:
        return None
    return hashlib.sha256(json.dumps(first,separators=(",",":")).encode()).hexdigest()

def revision_matches(pid,start,revision):
    return revision is None or (isinstance(revision,str) and re.fullmatch(r"[0-9a-f]{64}",revision) is not None and action_revision(pid,start)==revision)

def process(pid, b, accounts):
    a = proc_stat(pid)
    sampled = str(time.monotonic_ns())
    if a is None:
        return None
    path = PROC / str(pid)
    status = kv(path / "status")
    uid = numfield(status.get("Uid"))
    if uid is not None and uid not in accounts:
        try:
            accounts[uid] = pwd.getpwuid(uid).pw_name
        except KeyError:
            accounts[uid] = str(uid)
    cg = read(path / "cgroup", 16384)
    unified = next((line[3:] for line in (cg or "").splitlines() if line.startswith("0::")), None)
    exe = link(path / "exe")
    first_revision=revision_facts(pid,a,status,cg)
    last = proc_stat(pid)
    if not last or last["start"] != a["start"]:
        return None
    second_revision=revision_facts(pid,last,kv(path/"status"),read(path/"cgroup",16384))
    revision=hashlib.sha256(json.dumps(first_revision,separators=(",",":")).encode()).hexdigest() if first_revision is not None and first_revision==second_revision and exe==link(path/"exe") else None
    a.update(id=identity(b, a), action_revision=revision, sampled_ns=sampled, uid=uid, owner=accounts.get(uid), cgroup=unified,
             executable=exe, swap=numfield(status.get("VmSwap")),
             affinity=(status.get("Cpus_allowed_list") or "").strip() or None)
    a.pop("image_layout",None)
    for field in ("ticks","start","virtual","rss"):
        a[field] = str(a[field])
    return a

def command_result(args, timeout=2):
    # Fixed internal call sites. Bound bytes while collecting, not afterward.
    deadline=time.monotonic()+timeout
    child=None
    try:
        child=subprocess.Popen(args,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,
                               stderr=subprocess.DEVNULL,
                               env={**os.environ,"LC_ALL":"C","SYSTEMD_COLORS":"0","SYSTEMD_PAGER":""})
        data=bytearray()
        while True:
            left=deadline-time.monotonic()
            if left<=0 or not select.select([child.stdout],[],[],left)[0]:
                return None
            chunk=os.read(child.stdout.fileno(),min(65536,MAX_TEXT-len(data)+1))
            if not chunk:break
            if len(data)+len(chunk)>MAX_TEXT:return None
            data.extend(chunk)
        status=child.wait(timeout=max(0,deadline-time.monotonic()))
        return status,data.decode("utf-8","replace")
    except (OSError,subprocess.TimeoutExpired):
        return None
    finally:
        if child is not None:
            if child.poll() is None:child.kill();child.wait()
            child.stdout.close()

def command(args,timeout=2):
    result=command_result(args,timeout)
    return result[1] if result is not None and result[0]==0 else None

UNIT_FIELDS=("Id","LoadState","ActiveState","SubState","InvocationID","FragmentPath","DropInPaths",
             "NeedDaemonReload","UnitFileState","MainPID","NRestarts","Result","Requires","Wants","After","Type",
             "ControlGroup","CPUWeight","CPUQuotaPerSecUSec","CPUQuotaPeriodUSec","MemoryMax","MemoryHigh",
             "MemorySwapMax","TasksMax","AllowedCPUs","EffectiveCPUs","IOWeight","RuntimeMaxUSec")
UNIT_NAME=re.compile(r"[A-Za-z0-9_.@:\\-]{1,240}\.service")

TRIGGER_NAME=re.compile(r"[A-Za-z0-9_.@:\\-]{1,240}\.(?:timer|socket|path)")
TRIGGER_FIELDS=("Id","LoadState","ActiveState","SubState","InvocationID","FragmentPath","DropInPaths",
    "NeedDaemonReload","UnitFileState","Triggers","TriggeredBy","Result","NextElapseUSecRealtime",
    "NextElapseUSecMonotonic","LastTriggerUSec","TimersCalendar","TimersMonotonic","Listen","Paths")

def unit_prefix(scope):
    if scope not in {"system","user"}:
        raise ValueError("Unsupported service scope")
    return ["systemctl",*(["--user"] if scope=="user" else []),"--no-pager","--no-ask-password"]

def unit_records(scope,names,fields=UNIT_FIELDS):
    if not names:
        return {}
    raw=command(unit_prefix(scope)+["show","--property="+",".join(fields),"--",*names],timeout=3)
    result={}
    for block in (raw or "").split("\n\n"):
        values=dict(line.split("=",1) for line in block.splitlines() if "=" in line)
        name=values.get("Id")
        if name in names and name not in result:
            result[name]=values
    return result

def unit_definition_revision(values):
    """Observed unit-file metadata; not an atomic systemd definition fence.

    Only stat the manager-reported fragment/drop-ins, never read their contents
    or execute them. Refuse mutations if a regular definition cannot be observed.
    """
    fragment=values.get("FragmentPath","")
    dropins=values.get("DropInPaths","").split()
    if not fragment or len(dropins)>64:
        return None
    facts=[]
    try:
        for name in [fragment,*dropins]:
            if not name.startswith("/") or len(name)>4096:
                return None
            st=Path(name).stat()
            if not stat.S_ISREG(st.st_mode):
                return None
            facts.append([name,st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns])
    except OSError:
        return None
    return hashlib.sha256(json.dumps(facts,separators=(",",":")).encode()).hexdigest()

def unit_token(scope, values):
    name=values.get("Id","")
    if not UNIT_NAME.fullmatch(name) or values.get("LoadState")!="loaded" or values.get("NeedDaemonReload")!="no":
        return None
    # Definition-level operation; current activation is a precondition, not a
    # promise that systemd exposes an atomic compare-and-swap activation API.
    fields=("Id","LoadState","FragmentPath","DropInPaths","NeedDaemonReload","UnitFileState","ActiveState","InvocationID","ControlGroup")
    definition=unit_definition_revision(values)
    if definition is None:
        return None
    revision=hashlib.sha256(json.dumps([definition,*[values.get(k) for k in fields]],separators=(",",":")).encode()).hexdigest()
    b=boot()
    return f"service:{b}:{scope}:{name}:{revision}" if b else None

def activation_token(scope,values):
    name=values.get("Id","")
    if scope not in {"system","user"} or not TRIGGER_NAME.fullmatch(name) or values.get("LoadState")!="loaded" or values.get("NeedDaemonReload")!="no":
        return None
    definition=unit_definition_revision(values)
    b=boot()
    if definition is None or not b:return None
    fields=("Id","LoadState","FragmentPath","DropInPaths","NeedDaemonReload","UnitFileState","ActiveState","InvocationID","Triggers")
    revision=hashlib.sha256(json.dumps([definition,*[values.get(k) for k in fields]],separators=(",",":")).encode()).hexdigest()
    return f"activation:{b}:{scope}:{name}:{revision}"

def parse_activation(target):
    if not isinstance(target,str) or len(target)>400:raise ValueError("Invalid activation target")
    parts=target.split(":",3)
    if len(parts)!=4 or parts[0]!="activation" or parts[1]!=boot() or parts[2] not in {"system","user"}:
        raise ValueError("Activation source changed")
    name,sep,rev=parts[3].rpartition(":")
    if not sep or not TRIGGER_NAME.fullmatch(name) or not re.fullmatch(r"[0-9a-f]{64}",rev):
        raise ValueError("Invalid activation identity")
    return parts[2],name

def activation_detail(target):
    scope,name=parse_activation(target)
    current=unit_records(scope,[name],TRIGGER_FIELDS).get(name,{})
    if activation_token(scope,current)!=target:
        return {"target":target,"state":"UNAVAILABLE","reason":"Trigger definition or activation changed","sections":[]}
    return {"target":target,"state":"PARTIAL","observed":utc(),"sections":[
        {"title":"Activation trigger","state":"PARTIAL","reason":"Native systemd trigger properties; enabling is distinct from starting","facts":current},
        {"title":"Triggered units","state":"PARTIAL" if current.get("Triggers") else "UNAVAILABLE",
         "reason":"Reported trigger relationship, not a guarantee of execution","facts":{"Triggers":current.get("Triggers")}}]}

def activation_action(target,operation):
    verbs={"start-activation":"start","stop-activation":"stop","enable-activation":"enable","disable-activation":"disable"}
    result={"id":str(uuid.uuid4()),"target":target,"operation":operation,"observed":utc(),"result":"UNAVAILABLE"}
    submitted=False
    try:
        if operation not in verbs:raise ValueError("Unsupported activation action")
        scope,name=parse_activation(target)
        before=unit_records(scope,[name],TRIGGER_FIELDS).get(name,{})
        if activation_token(scope,before)!=target:
            return {**result,"reason":"Trigger definition or activation changed"}
        definition=unit_definition_revision(before)
        verb=verbs[operation]
        field,wanted=("UnitFileState","enabled" if verb=="enable" else "disabled") if verb in {"enable","disable"} else ("ActiveState","active" if verb=="start" else "inactive")
        if before.get(field)==wanted:
            return {**result,"result":"ALREADY_SATISFIED","reason":"Selected state already observed","readback":wanted}
        if verb in {"enable","disable"} and before.get(field) not in {"enabled","disabled"}:
            return {**result,"reason":"Persistent enable/disable does not apply to the reported unit-file state"}
        if definition is None or activation_token(scope,before)!=target:
            return {**result,"reason":"Trigger definition changed before submission"}
        submitted=True
        reply=subprocess.run(unit_prefix(scope)+[verb,"--",name],stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=12,check=False)
        after=unit_records(scope,[name],TRIGGER_FIELDS).get(name,{})
        verified=reply.returncode==0 and after.get("Id")==name and after.get("NeedDaemonReload")=="no" and unit_definition_revision(after)==definition and after.get(field)==wanted
        return {**result,"result":"SUCCESS" if verified else "UNKNOWN_FINAL_STATE",
                "reason":"Systemd requested trigger state independently observed" if verified else "Trigger effect not confirmed; inspect current state",
                "readback":after.get(field),"after":after}
    except (ValueError,OSError,subprocess.TimeoutExpired) as exc:
        return {**result,"result":"UNKNOWN_FINAL_STATE" if submitted else "UNAVAILABLE","reason":str(exc)}

def parse_unit(target):
    if not isinstance(target,str) or len(target)>400:
        raise ValueError("Invalid service target")
    p=target.split(":",3)
    if len(p)!=4 or p[0]!="service" or p[1]!=boot() or p[2] not in {"system","user"}:
        raise ValueError("Service source changed")
    name,sep,revision=p[3].rpartition(":")
    if not sep or not UNIT_NAME.fullmatch(name) or not re.fullmatch(r"[0-9a-f]{64}",revision):
        raise ValueError("Invalid unit identity")
    return p[2],name

# Runtime service resource controls use systemd's typed SetUnitProperties path.
# No raw cgroup writes or persistent unit-file changes. Readback is the local
# kernel constraint, not a claim about stronger ancestor constraints.
RESOURCE_FIELDS = {
    "CPUWeight": ("cpu", "cpu.weight", "CPU weight (1–10000)"),
    "CPUQuota": ("cpu", "cpu.max", "CPU quota (% of one logical CPU, or max)"),
    "MemoryHigh": ("memory", "memory.high", "Memory high (bytes or max)"),
    "MemoryMax": ("memory", "memory.max", "Memory maximum (bytes or max)"),
    "MemorySwapMax": ("memory", "memory.swap.max", "Swap maximum (bytes or max)"),
    "TasksMax": ("pids", "pids.max", "Task maximum (count or max)"),
    "AllowedCPUs": ("cpuset", "cpuset.cpus", "CPU affinity set (e.g. 0-3,5)"),
    "IOWeight": ("io", "io.weight", "I/O weight (1–10000)"),
    "IOReadBandwidthMax": ("io", "io.max", "Read bandwidth (major:minor bytes/s or max)"),
    "IOWriteBandwidthMax": ("io", "io.max", "Write bandwidth (major:minor bytes/s or max)"),
}

def group_path(unit, *, read_only=False):
    path = unit.get("ControlGroup","")
    if not path.startswith("/") or (path=="/" and not read_only) or ".." in Path(path).parts:
        return None
    root=SYS/"fs/cgroup"
    group=root/path.lstrip("/")
    try:
        resolved=group.resolve(strict=True)
        if not resolved.is_relative_to(root.resolve()) or not resolved.is_dir():
            return None
        return resolved
    except OSError:
        return None

def group_facts(unit):
    group=group_path(unit)
    if group is None:
        return {}, []
    local={}
    parent_controllers=(read(group.parent/"cgroup.controllers",4096) or "").split()
    active_controllers=(read(group.parent/"cgroup.subtree_control",4096) or "").split()
    choices=[]
    for key,(controller,file,label) in RESOURCE_FIELDS.items():
        current=read(group/file,16384)
        if current is not None:
            local[file]=current
        # systemd can activate a controller that is available to the parent,
        # but do not promise it will successfully do so on every host.
        if controller in parent_controllers or controller in active_controllers:
            choices.append({"property":key,"label":label,"current":current})
    for file in ("cpuset.cpus.effective","memory.current","pids.current","cpu.stat","io.stat","cgroup.events"):
        if (v:=read(group/file,16384)) is not None:
            local[file]=v
    return local, choices

def cpus(value):
    if not re.fullmatch(r"[0-9]{1,5}(?:-[0-9]{1,5})?(?:,[0-9]{1,5}(?:-[0-9]{1,5})?)*",value):
        raise ValueError("Use a comma-separated CPU list or ranges")
    result=set()
    for part in value.split(","):
        a,sep,b=part.partition("-")
        start,end=int(a),int(b) if sep else int(a)
        if end<start or end>65535 or end-start>4096:
            raise ValueError("Invalid CPU range")
        result.update(range(start,end+1))
        if len(result)>4096:
            raise ValueError("CPU set too large")
    return result

def resource_request(key,value):
    if key not in RESOURCE_FIELDS or not isinstance(value,str) or len(value)>256:
        raise ValueError("Unsupported resource property or value")
    value=value.strip()
    if key=="AllowedCPUs":
        requested=cpus(value)
        return value,requested
    if key in {"IOReadBandwidthMax","IOWriteBandwidthMax"}:
        match=re.fullmatch(r"([0-9]{1,7}:[0-9]{1,7}) (max|[1-9][0-9]{0,18})",value)
        if not match:
            raise ValueError("Use major:minor followed by bytes/s or max")
        device=Path("/dev/block")/match[1]
        if not stat.S_ISBLK(device.stat().st_mode):
            raise ValueError("Block device not present")
        st=device.stat()
        if f"{os.major(st.st_rdev)}:{os.minor(st.st_rdev)}"!=match[1]:
            raise ValueError("Block device changed")
        rate=match[2]
        if rate!="max" and int(rate)>2**63-1:
            raise ValueError("Rate outside native range")
        return f"{device} "+("infinity" if rate=="max" else rate),(match[1],rate)
    if value=="max" and key in {"CPUQuota","MemoryHigh","MemoryMax","MemorySwapMax","TasksMax"}:
        return ("" if key=="CPUQuota" else "infinity"),"max"
    if not re.fullmatch(r"0|[1-9][0-9]{0,18}",value):
        raise ValueError("Use a decimal integer or supported max value")
    n=int(value)
    if key in {"CPUWeight","IOWeight","CPUQuota"}:
        if not 1<=n<=10000:
            raise ValueError("Value outside 1–10000")
    elif n>2**63-1 or (key=="TasksMax" and n<1):
        raise ValueError("Value outside native range")
    if key.startswith("Memory") and n % PAGE:
        raise ValueError(f"Use a byte value divisible by the native page size ({PAGE})")
    return (value+"%" if key=="CPUQuota" else value),n

def resource_matches(key,expected,raw):
    if raw is None:
        return False
    try:
        if key=="CPUQuota":
            quota,period=raw.split()
            return quota=="max" if expected=="max" else quota!="max" and abs(int(quota)*100-int(period)*expected)<=100
        if key=="AllowedCPUs":
            return cpus(raw)==expected
        if key=="IOWeight":
            return any(line.split()==["default",str(expected)] for line in raw.splitlines())
        if key in {"IOReadBandwidthMax","IOWriteBandwidthMax"}:
            device,rate=expected
            field="rbps" if key=="IOReadBandwidthMax" else "wbps"
            for line in raw.splitlines():
                words=line.split()
                if words and words[0]==device:
                    values=dict(x.split("=",1) for x in words[1:] if "=" in x)
                    return values.get(field,"max")==rate
            return rate=="max"
        # Memory requests are page-aligned, so require exact kernel readback.
        if expected=="max":
            return raw=="max"
        if key.startswith("Memory"):
            return int(raw)==expected
        return int(raw)==expected
    except (ValueError,TypeError):
        return False

RUNTIME_DROPIN="90-prime-manager-runtime.conf"
RUNTIME_HEADER="# Prime Manager runtime duration v1"
def runtime_editor_supported():
    # Feature detection, not a distribution/version assumption. Older
    # systemctl (including Ubuntu 24.04's 255) lacks edit --stdin.
    help_text=command(["systemctl","--help"])
    return bool(help_text and re.search(r"(?m)^\s*--stdin(?:\s|$)",help_text)
                and re.search(r"(?m)^\s*--drop-in=NAME(?:\s|$)",help_text))

def runtime_request(value):
    if value=="max":return "infinity","18446744073709551615"
    if not isinstance(value,str) or not re.fullmatch(r"[1-9][0-9]{0,12}",value):
        raise ValueError("Use positive whole seconds or max")
    micros=int(value)*1000000
    if micros>=2**64-1:raise ValueError("Duration outside native range")
    return value+"s",str(micros)

def runtime_readback(scope,name):
    prefix=["busctl",* (["--user"] if scope=="user" else ["--system"]),"--no-pager"]
    bus="org.freedesktop.systemd1"
    raw=command(prefix+["call",bus,"/org/freedesktop/systemd1",bus+".Manager","LoadUnit","s",name],timeout=3)
    match=re.fullmatch(r'o "(/org/freedesktop/systemd1/unit/[A-Za-z0-9_]+)"\s*',raw or "")
    if not match:return None
    raw=command(prefix+["get-property",bus,match[1],bus+".Service","RuntimeMaxUSec"],timeout=3)
    match=re.fullmatch(r"t ([0-9]{1,20})\s*",raw or "")
    return match[1] if match and int(match[1])<2**64 else None

def runtime_dropin_path(scope,name):
    if scope=="system":root=Path("/run/systemd/system")
    elif scope=="user":root=Path(os.environ.get("XDG_RUNTIME_DIR",f"/run/user/{os.getuid()}"))/"systemd/user"
    else:raise ValueError("Unsupported service scope")
    if not root.is_absolute() or not UNIT_NAME.fullmatch(name):raise ValueError("Invalid runtime definition location")
    return root/(name+".d")/RUNTIME_DROPIN

def runtime_basis(values,managed_path):
    # Exclude only this unit's exact temporary definition, not inherited
    # drop-ins or persistent files with the same basename.
    rest=[p for p in values.get("DropInPaths","").split() if Path(p)!=managed_path]
    return unit_definition_revision({**values,"DropInPaths":" ".join(rest)})

def runtime_override_owned(values,managed_path):
    paths=[Path(p) for p in values.get("DropInPaths","").split()]
    if any(p.name==RUNTIME_DROPIN and p!=managed_path for p in paths):return False
    if managed_path.is_symlink() or managed_path.parent.is_symlink():return False
    if not managed_path.exists():return managed_path not in paths
    if managed_path not in paths or not managed_path.is_file():return False
    content=read(managed_path,4096)
    return bool(content and re.fullmatch(re.escape(RUNTIME_HEADER)+r"\n\[Service\]\nRuntimeMaxSec=(?:infinity|[1-9][0-9]{0,12}s)",content))

def runtime_duration_action(target,value):
    result={"id":str(uuid.uuid4()),"target":target,"operation":"set-resource","property":"RuntimeMaxSec",
            "requested":value,"observed":utc(),"result":"UNAVAILABLE"}
    submitted=False
    try:
        setting,expected=runtime_request(value)
        if not runtime_editor_supported():
            return {**result,"reason":"Installed systemctl lacks typed stdin/drop-in editing; runtime duration remains observable"}
        scope,name=parse_unit(target)
        before=unit_records(scope,[name]).get(name,{})
        if unit_token(scope,before)!=target or before.get("Type")=="oneshot":
            return {**result,"reason":"Selected service changed or runtime duration does not apply to oneshot"}
        previous=runtime_readback(scope,name)
        if previous is None:return {**result,"reason":"Exact native runtime-duration readback unavailable"}
        result["before"]=previous
        managed_path=runtime_dropin_path(scope,name)
        basis=runtime_basis(before,managed_path)
        if basis is None:return {**result,"reason":"Service definition unavailable"}
        if not runtime_override_owned(before,managed_path):
            return {**result,"reason":"Existing runtime override location or contents do not match Manager's typed duration file"}
        if unit_token(scope,unit_records(scope,[name]).get(name,{}))!=target:
            return {**result,"reason":"Service changed before definition edit"}
        submitted=True
        reply=subprocess.run(unit_prefix(scope)+["--runtime","--stdin","--drop-in="+RUNTIME_DROPIN,"edit","--",name],
            input=(RUNTIME_HEADER+"\n[Service]\nRuntimeMaxSec="+setting+"\n").encode(),
            stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=12,check=False)
        after=unit_records(scope,[name]).get(name,{})
        readback=runtime_readback(scope,name)
        final=unit_records(scope,[name]).get(name,{})
        verified=(reply.returncode==0 and after.get("Id")==name and after.get("NeedDaemonReload")=="no" and
            runtime_basis(after,managed_path)==basis and after.get("InvocationID")==before.get("InvocationID") and
            after.get("ActiveState")==before.get("ActiveState") and
            str(managed_path) in after.get("DropInPaths","").split() and runtime_override_owned(after,managed_path) and
            readback==expected and unit_token(scope,after) is not None and unit_token(scope,final)==unit_token(scope,after))
        return {**result,"result":"SUCCESS" if verified else "UNKNOWN_FINAL_STATE",
                "reason":"Runtime definition limit observed; no restart requested; effect applies subject to systemd activation semantics" if verified else "Runtime definition edit or exact readback not confirmed",
                "readback":readback,"scope":"RUNTIME_DEFINITION_MICROSECONDS","observed":utc()}
    except (ValueError,OSError,subprocess.TimeoutExpired) as exc:
        return {**result,"result":"UNKNOWN_FINAL_STATE" if submitted else "UNAVAILABLE","reason":str(exc)}

def resource_action(target,property_name,value):
    if property_name=="RuntimeMaxSec":return runtime_duration_action(target,value)
    result={"id":str(uuid.uuid4()),"target":target,"operation":"set-resource","property":property_name,
            "requested":value,"observed":utc(),"result":"UNAVAILABLE"}
    submitted=False
    try:
        scope,name=parse_unit(target)
        before=unit_records(scope,[name]).get(name,{})
        if unit_token(scope,before)!=target or before.get("ActiveState")!="active" or not before.get("InvocationID"):
            return {**result,"reason":"Selected active service changed"}
        group=group_path(before)
        local,choices=group_facts(before)
        if group is None or property_name not in {x["property"] for x in choices}:
            return {**result,"reason":"Controller is unavailable for this service"}
        setting,expected=resource_request(property_name,value)
        group_identity=(group.stat().st_dev,group.stat().st_ino)
        filename=RESOURCE_FIELDS[property_name][1]
        result["before"]=local.get(filename)
        submitted=True
        reply=subprocess.run(unit_prefix(scope)+["--runtime","set-property","--",name,property_name+"="+setting],
                             stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,
                             timeout=12,check=False)
        after=unit_records(scope,[name]).get(name,{})
        if (after.get("InvocationID")!=before["InvocationID"] or after.get("ActiveState")!="active" or
            after.get("ControlGroup")!=before["ControlGroup"] or group_path(after)!=group or
            after.get("FragmentPath")!=before.get("FragmentPath") or after.get("NeedDaemonReload")!="no" or
            (group.stat().st_dev,group.stat().st_ino)!=group_identity):
            return {**result,"result":"UNKNOWN_FINAL_STATE","reason":"Service or cgroup changed after submission"}
        readback=read(group/filename,16384)
        effective=read(group/"cpuset.cpus.effective",8192) if property_name=="AllowedCPUs" else None
        observed=reply.returncode==0 and resource_matches(property_name,expected,readback)
        return {**result,"result":"SUCCESS" if observed else "UNKNOWN_FINAL_STATE",
                "reason":"Local kernel constraint observed; ancestor constraints may be stronger" if observed else "Requested kernel constraint not confirmed",
                "readback":readback,"effective_cpus":effective,"observed":utc()}
    except (ValueError,OSError,subprocess.TimeoutExpired) as exc:
        return {**result,"result":"UNKNOWN_FINAL_STATE" if submitted else "UNAVAILABLE","reason":str(exc)}

SERVICE_DETAIL_FIELDS=("Id","User","Group","DynamicUser","Type","ExecMainCode","ExecMainStatus",
    "ExecMainStartTimestampMonotonic","ExecMainExitTimestampMonotonic","ActiveEnterTimestampMonotonic",
    "InactiveEnterTimestampMonotonic","TriggeredBy","Triggers","PartOf","BindsTo","Before","Requisite",
    "Conflicts","RequiredBy","WantedBy","CPUUsageNSec","MemoryCurrent","MemoryPeak","TasksCurrent",
    "IOReadBytes","IOWriteBytes","OOMPolicy","OOMScoreAdjust","NRestarts","Result","InvocationID")

def service_history(scope,name):
    # Selected service only, current boot only. No invocation attribution
    # inferred from a unit name; each event retains its own source identifier.
    unit_flag="--user-unit=" if scope=="user" else "--unit="
    args=["journalctl","--no-pager","--quiet","--boot","--lines=64","--output=json",
          "--output-fields=MESSAGE_ID,PRIORITY,_SYSTEMD_INVOCATION_ID,INVOCATION_ID,UNIT,USER_UNIT,EXIT_CODE,EXIT_STATUS,JOB_RESULT,UNIT_RESULT,SERVICE_RESULT",unit_flag+name]
    if scope=="user":args.insert(1,"--user")
    raw=command(args,timeout=3)
    rows=[]
    for line in (raw or "").splitlines()[:64]:
        try:event=json.loads(line)
        except (ValueError,TypeError):continue
        if not isinstance(event,dict) or event.get("_BOOT_ID")!=(boot() or "").replace("-",""):continue
        cursor=event.get("__CURSOR")
        if not isinstance(cursor,str) or not cursor or len(cursor)>4096:continue
        def field(k):
            value=event.get(k)
            return value if isinstance(value,str) and len(value)<=4096 else None
        rows.append({"id":cursor,"values":{"Realtime (µs)":field("__REALTIME_TIMESTAMP"),
                     "Boot monotonic (µs)":field("__MONOTONIC_TIMESTAMP"),"Invocation":field("_SYSTEMD_INVOCATION_ID"),
                     "Message ID":field("MESSAGE_ID"),"Priority":field("PRIORITY"),
                     "Manager invocation":field("INVOCATION_ID"),"Reported unit":field("USER_UNIT" if scope=="user" else "UNIT"),
                     "Exit code":field("EXIT_CODE"),"Exit status":field("EXIT_STATUS"),"Job result":field("JOB_RESULT"),
                     "Unit result":field("UNIT_RESULT"),"Service result":field("SERVICE_RESULT")}})
    return {"title":"Activation history","state":"PARTIAL" if rows else "UNAVAILABLE",
            "reason":"Bounded journal metadata, current boot, selected unit; not a complete activation or crash history",
            "columns":["Realtime (µs)","Boot monotonic (µs)","Invocation","Message ID","Priority",
                       "Manager invocation","Reported unit","Exit code","Exit status","Job result","Unit result","Service result"],"rows":rows}

def memory_event_observations(group):
    # memory.events includes descendants; .local is the selected cgroup only.
    # Retained counters belong to the current cgroup instance, not a historic
    # process, and an absent counter is not zero.
    facts={}
    if group is not None:
        try:
            before=group.stat()
            for filename in ("memory.events","memory.events.local"):
                for line in (read(group/filename,8192) or "").splitlines():
                    parts=line.split()
                    if len(parts)==2 and parts[0] in {"low","high","max","oom","oom_kill","oom_group_kill","sock_throttled"} and re.fullmatch(r"[0-9]{1,20}",parts[1]) and int(parts[1])<2**64:
                        facts[filename+" "+parts[0]]=str(int(parts[1]))
            after=group.stat()
            if (before.st_dev,before.st_ino)!=(after.st_dev,after.st_ino):facts={}
        except OSError:facts={}
    return facts

def service_detail(target):
    scope,name=parse_unit(target)
    current=unit_records(scope,[name]).get(name,{})
    if unit_token(scope,current)!=target:
        return {"target":target,"state":"UNAVAILABLE","reason":"Service changed","sections":[]}
    local, choices=group_facts(current)
    extra=unit_records(scope,[name],SERVICE_DETAIL_FIELDS).get(name,{})
    if extra.get("InvocationID")!=current.get("InvocationID"):extra={}
    history=service_history(scope,name)
    events=memory_event_observations(group_path(current))
    sections=[
        {"title":"Runtime duration","state":"PARTIAL" if current.get("RuntimeMaxUSec") else "UNAVAILABLE",
         "reason":"Runtime definition control uses native systemd edit, separate from cgroup mutation; enforcement on next activation must be verified",
         "facts":{"Service runtime limit":current.get("RuntimeMaxUSec")}},
        {"title":"Local cgroup constraints","state":"PARTIAL" if local else "UNAVAILABLE","reason":"Local kernel values; ancestor constraints may be stronger","facts":local},
        {"title":"Service definition and activation","state":"PARTIAL","reason":"systemd reported properties","facts":current},
        {"title":"Dependencies / failure graph","state":"PARTIAL","reason":"Reported dependency edges, not inferred failure causality",
         "facts":{k:current.get(k) for k in ("Requires","Wants","After","Result")}|{k:extra[k] for k in ("Before","PartOf","BindsTo","Requisite","Conflicts","RequiredBy","WantedBy","TriggeredBy","Triggers") if k in extra}},
        {"title":"Activation and exit accounting","state":"PARTIAL" if extra else "UNAVAILABLE",
         "reason":"Selected systemd activation; native exit code/status, monotonic timestamps and restart count; not inferred process history",
         "facts":{k:extra[k] for k in ("InvocationID","Type","ExecMainCode","ExecMainStatus","ExecMainStartTimestampMonotonic","ExecMainExitTimestampMonotonic","ActiveEnterTimestampMonotonic","InactiveEnterTimestampMonotonic","NRestarts","Result","OOMPolicy","OOMScoreAdjust") if k in extra}},
        {"title":"Resource attribution","state":"PARTIAL" if extra else "UNAVAILABLE",
         "reason":"Systemd accounting for the selected service; not exclusive application ownership or startup-only cost",
         "facts":{k:extra[k] for k in ("CPUUsageNSec","MemoryCurrent","MemoryPeak","TasksCurrent","IOReadBytes","IOWriteBytes","User","Group","DynamicUser") if k in extra and extra[k] not in ("","[not set]","18446744073709551615")}},
        {"title":"Memory pressure / OOM evidence","state":"PARTIAL" if events or extra.get("Result") else "UNAVAILABLE",
         "reason":"Current cgroup counters and selected service result; hierarchical and local counters are separate. Not a complete OOM history or process attribution.",
         "facts":{**events,"Service result":extra.get("Result"),"OOM policy":extra.get("OOMPolicy")}},
        history]
    after=unit_records(scope,[name]).get(name,{})
    if unit_token(scope,after)!=target:
        return {"target":target,"state":"UNAVAILABLE","reason":"Service changed during inspection","sections":[]}
    return {"target":target,"state":"PARTIAL","observed":utc(),"sections":sections}

def service_action(target,operation):
    verbs={"start-service":"start","stop-service":"stop","restart-service":"restart",
           "enable-service":"enable","disable-service":"disable","freeze-service":"freeze","thaw-service":"thaw"}
    result={"id":str(uuid.uuid4()),"target":target,"operation":operation,"observed":utc(),"result":"UNAVAILABLE"}
    submitted=False
    try:
        if operation not in verbs:
            raise ValueError("Unsupported unit action")
        scope,name=parse_unit(target)
        before=unit_records(scope,[name]).get(name,{})
        if unit_token(scope,before)!=target:
            return {**result,"reason":"Service definition or activation changed"}
        definition=unit_definition_revision(before)
        if definition is None or unit_token(scope,before)!=target:
            return {**result,"reason":"Service definition changed or is unavailable"}
        verb=verbs[operation]
        if verb in {"freeze","thaw"}:
            group=group_path(before)
            if before.get("ActiveState")!="active" or group is None or not (group/"cgroup.freeze").exists():
                return {**result,"reason":"Cgroup freezer unavailable"}
            expected="1" if verb=="freeze" else "0"
            group_identity=(group.stat().st_dev,group.stat().st_ino)
            submitted=True
            reply=subprocess.run(unit_prefix(scope)+[verb,"--",name],stdin=subprocess.DEVNULL,
                                 stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=12,check=False)
            after=unit_records(scope,[name]).get(name,{})
            if after.get("InvocationID")!=before.get("InvocationID") or unit_definition_revision(after)!=definition or group_path(after)!=group or (group.stat().st_dev,group.stat().st_ino)!=group_identity:
                return {**result,"result":"UNKNOWN_FINAL_STATE","reason":"Workload changed after freezer request"}
            events=dict(line.split(None,1) for line in (read(group/"cgroup.events",4096) or "").splitlines())
            observed=reply.returncode==0 and events.get("frozen")==expected
            return {**result,"result":"SUCCESS" if observed else "UNKNOWN_FINAL_STATE",
                    "reason":"Workload freezer state observed" if observed else "Freezer result not confirmed",
                    "readback":events.get("frozen")}
        if verb in {"enable","disable"} and before.get("UnitFileState") not in {"enabled","disabled"}:
            return {**result,"reason":"Persistent activation change unsupported for this unit state"}
        if verb=="start" and before.get("ActiveState")=="active":
            return {**result,"result":"ALREADY_SATISFIED","reason":"Unit already active"}
        if verb=="stop" and before.get("ActiveState")=="inactive":
            return {**result,"result":"ALREADY_SATISFIED","reason":"Unit already inactive"}
        try:
            submitted=True
            reply=subprocess.run(unit_prefix(scope)+[verb,"--",name],stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=12,check=False)
        except subprocess.TimeoutExpired:
            return {**result,"result":"UNKNOWN_FINAL_STATE","reason":"systemd job wait expired; refresh unit state"}
        after=unit_records(scope,[name]).get(name,{})
        if reply.returncode!=0:
            return {**result,"result":"UNKNOWN_FINAL_STATE","reason":"systemd operation did not report success; inspect current unit","after":after}
        if after.get("Id")!=name or unit_definition_revision(after)!=definition or after.get("NeedDaemonReload")!="no":
            return {**result,"result":"UNKNOWN_FINAL_STATE","reason":"Unit definition changed or readback unavailable","after":after}
        observed=(verb=="start" and after.get("ActiveState")=="active" or
                  verb=="stop" and after.get("ActiveState")=="inactive" or
                  verb=="restart" and after.get("ActiveState")=="active" and bool(after.get("InvocationID")) and after["InvocationID"]!=before.get("InvocationID") or
                  verb=="enable" and after.get("UnitFileState")=="enabled" or
                  verb=="disable" and after.get("UnitFileState")=="disabled")
        return {**result,"result":"SUCCESS" if observed else "UNKNOWN_FINAL_STATE",
                "reason":"Systemd reported job completion and requested state observed" if observed else "Requested state not observed",
                "after":after}
    except subprocess.TimeoutExpired:
        return {**result,"result":"UNKNOWN_FINAL_STATE","reason":"Systemd operation timed out"}
    except (ValueError,OSError) as exc:
        return {**result,"result":"UNKNOWN_FINAL_STATE" if submitted else "UNAVAILABLE","reason":str(exc)}

def systemd_inventory(optional_allowed=lambda:True):
    services, activation, coverage = [], [], {}
    runtime_editor=None
    for scope, flags in (("system", []), ("user", ["--user"])):
        prefix = ["systemctl", *flags, "--no-pager", "--plain", "--no-legend"]
        raw = command(prefix + ["list-units", "--all", "--type=service"])
        coverage[scope] = raw is not None
        for line in (raw or "").splitlines()[:MAX_DEVICES]:
            parts = line.split(None, 4)
            if len(parts) >= 4 and parts[0].endswith(".service"):
                name, load, active, sub = parts[:4]
                services.append(dict(id=f"service:{scope}:{name}", name=name, scope=scope,
                                     load=load, active=active, sub=sub,
                                     description=parts[4] if len(parts)>4 else None))
        # Batched selected properties, not one systemctl subprocess per unit.
        # Cap the detailed descriptors; omitted units remain read-only.
        selected=[v for v in services if v["scope"]==scope and UNIT_NAME.fullmatch(v["name"])][:256]
        descriptors=unit_records(scope,[v["name"] for v in selected])
        for service in selected:
            facts=descriptors.get(service["name"],{})
            service["facts"]=facts
            service["target"]=unit_token(scope,facts)
            if service["target"] and facts.get("ActiveState")=="active":
                local, choices=group_facts(facts)
                service["resource_choices"]=choices
                service["resource_local"]=local
                service["freezer"]=bool(group_path(facts) and (group_path(facts)/"cgroup.freeze").exists())
            if service["target"] and facts.get("Type") not in {None,"","oneshot"}:
                if runtime_editor is None:
                    runtime_editor=runtime_editor_supported() if optional_allowed() else False
                if runtime_editor:
                    service.setdefault("resource_choices",[]).append({"property":"RuntimeMaxSec",
                        "label":"Runtime duration (seconds or max; runtime definition, no restart)","current":facts.get("RuntimeMaxUSec")})
                else:
                    service["facts"]["Runtime duration editing"]="Unavailable: required typed editor capability not observed"

    # Startup inventory is supplemental: collect both scopes' service
    # descriptors first, and never start optional commands after the budget.
    for scope, flags in (("system", []), ("user", ["--user"])):
        prefix = ["systemctl", *flags, "--no-pager", "--plain", "--no-legend"]
        raw = command(prefix + ["list-unit-files", "--type=service,timer,socket,path"]) if optional_allowed() else None
        coverage[scope + "_startup"] = raw is not None
        for line in (raw or "").splitlines()[:MAX_DEVICES]:
            parts = line.split()
            if len(parts) >= 2 and parts[0].endswith((".service",".timer",".socket",".path")):
                activation.append(dict(id=f"startup:{scope}:{parts[0]}",name=parts[0],scope=scope,state=parts[1]))
        if optional_allowed():
            triggers=[v for v in activation if v["scope"]==scope and TRIGGER_NAME.fullmatch(v["name"])][:128]
            descriptors=unit_records(scope,[v["name"] for v in triggers],TRIGGER_FIELDS)
            for item in triggers:
                facts=descriptors.get(item["name"],{})
                item["facts"]=facts
                item["target"]=activation_token(scope,facts)
    return services, activation, coverage

def cpu_samples():
    raw = read(PROC / "stat", 262144)
    result = {}
    for line in (raw or "").splitlines():
        p = line.split()
        if p and re.fullmatch(r"cpu(?:[0-9]+)?", p[0]) and len(p)>=5:
            try:
                # guest and guest_nice are already included in user and nice.
                a = [int(v) for v in p[1:9]]
                result[p[0]] = [str(sum(a)), str(a[3] + (a[4] if len(a)>4 else 0))]
            except ValueError:
                continue
    return result

def mounts():
    raw = read(PROC / "self/mountinfo")
    result = []
    def unescape(s):
        return re.sub(r"\\([0-7]{3})", lambda m: chr(int(m.group(1),8)),s)
    for line in (raw or "").splitlines()[:MAX_DEVICES]:
        left, sep, right = line.partition(" - ")
        a, b = left.split(), right.split()
        if not sep or len(a)<6 or len(b)<3:
            continue
        path = unescape(a[4])
        # Only root usage is sampled; don't wake sleeping or remote mounts.
        capacity = None
        if path == "/" and b[0] not in {"nfs","nfs4","cifs","smb3","fuse.sshfs","9p"}:
            try:
                st = os.statvfs("/")
                capacity = dict(total=st.f_blocks*st.f_frsize, free=st.f_bfree*st.f_frsize,
                                available=st.f_bavail*st.f_frsize,
                                used=(st.f_blocks-st.f_bfree)*st.f_frsize)
            except OSError:
                pass
        result.append(dict(id="mount:"+a[0], path=path, filesystem=b[0], source=unescape(b[1]),
                           device=a[2], root=unescape(a[3]), options=a[5], capacity=capacity))
    return result

def device_identity(path, key):
    try:
        st=path.stat()
        value=read(path/key,128)
        return f"{st.st_dev}:{st.st_ino}:{hashlib.sha256(value.encode()).hexdigest()}" if value else None
    except OSError:
        return None

DEVICE_DETAIL_SOURCES={
    "Block":("class/block","diskseq",re.compile(r"[A-Za-z0-9_.!-]{1,128}")),
    "PCI":("bus/pci/devices","device",re.compile(r"[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-7]")),
    "USB":("bus/usb/devices","devnum",re.compile(r"(?:usb[0-9]+|[0-9]+-[0-9]+(?:\.[0-9]+)*)")),
    "Hwmon":("class/hwmon","name",re.compile(r"hwmon[0-9]+")),
    "CPU":("devices/system/cpu","topology/core_id",re.compile(r"cpu[0-9]+")),
    "Power supply":("class/power_supply","type",re.compile(r"[A-Za-z0-9_.-]{1,128}")),
}

def device_detail_target(kind,name,instance):
    b=boot()
    spec=DEVICE_DETAIL_SOURCES.get(kind)
    if not b or not instance or not spec or not spec[2].fullmatch(name):return None
    digest=hashlib.sha256(instance.encode()).hexdigest()
    return f"device:{b}:{kind}:{name}:{digest}"

def device_detail_path(target):
    if not isinstance(target,str) or len(target)>400:raise ValueError("Invalid device selection")
    parts=target.split(":",3)
    if len(parts)!=4 or parts[0]!="device" or parts[1]!=boot():raise ValueError("Device source changed")
    kind=parts[2]
    name,sep,digest=parts[3].rpartition(":")
    spec=DEVICE_DETAIL_SOURCES.get(kind)
    if not spec or not sep or not spec[2].fullmatch(name) or not re.fullmatch(r"[0-9a-f]{64}",digest):
        raise ValueError("Invalid device selection")
    path=SYS/spec[0]/name
    instance=device_identity(path,spec[1])
    if device_detail_target(kind,name,instance)!=target:raise ValueError("Device instance changed")
    return kind,name,path,instance

def smart_facts(data,status):
    # SMART's exit code is a bitmask, not an ordinary success code.
    # Bits 0-2 mean command/open/SMART command failures. Preserve reported
    # negative health even when exit bit 3 or higher is set.
    if not isinstance(data,dict) or status<0 or status&7:return {}
    facts={}
    health=data.get("smart_status")
    if isinstance(health,dict) and type(health.get("passed")) is bool:
        facts["SMART overall assessment"]="PASSED" if health["passed"] else "FAILED"
    nvme=data.get("nvme_smart_health_information_log")
    if isinstance(nvme,dict):
        for key,label in (
            ("critical_warning","NVMe critical warning mask"),("available_spare","Available spare (%)"),
            ("available_spare_threshold","Available spare threshold (%)"),("percentage_used","Estimated endurance used (%)"),
            ("temperature","Composite temperature (°C)"),("data_units_read","Data units read"),
            ("data_units_written","Data units written"),("power_cycles","Power cycles"),
            ("power_on_hours","Power-on hours"),("unsafe_shutdowns","Unsafe shutdowns"),
            ("media_errors","Media/data integrity errors"),("num_err_log_entries","Error log entries")):
            value=nvme.get(key)
            if type(value) is int and value>=0:facts[label]=str(value)
    ata=data.get("ata_smart_attributes")
    if isinstance(ata,dict) and isinstance(ata.get("table"),list):
        for attr in ata["table"][:256]:
            if not isinstance(attr,dict) or type(attr.get("id")) is not int:continue
            raw=attr.get("raw")
            value=raw.get("value") if isinstance(raw,dict) else None
            if type(value) is int and value>=0:
                # Vendor-specific raw attributes, never infer endurance.
                facts["ATA raw attribute "+str(attr["id"])]=str(value)
    return facts

def block_health(name,path):
    tool=shutil.which("smartctl")
    if not tool:return {}, "Optional smartctl is not installed"
    if (path/"partition").exists():return {}, "Select the whole physical drive"
    node=Path("/dev")/name
    try:
        st=node.stat()
        if not stat.S_ISBLK(st.st_mode) or read(path/"dev",128)!=f"{os.major(st.st_rdev)}:{os.minor(st.st_rdev)}":
            return {}, "Block node identity unavailable or changed"
    except OSError:return {}, "Block node unavailable"
    # Explicit query only. For NVMe, require its PCI parent to be active
    # when the controller itself reports unsupported runtime PM.
    runtime=read(path/"device/power/runtime_status",128)
    is_nvme=bool(re.fullmatch(r"nvme[0-9]+n[0-9]+",name))
    if is_nvme and runtime=="unsupported":
        runtime=read(path/"device/device/power/runtime_status",128)
    if runtime!="active":return {}, "Runtime power not observed active; health probe deferred"
    args=[tool,"--json","--health","--attributes"]
    if not is_nvme:args+=["--nocheck=standby,0"]
    result=command_result(args+[str(node)],timeout=5)
    if result is None:return {}, "SMART reader unavailable or timed out"
    code,raw=result
    try:data=json.loads(raw)
    except ValueError:return {}, "SMART response not valid JSON"
    facts=smart_facts(data,code)
    return facts, "Explicit selected-device SMART query; utility/bridge may not expose all attributes" if facts else "SMART data unavailable, inaccessible, deferred, or unsupported"

def numeric_observation(path,signed=False):
    raw=read(path,128)
    if raw is None or not re.fullmatch(r"-?[0-9]{1,20}" if signed else r"[0-9]{1,20}",raw):
        return None
    n=int(raw)
    if not -(2**63)<=n<2**64:return None
    return str(n)

def hwmon_detail(path):
    # Inspect a selected source only. A suspended physical device is never
    # probed for optional sensor readings. Runtime-PM unsupported platform
    # and virtual sources (e.g. coretemp/acpitz) expose kernel sensor values
    # without a runtime-PM activation request. Physical devices with unknown
    # power state retain their identity but not a claimed reading.
    runtime=read(path/"device/power/runtime_status",128)
    if runtime=="unsupported" and (path/"device/device/power/runtime_status").exists():
        runtime=read(path/"device/device/power/runtime_status",128)
    resolved=path.resolve()
    local_platform=any(part in {"platform","virtual"} for part in resolved.parts)
    available=runtime=="active" or (runtime=="unsupported" and local_platform)
    facts={"Runtime power state":runtime}
    rows=[]
    names,complete=entries(path,MAX_DEVICES)
    if available:
        units={"temp":"m°C","fan":"RPM","power":"µW","energy":"µJ","in":"mV","curr":"mA","humidity":"m%"}
        for name in sorted(names):
            m=re.fullmatch(r"(temp|fan|power|energy|in|curr|humidity)([0-9]{1,4})_input",name)
            if not m or len(rows)>=256:continue
            value=numeric_observation(path/name,signed=m[1] in {"temp","in","curr"})
            if value is None:continue
            stem=m[1]+m[2]
            rows.append({"id":stem,"values":{"Sensor":stem,"Label":read(path/(stem+"_label"),256),
                "Reading":value,"Unit":units[m[1]],"Alarm":numeric_observation(path/(stem+"_alarm")),
                "Critical":numeric_observation(path/(stem+"_crit"),signed=m[1]=="temp")}})
        # A power transition during the observation invalidates the reading.
        end=read(path/"device/power/runtime_status",128)
        if end=="unsupported" and (path/"device/device/power/runtime_status").exists():
            end=read(path/"device/device/power/runtime_status",128)
        if end!=runtime:rows=[]
    return {"title":"Native sensor readings","state":"PARTIAL" if rows else "UNAVAILABLE",
            "reason":"Selected kernel hwmon channels; no inferred fan or battery reading" if rows else
                     "No accessible sensor channels or runtime power unavailable",
            "facts":facts,"columns":["Sensor","Label","Reading","Unit","Alarm","Critical"],"rows":rows}

def cpu_throttle_detail(path):
    facts={}
    fields=("core_throttle_count","core_throttle_max_time_ms","core_throttle_total_time_ms",
            "package_throttle_count","package_throttle_max_time_ms","package_throttle_total_time_ms")
    for name in fields:
        value=numeric_observation(path/"thermal_throttle"/name)
        if value is not None:facts[name]=value
    return {"title":"Thermal throttle counters","state":"PARTIAL" if facts else "UNAVAILABLE",
            "reason":"Kernel cumulative counters; shared core/package counters can repeat across logical CPUs. Not a current throttling flag.",
            "facts":facts}

def device_detail(target):
    try:
        kind,name,path,before=device_detail_path(target)
        fields={
            "Block":{"Device number":"dev","Size (512-byte sectors)":"size","Partition":"partition",
                     "Read only":"ro","Logical block size":"queue/logical_block_size","Physical block size":"queue/physical_block_size",
                     "Rotational":"queue/rotational","Discard max bytes":"queue/discard_max_bytes",
                     "Model":"device/model","Firmware":"device/firmware_rev","SCSI revision":"device/rev",
                     "Controller state":"device/state","Transport":"device/transport"},
            "PCI":{"Vendor":"vendor","Device":"device","Class":"class","Revision":"revision",
                   "NUMA node":"numa_node","SR-IOV total VFs":"sriov_totalvfs","SR-IOV enabled VFs":"sriov_numvfs",
                   "Runtime power state":"power/runtime_status"},
            "USB":{"Vendor":"idVendor","Product ID":"idProduct","Product":"product","Manufacturer":"manufacturer",
                   "Negotiated speed (Mb/s)":"speed","USB version":"version","Active configuration":"bConfigurationValue",
                   "Configuration max power":"bMaxPower","Bus":"busnum","Device number":"devnum",
                   "Runtime power state":"power/runtime_status","Power control":"power/control"},
            "Hwmon":{"Sensor driver":"name"},
            "CPU":{"Core ID":"topology/core_id","Package ID":"topology/physical_package_id",
                   "Thread siblings":"topology/thread_siblings_list","Online":"online"},
            "Power supply":{"Type":"type","Status":"status","Charge (%)":"capacity","Cycle count":"cycle_count",
                "Energy (µWh)":"energy_now","Full energy (µWh)":"energy_full","Design energy (µWh)":"energy_full_design",
                "Charge (µAh)":"charge_now","Full charge (µAh)":"charge_full","Design charge (µAh)":"charge_full_design",
                "Voltage (µV)":"voltage_now","Current (µA)":"current_now","Power (µW)":"power_now","Online":"online",
                "Technology":"technology","Manufacturer":"manufacturer","Model":"model_name"}
        }[kind]
        facts={k:v for k,f in fields.items() if (v:=read(path/f,8192)) is not None}
        if kind=="PCI":
            for label,filename in (("Bound driver","driver"),("IOMMU group","iommu_group"),("Physical function","physfn")):
                if (v:=link(path/filename)):facts[label]=Path(v).name
            if facts.get("Runtime power state")=="active":
                for label,filename in (("Negotiated link speed","current_link_speed"),("Negotiated link width","current_link_width")):
                    if (v:=read(path/filename,128)):facts[label]=v
        sections=[{"title":"Device identity and operational facts","state":"PARTIAL" if facts else "UNAVAILABLE",
                   "reason":"Selected kernel sysfs device; assignment or health is not inferred from driver binding","facts":facts}]
        if kind=="Block":
            health,reason=block_health(name,path)
            sections.append({"title":"Device health / SMART / NVMe","state":"PARTIAL" if health else "UNAVAILABLE","reason":reason,"facts":health})
        if kind=="Hwmon":sections.append(hwmon_detail(path))
        if kind=="CPU":sections.append(cpu_throttle_detail(path))
        if kind=="PCI" and facts.get("Bound driver")=="i915":
            policy={}
            if facts.get("Runtime power state")=="active":
                cards,_=entries(path/"drm",64)
                for card in sorted(cards):
                    if not re.fullmatch(r"card[0-9]+",card):continue
                    for filename,label in (("gt_min_freq_mhz","Configured minimum (MHz)"),("gt_max_freq_mhz","Configured maximum (MHz)"),
                        ("gt_RPn_freq_mhz","Hardware minimum (MHz)"),("gt_RP0_freq_mhz","Hardware maximum (MHz)"),
                        ("gt_boost_freq_mhz","Configured boost (MHz)")):
                        value=numeric_observation(path/"drm"/card/filename)
                        if value is not None:policy[card+" "+label]=value
                if read(path/"power/runtime_status",128)!="active":policy={}
            sections.append({"title":"GPU frequency constraints","state":"PARTIAL" if policy else "UNAVAILABLE",
                             "reason":"Source-reported i915 bounds, not workload GPU policy or GPU utilization; no mutation",
                             "facts":policy})
        device_detail_path(target)
        return {"target":target,"state":"PARTIAL","observed":utc(),"sections":sections}
    except (ValueError,OSError) as exc:
        return {"target":target,"state":"UNAVAILABLE","reason":str(exc),"sections":[]}

def devices(optional_allowed=lambda:True):
    hardware, accessories, power, network = [], [], [], []
    def item(name, kind, path, fields):
        spec=DEVICE_DETAIL_SOURCES.get(kind)
        identity_key=spec[1] if spec else {"Network":"ifindex","Input":"dev"}.get(kind,"uevent")
        before=device_identity(path,identity_key)
        facts = {}
        for label,file in fields.items():
            optional_link=kind=="PCI" and file in {"current_link_speed","current_link_width"}
            if optional_link and (not optional_allowed() or read(path/"power/runtime_status",128)!="active"):
                facts[label]=None
            else:
                facts[label]=read(path/file,8192)
        driver = link(path / "driver")
        after=device_identity(path,identity_key)
        instance=before if before and before==after else None
        return dict(id=kind+":"+name, label=name, kind=kind, instance=instance,
                    detail_target=device_detail_target(kind,name,instance) if kind in DEVICE_DETAIL_SOURCES else None,
                    driver=Path(driver).name if driver else None, facts=facts)
    for relative, kind, fields in [
        ("bus/pci/devices","PCI",{"Vendor":"vendor","Device":"device","Class":"class","Current link speed":"current_link_speed","Current link width":"current_link_width"}),
        ("class/block","Block",{"Size (512-byte sectors)":"size","Read only":"ro","Rotational":"queue/rotational","Logical block size":"queue/logical_block_size"}),
        ("class/drm","Display",{"Connector state":"status","Modes":"modes"}),
    ]:
        root=SYS/relative
        names,_=entries(root,MAX_DEVICES)
        for name in sorted(names):
            hardware.append(item(name,kind,root/name,fields))
    # DRM card topology is already enumerated. Read optional frequency only
    # for devices observed active; no render node open, probe or wake request.
    for d in hardware:
        if d["kind"]!="Display" or not re.fullmatch(r"card[0-9]+",d["label"]):
            continue
        path=SYS/"class/drm"/d["label"]
        runtime=read(path/"device/power/runtime_status",128)
        driver=link(path/"device/driver")
        d["facts"]["GPU driver"]=Path(driver).name if driver else None
        d["facts"]["Runtime power state"]=runtime
        d["facts"]["Actual GPU frequency (MHz)"]=None
        d["facts"]["Requested GPU frequency (MHz)"]=None
        d["facts"]["GPU utilization (%)"]=None
        if optional_allowed() and runtime=="active" and d["facts"]["GPU driver"]=="i915":
            actual=read(path/"gt_act_freq_mhz",128)
            requested=read(path/"gt_cur_freq_mhz",128)
            if read(path/"device/power/runtime_status",128)=="active":
                d["facts"]["Actual GPU frequency (MHz)"]=actual if actual and actual.isdecimal() else None
                d["facts"]["Requested GPU frequency (MHz)"]=requested if requested and requested.isdecimal() else None
        # Frequency is not utilization; unsupported counters remain absent.
    root=SYS/"bus/usb/devices"
    names,_=entries(root,MAX_DEVICES)
    for name in sorted(names):
        path=root/name
        if read(path/"idVendor",128) is None:
            continue
        d=item(name,"USB",path,{"Vendor":"idVendor","Product ID":"idProduct","Manufacturer":"manufacturer","Product":"product","Speed (Mb/s)":"speed","Class":"bDeviceClass"})
        d["label"]=d["facts"]["Product"] or name
        accessories.append(d)
    root=SYS/"class/input"
    names,_=entries(root,MAX_DEVICES)
    for name in sorted(names):
        if re.fullmatch(r"event[0-9]+",name):
            accessories.append(item(name,"Input",root/name,{"Name":"device/name","Properties":"device/properties","Key capabilities":"device/capabilities/key"}))
    root=SYS/"class/net"
    names,_=entries(root,MAX_DEVICES)
    for name in sorted(names):
        path=root/name
        identity_before=device_identity(path,"ifindex")
        clock=str(time.monotonic_ns())
        d=item(name,"Network",path,{"State":"operstate","Carrier":"carrier","RX bytes":"statistics/rx_bytes","TX bytes":"statistics/tx_bytes","RX packets":"statistics/rx_packets","TX packets":"statistics/tx_packets","RX errors":"statistics/rx_errors","TX errors":"statistics/tx_errors","RX drops":"statistics/rx_dropped","TX drops":"statistics/tx_dropped"})
        identity_after=device_identity(path,"ifindex")
        if identity_before and identity_before==identity_after:
            d["sample"]={"identity":identity_before,"clock":clock,"counters":[d["facts"]["RX bytes"],d["facts"]["TX bytes"]]}
        d["wireless"]=(root/name/"wireless").is_dir()
        network.append(d)
    for relative,kind,fields in [
        ("class/thermal","Thermal",{"Type":"type","Temperature (m°C)":"temp"}),
        ("class/power_supply","Power supply",{"Type":"type","Status":"status","Charge (%)":"capacity","Online":"online","Cycle count":"cycle_count","Power (µW)":"power_now","Energy (µWh)":"energy_now"}),
    ]:
        root=SYS/relative
        names,_=entries(root,MAX_DEVICES)
        for name in sorted(names):
            if kind=="Thermal" and not name.startswith("thermal_zone"):
                continue
            power.append(item(name,kind,root/name,fields))
    # Enumerate selected inspection surfaces only; routine refresh does not
    # probe optional hwmon readings, fan controls, or GPU policy registers.
    if optional_allowed():
        root=SYS/"class/hwmon"
        names,_=entries(root,128)
        for name in sorted(names):
            if len(power)>=2048 or not optional_allowed():break
            if not re.fullmatch(r"hwmon[0-9]+",name):continue
            d=item(name,"Hwmon",root/name,{"Sensor driver":"name"})
            d["label"]=(d["facts"].get("Sensor driver") or name)+" ("+name+")"
            power.append(d)
        root=SYS/"devices/system/cpu"
        names,_=entries(root,MAX_DEVICES)
        for name in sorted(names):
            if not re.fullmatch(r"cpu[0-9]+",name) or not (root/name/"thermal_throttle").is_dir():continue
            if len(power)>=2048 or not optional_allowed():break
            power.append(item(name,"CPU",root/name,{"Core ID":"topology/core_id","Package ID":"topology/physical_package_id"}))
    return hardware,accessories,network,power

def pressure_samples():
    result={}
    for name in ("cpu","memory","io"):
        raw=read(PROC/"pressure"/name,4096)
        observations={}
        for line in (raw or "").splitlines():
            fields=line.split()
            if not fields or fields[0] not in {"some","full"}:
                continue
            values=dict(x.split("=",1) for x in fields[1:] if "=" in x)
            if all(re.fullmatch(r"[0-9]+(?:\.[0-9]+)?",values.get(k,"")) for k in ("avg10","avg60","avg300")) and re.fullmatch(r"[0-9]+",values.get("total","")):
                observations[fields[0]]=values
        if observations:result[name]=observations
    return result

# SMBIOS chassis types describe reported enclosure form factor, not an
# exhaustive physical inventory. Do not infer battery presence from chassis.
CHASSIS_TYPES={3:"Desktop",4:"Low profile desktop",5:"Pizza box",6:"Mini tower",7:"Tower",8:"Portable",
    9:"Laptop",10:"Notebook",11:"Handheld",12:"Docking station",13:"All-in-one",14:"Sub notebook",
    15:"Space-saving",16:"Lunch box",17:"Main server chassis",23:"Rack mount",30:"Tablet",
    31:"Convertible",32:"Detachable",35:"Mini PC",36:"Stick PC"}
DESKTOP_TYPES={3,4,5,6,7,13,15,17,23,35,36}
PORTABLE_TYPES={8,9,10,11,14,30,31,32}

def host_platform_context():
    dmi=SYS/"class/dmi/id"
    names={"Manufacturer":"sys_vendor","Product":"product_name","Board vendor":"board_vendor",
           "Board":"board_name","Board revision":"board_version","BIOS vendor":"bios_vendor",
           "BIOS version":"bios_version","BIOS date":"bios_date"}
    facts={k:read(dmi/v,512) for k,v in names.items()}
    code=numeric_observation(dmi/"chassis_type")
    n=integer(code)
    form=CHASSIS_TYPES.get(n)
    root=SYS/"class/power_supply"
    supplies,complete=entries(root,MAX_DEVICES)
    types=[read(root/name/"type",128) for name in supplies]
    if "Battery" in types:presence="OS_VISIBLE"
    elif complete and all(types):presence="NONE_OBSERVED"
    else:presence="UNKNOWN"
    expectation=("Not normally expected for this chassis" if n in DESKTOP_TYPES else
                 "Normally expected for this chassis" if n in PORTABLE_TYPES else "Unknown")
    return {"source":"/sys/class/dmi/id; /sys/class/power_supply","chassis_code":code,
            "chassis_type":form,"battery_observation":presence,"battery_expectation":expectation,
            "facts":{k:v for k,v in facts.items() if v}}

def snapshot():
    b=boot()
    if not b:
        raise RuntimeError("Native boot identity unavailable")
    # The parent reader has a 25s deadline. Leave a 5s reserve for
    # serialization/transport and defer optional telemetry as it approaches.
    deadline=time.monotonic()+20
    deferred=False
    def optional_allowed():
        nonlocal deferred
        available=time.monotonic()<deadline
        if not available:deferred=True
        return available
    names, complete=entries(PROC,MAX_PROCESSES+1024)
    pids=sorted(int(n) for n in names if n.isdecimal() and n.isascii())[:MAX_PROCESSES]
    accounts={}
    processes=[p for pid in pids if (p:=process(pid,b,accounts)) is not None]
    services,activation,service_coverage=systemd_inventory(optional_allowed)
    hardware,accessories,network,power=devices(optional_allowed)
    memory={k:numfield(v) for k,v in kv(PROC/"meminfo").items() if k in {"MemTotal","MemAvailable","SwapTotal","SwapFree"}}
    # Read diskstats between identity observations. Disk sequence is required;
    # devices without it are still visible but have no continuity claim.
    block=SYS/"class/block"
    block_names,_=entries(block,MAX_DEVICES)
    before={n:device_identity(block/n,"diskseq") for n in block_names}
    disk={}
    clock=str(time.monotonic_ns())
    for line in (read(PROC/"diskstats") or "").splitlines()[:MAX_DEVICES]:
        a=line.split()
        if len(a)>=14 and a[2] in before and before[a[2]]:
            identity=device_identity(block/a[2],"diskseq")
            dev=read(block/a[2]/"dev",128)
            if identity==before[a[2]] and dev==a[0]+":"+a[1]:
                disk[a[2]]={"identity":identity+":"+dev,"clock":clock,"counters":[a[5],a[9]]}
    cpuinfo=kv(PROC/"cpuinfo")
    return dict(schema="manager.native.linux.v1",boot=b,hostname=socket.gethostname(),
                os=platform.system(),kernel=platform.release(),architecture=platform.machine(),
                machine_id=read("/etc/machine-id",128),uptime=(read(PROC/"uptime",128) or "").split()[:1],
                cpu_model=cpuinfo.get("model name", "").strip() or None,logical_cpus=os.cpu_count(),
                observed=utc(),monotonic_ns=str(time.monotonic_ns()),clock_ticks=CLK,
                cpu=cpu_samples(),memory_kib=memory,pressure=pressure_samples(),processes=processes,
                process_coverage="PARTIAL" if not complete or len(pids)!=len(processes) or len(pids)==MAX_PROCESSES else "COMPLETE_FOR_VISIBLE_PROC",
                services=services,activation=activation,service_coverage=service_coverage,
                hardware=hardware,accessories=accessories,network=network,power=power,host_platform=host_platform_context(),
                mounts=mounts(),disk_sectors=disk,optional_deferred=deferred)

def parse_target(target):
    if not isinstance(target,str) or len(target)>160:
        raise ValueError("Invalid process identity")
    m=re.fullmatch(r"process:([0-9a-fA-F-]{36}):([1-9][0-9]{0,9}):([0-9]{1,20})",target)
    if not m or m[1]!=boot():
        raise ValueError("Process source changed")
    return int(m[2]),int(m[3])

def process_action(target, operation, revision=None):
    """Signal only the exact selected process instance using a pidfd.
    No PID-only fallback, privilege escalation, process-tree sweep or shell."""
    signals={"terminate":signal.SIGTERM,"force-stop":signal.SIGKILL,
             "suspend":signal.SIGSTOP,"resume":signal.SIGCONT}
    result={"id":str(uuid.uuid4()),"target":target,"operation":operation,"observed":utc(),"result":"UNAVAILABLE"}
    if operation not in signals or not hasattr(os,"pidfd_open") or not hasattr(signal,"pidfd_send_signal"):
        return {**result,"reason":"Unsupported native operation"}
    fd=None
    submitted=False
    try:
        pid,start=parse_target(target)
        if pid==1:
            raise ValueError("PID 1 is not a supported target")
        fd=os.pidfd_open(pid)
        current=proc_stat(pid)
        if not current or current["start"]!=start:
            return {**result,"reason":"Selected process instance changed"}
        if not revision_matches(pid,start,revision):
            return {**result,"reason":"Process image, ownership or placement changed; refresh selection"}
        signal.pidfd_send_signal(fd,signals[operation])
        submitted=True
        poll=select.poll()
        poll.register(fd,select.POLLIN)
        deadline=time.monotonic()+1.5
        while time.monotonic()<deadline:
            exited=bool(poll.poll(50))
            after=proc_stat(pid)
            if operation in {"terminate","force-stop"} and exited:
                return {**result,"result":"SUCCESS","reason":"Selected process exit observed"}
            if exited or not after or after["start"]!=start:
                break
            if operation=="suspend" and after["state"] in {"T","t"}:
                return {**result,"result":"SUCCESS","reason":"Stopped state observed"}
            if operation=="resume" and after["state"] not in {"T","t","Z","X"}:
                return {**result,"result":"SUCCESS","reason":"Non-stopped state observed"}
        return {**result,"result":"UNKNOWN_FINAL_STATE","reason":"Signal submitted; requested postcondition not observed"}
    except PermissionError:
        return {**result,"result":"UNKNOWN_FINAL_STATE" if submitted else "DENIED","reason":"Host OS denied operation or observation"}
    except (ValueError,ProcessLookupError,OSError) as exc:
        return {**result,"result":"UNKNOWN_FINAL_STATE" if submitted else "UNAVAILABLE","reason":str(exc)}
    finally:
        if fd is not None:
            os.close(fd)

def pidfd_exited(fd):
    poll=select.poll()
    poll.register(fd,select.POLLIN)
    return bool(poll.poll(0))

def pin_process(pid,start):
    if pid<=1:
        raise ValueError("Unsupported process target")
    fd=os.pidfd_open(pid)
    current=proc_stat(pid)
    if not current or current["start"]!=start or pidfd_exited(fd):
        os.close(fd)
        raise ValueError("Process instance changed")
    return fd

def process_tree_action(target,revision=None):
    """Terminate a bounded, captured descendant set via instance-pinned FDs.

    Linux parentage is not an atomic containment boundary. This action never
    claims that concurrently forked/reparented descendants were all captured.
    Service-backed workloads offer a separate cgroup-owned stop operation.
    """
    result={"id":str(uuid.uuid4()),"target":target,"operation":"terminate-tree","observed":utc(),"result":"UNAVAILABLE"}
    handles=[]
    submitted=False
    try:
        pid,start=parse_target(target)
        root=pin_process(pid,start)
        handles.append((pid,start,root))
        names,complete=entries(PROC,MAX_PROCESSES+1024)
        if not complete:
            return {**result,"reason":"Process inventory truncated; no tree effect submitted"}
        records={v["pid"]:v for name in names if name.isascii() and name.isdecimal() and (v:=proc_stat(int(name)))}
        children={}
        for v in records.values():
            children.setdefault(v["ppid"],[]).append(v)
        queue=[pid]
        seen={pid}
        for parent in queue:
            for v in children.get(parent,[]):
                if v["pid"] in seen or v["start"]<records.get(parent,{"start":start})["start"]:
                    return {**result,"reason":"Inconsistent captured ancestry"}
                seen.add(v["pid"])
                queue.append(v["pid"])
                if len(queue)>MAX_PROCESSES:
                    return {**result,"reason":"Tree exceeds operation bound"}
                handles.append((v["pid"],v["start"],pin_process(v["pid"],v["start"])))
        # All targets are pinned before effects; recheck the captured edges.
        for child,stamp,fd in handles:
            current=proc_stat(child)
            if not current or current["start"]!=stamp or pidfd_exited(fd) or (child!=pid and current["ppid"]!=records[child]["ppid"]):
                return {**result,"reason":"Tree changed before submission"}
        if not revision_matches(pid,start,revision):
            return {**result,"reason":"Root image, ownership or placement changed; refresh selection"}
        failed=[]
        for child,stamp,fd in reversed(handles):
            try:
                submitted=True
                signal.pidfd_send_signal(fd,signal.SIGTERM)
            except OSError:
                if not pidfd_exited(fd):
                    failed.append(identity(boot(),{"pid":child,"start":stamp}))
        deadline=time.monotonic()+1.5
        while time.monotonic()<deadline and any(not pidfd_exited(fd) for _,_,fd in handles):
            time.sleep(.025)
        remaining=[identity(boot(),{"pid":child,"start":stamp}) for child,stamp,fd in handles if not pidfd_exited(fd)]
        return {**result,"result":"PARTIAL" if remaining or failed else "SUCCESS",
                "reason":"Captured instances checked; concurrent fork/reparent coverage is not guaranteed",
                "coverage":"CAPTURED_TREE_ONLY","captured":len(handles),"remaining":remaining,"failed":failed,"observed":utc()}
    except (ValueError,OSError) as exc:
        return {**result,"result":"UNKNOWN_FINAL_STATE" if submitted else "UNAVAILABLE","reason":str(exc)}
    finally:
        for _,_,fd in handles:
            os.close(fd)

def scheduling_action(target,operation,value,revision=None):
    """Apply a leader-thread scheduling property through Linux numeric TID APIs.
    No pidfd-native setter exists. Pre/post checks narrow, but cannot eliminate,
    PID reuse between validation and syscall. Never report an unverified result.
    """
    result={"id":str(uuid.uuid4()),"target":target,"operation":operation,"requested":value,"observed":utc(),"result":"UNAVAILABLE"}
    fd=None
    submitted=False
    try:
        if not isinstance(value,str) or len(value)>256:
            raise ValueError("Invalid scheduling value")
        pid,start=parse_target(target)
        if operation=="set-priority":
            if not re.fullmatch(r"-?(?:0|[1-9][0-9]?)",value) or not -20<=int(value)<=19:
                raise ValueError("Nice value must be -20 through 19")
            desired=int(value)
        elif operation=="set-affinity":
            desired=cpus(value)
        else:
            raise ValueError("Unsupported scheduling operation")
        fd=pin_process(pid,start)
        before=os.getpriority(os.PRIO_PROCESS,pid) if operation=="set-priority" else os.sched_getaffinity(pid)
        if operation=="set-affinity" and not desired<=before:
            # Permit widening to available CPUs, subject to native kernel limits.
            online=read(SYS/"devices/system/cpu/online",4096)
            if online is None or not desired<=cpus(online):
                raise ValueError("Requested CPU set is not online")
        current=proc_stat(pid)
        if not current or current["start"]!=start or pidfd_exited(fd):
            raise ValueError("Process instance changed")
        if not revision_matches(pid,start,revision):
            return {**result,"reason":"Process image, ownership or placement changed; refresh selection"}
        submitted=True
        if operation=="set-priority":
            os.setpriority(os.PRIO_PROCESS,pid,desired)
            actual=os.getpriority(os.PRIO_PROCESS,pid)
        else:
            os.sched_setaffinity(pid,desired)
            actual=os.sched_getaffinity(pid)
        current=proc_stat(pid)
        verified=bool(current and current["start"]==start and not pidfd_exited(fd) and actual==desired)
        return {**result,"result":"SUCCESS" if verified else "UNKNOWN_FINAL_STATE",
                "reason":"Selected leader-thread readback verified; numeric TID setter is not atomic with identity validation" if verified else "Scheduling effect not verified",
                "readback":str(actual) if isinstance(actual,int) else ",".join(map(str,sorted(actual))),
                "scope":"LEADER_THREAD","observed":utc()}
    except PermissionError:
        return {**result,"result":"UNKNOWN_FINAL_STATE" if submitted else "DENIED","reason":"Host OS denied scheduling request or observation"}
    except (ValueError,OSError) as exc:
        return {**result,"result":"UNKNOWN_FINAL_STATE" if submitted else "UNAVAILABLE","reason":str(exc)}
    finally:
        if fd is not None:
            os.close(fd)

def socket_endpoint(raw, ipv6=False):
    """Decode Linux procfs native-endian 32-bit address words."""
    try:
        address,port=raw.split(":")
        if len(address)!=(32 if ipv6 else 8) or not re.fullmatch(r"[0-9a-fA-F]+",address) or not re.fullmatch(r"[0-9a-fA-F]{4}",port):
            return None
        packed=b"".join(int(address[i:i+8],16).to_bytes(4,sys.byteorder) for i in range(0,len(address),8))
        ip=socket.inet_ntop(socket.AF_INET6 if ipv6 else socket.AF_INET,packed)
        return ("["+ip+"]" if ipv6 else ip)+":"+str(int(port,16))
    except (ValueError,OSError):
        return None

def thread_observations(pid,start,names):
    rows=[]
    b=boot()
    for name in names:
        if not name.isascii() or not name.isdecimal():
            continue
        t=proc_stat(pid,name)
        sampled=str(time.monotonic_ns())
        if not t or str(t["pid"])!=name:
            continue
        status=kv(PROC/str(pid)/"task"/name/"status")
        again=proc_stat(pid,name)
        if not again or again["pid"]!=t["pid"] or again["start"]!=t["start"]:
            continue
        rows.append({"TID":name,"Instance":f"thread:{b}:{pid}:{start}:{name}:{t['start']}",
                     "Name":t["name"],"State":t["state"],"CPU_ticks":str(t["ticks"]),
                     "CPU time (µs)":str(t["ticks"]*1000000//CLK),"Sample clock (ns)":sampled,"Clock ticks/sec":str(CLK),
                     "Nice":str(t["nice"]),"Affinity":status.get("Cpus_allowed_list")})
    return rows

def fd_observations(path,names):
    result=[]
    for n in names:
        if not n.isascii() or not n.isdecimal():
            continue
        value=link(path/"fd"/n)
        if value is None:continue
        info=kv(path/"fdinfo"/n)
        if link(path/"fd"/n)!=value:continue
        # fdinfo is source evidence; do not reopen the underlying object.
        result.append({"FD":n,"Path":value,"Mount ID":info.get("mnt_id"),"Inode":info.get("ino"),
                       "Position":info.get("pos"),"Flags (octal)":info.get("flags"),
                       "Kernel deleted-path marker":"Present" if value.endswith(" (deleted)") else None})
    return result

def owned_socket_rows(path,sockets):
    result=[]
    for proto in ("tcp","tcp6","udp","udp6"):
        raw=read(path/"net"/proto)
        for line in (raw or "").splitlines()[1:]:
            parts=line.split()
            if len(parts)>9 and parts[9] in sockets and len(result)<1024:
                local=socket_endpoint(parts[1],proto.endswith("6"))
                remote=socket_endpoint(parts[2],proto.endswith("6"))
                states={"01":"ESTABLISHED","02":"SYN_SENT","03":"SYN_RECV","04":"FIN_WAIT1","05":"FIN_WAIT2",
                        "06":"TIME_WAIT","07":"CLOSE","08":"CLOSE_WAIT","09":"LAST_ACK","0A":"LISTEN","0B":"CLOSING","0C":"NEW_SYN_RECV"}
                result.append({"Protocol":proto,"Local":local,"Remote":remote,
                    "State":states.get(parts[3]) if proto.startswith("tcp") else None,
                    "State (kernel hex)":parts[3],"Inode":parts[9]})
    raw=read(path/"net/unix")
    for line in (raw or "").splitlines()[1:]:
        parts=line.split(None,7)
        if len(parts)>=7 and parts[6] in sockets and len(result)<1024:
            result.append({"Protocol":"unix","Local":parts[7] if len(parts)>7 else None,"Remote":None,
                           "State":"LISTEN" if integer_hex(parts[3]) is not None and integer_hex(parts[3])&0x10000 else None,
                           "State (kernel hex)":parts[5],"Inode":parts[6]})
    return result

def integer_hex(value):
    try:return int(value,16)
    except (ValueError,TypeError):return None

def deep_process(target):
    pid,start=parse_target(target)
    before=proc_stat(pid)
    if not before or before["start"]!=start:
        return {"target":target,"state":"UNAVAILABLE","sections":[]}
    path=PROC/str(pid)
    sections=[]
    # Match process-owned socket inodes against the process network namespace.
    # Namespace-wide socket rows without ownership are never attributed.
    def table(title, columns, records, complete=False):
        sections.append(dict(title=title,state="PARTIAL" if records or complete else "UNAVAILABLE",
                             reason="Native source; bounded observation",columns=columns,
                             rows=[dict(id=str(n),values=row) for n,row in enumerate(records)]))
    names,complete=entries(path/"task",1024)
    threads=thread_observations(pid,start,names)
    table("Threads",["TID","Instance","Name","State","CPU_ticks","CPU time (µs)","Nice","Affinity"],threads,complete)
    names,complete=entries(path/"fd",1024)
    fds=fd_observations(path,names)
    table("Open files / deleted-open files",["FD","Path","Mount ID","Inode","Position","Flags (octal)","Kernel deleted-path marker"],fds,complete)
    sockets=set()
    for entry in fds:
        match=re.fullmatch(r"socket:\[([0-9]+)\]",entry["Path"])
        if match:sockets.add(match[1])
    # Explicit deep inspection only. Existing DRM client fdinfo is read
    # without opening a GPU device. Duplicated descriptors share a client.
    gpu_clients={}
    gpu_memory={}
    for n in names:
        value=link(path/"fd"/n)
        if not re.fullmatch(r"/dev/dri/(?:card|renderD)[0-9]+",value or ""):
            continue
        raw=kv(path/"fdinfo"/n)
        client=raw.get("drm-client-id")
        driver=raw.get("drm-driver")
        device=raw.get("drm-pdev")
        if not client or not driver or not device:
            continue
        key=(driver,device,client)
        for field,counter in raw.items():
            if field.startswith(("drm-memory-","drm-total-","drm-resident-","drm-shared-","drm-active-","drm-purgeable-")) and re.fullmatch(r"[0-9]+ (?:B|KiB|MiB)",counter):
                amount,unit=counter.split()
                count=int(amount)*{"B":1,"KiB":1024,"MiB":1048576}[unit]
                k=(*key,field)
                previous=gpu_memory.get(k)
                if previous is None or count>int(previous["Bytes"]):
                    gpu_memory[k]={"Driver":driver,"Device":device,"Client":client,"Metric":field,"Bytes":str(count)}
            if field.startswith("drm-engine-") and re.fullmatch(r"[0-9]+ ns",counter):
                engine=field.removeprefix("drm-engine-")
                k=(*key,engine)
                old=gpu_clients.get(k)
                value=counter.split()[0]
                if old is None or int(value)>int(old["Engine time (ns)"]):
                    gpu_clients[k]={"Driver":driver,"Device":device,"Client":client,"Engine":engine,"Engine time (ns)":value}
    table("GPU client engine time",["Driver","Device","Client","Engine","Engine time (ns)"],list(gpu_clients.values()))
    table("GPU client memory accounting",["Driver","Device","Client","Metric","Bytes"],list(gpu_memory.values()))
    connections=owned_socket_rows(path,sockets)
    # Revalidate socket ownership after namespace table collection. These
    # are socket associations, not byte-accounting or exclusive ownership.
    still_owned={m[1] for n in names if (m:=re.fullmatch(r"socket:\[([0-9]+)\]",link(path/"fd"/n) or ""))}
    connections=[r for r in connections if r["Inode"] in still_owned]
    table("Sockets / listeners",["Protocol","Local","Remote","State","State (kernel hex)","Inode"],connections)
    maps=read(path/"maps",MAX_TEXT)
    table("Memory maps",["Mapping"],[{"Mapping":line} for line in (maps or "").splitlines()[:1024]],maps is not None)
    cgroup=read(path/"cgroup",16384)
    unified=next((line[3:] for line in (cgroup or "").splitlines() if line.startswith("0::")),None)
    controls={}
    cg=group_path({"ControlGroup":unified or ""},read_only=True)
    if cg is not None:
        for filename in ("cpu.max","cpu.weight","cpuset.cpus.effective","memory.current","memory.max","memory.high","memory.swap.max","pids.current","pids.max","io.max","io.weight"):
            controls[filename]=read(cg/filename,8192)
    events=memory_event_observations(cg)
    for title,facts in [
        ("Local cgroup constraints",controls),
        ("Working directory",{"Path":link(path/"cwd")}),
        ("Detailed I/O",kv(path/"io")),
        ("Page faults / context switches",{"Minor faults":str(before["minor"]),"Major faults":str(before["major"]),
            **{k:v.strip() for k,v in kv(path/"status").items() if k in {"voluntary_ctxt_switches","nonvoluntary_ctxt_switches"}}}),
        ("Swap / limits",{"Limits":read(path/"limits",16384),"VmSwap":kv(path/"status").get("VmSwap")}),
        ("OOM selection state",{"Process OOM score":numeric_observation(path/"oom_score"),"Process OOM score adjustment":numeric_observation(path/"oom_score_adj",signed=True)}),
    ]:
        facts={k:v for k,v in facts.items() if v is not None}
        sections.append(dict(title=title,state="PARTIAL" if facts else "UNAVAILABLE",reason="Native procfs observation",facts=facts))
    after=proc_stat(pid)
    if not after or after["start"]!=start:
        return {"target":target,"state":"UNAVAILABLE","sections":[]}
    if read(path/"cgroup",16384)!=cgroup:
        sections=[x for x in sections if x["title"]!="Local cgroup constraints"]
        events={}
    sections.append({"title":"Cgroup memory pressure / OOM evidence","state":"PARTIAL" if events else "UNAVAILABLE",
                     "reason":"Current cgroup counters; not process-specific kills or historical per-process events","facts":events})
    return {"target":target,"state":"PARTIAL","observed":utc(),"sections":sections}

def native_action_lock_path():
    # Per-user runtime lifetime. One advisory lock serializes Manager's own
    # effect helpers across application instances, not external OS clients.
    return Path(os.environ.get("XDG_RUNTIME_DIR",f"/run/user/{os.getuid()}"))/"prime-manager-native-actions.lock"

def dispatch_action(target,operation,property_name=None,value=None,revision=None):
    context={"id":str(uuid.uuid4()),"target":target,"operation":operation,"observed":utc(),"result":"UNAVAILABLE"}
    if (target or "").startswith("device:"):
        return {**context,"reason":"Device inspection has no mutation route"}
    if (target or "").startswith("process:") and not (isinstance(revision,str) and re.fullmatch(r"[0-9a-f]{64}",revision)):
        return {**context,"reason":"Current process action revision required"}
    fd=None
    try:
        fd=os.open(native_action_lock_path(),os.O_CREAT|os.O_RDWR|os.O_CLOEXEC|os.O_NOFOLLOW,0o600)
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:
        if fd is not None:os.close(fd)
        return {**context,"reason":"Another Manager native effect is in progress; refresh before retrying"}
    except OSError as exc:
        if fd is not None:os.close(fd)
        return {**context,"reason":"Native action serialization unavailable: "+str(exc)}
    try:
        if (target or "").startswith("activation:"):
            return activation_action(target,operation)
        if operation=="terminate-tree":
            return process_tree_action(target,revision)
        if operation in {"set-priority","set-affinity"}:
            return scheduling_action(target,operation,value,revision)
        if operation=="set-resource":
            return resource_action(target,property_name,value)
        return service_action(target,operation) if (target or "").startswith("service:") else process_action(target,operation,revision)
    finally:
        os.close(fd)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("mode",choices=["snapshot","detail","action"])
    parser.add_argument("target",nargs="?")
    parser.add_argument("operation",nargs="?")
    parser.add_argument("property_name",nargs="?")
    parser.add_argument("value",nargs="?")
    parser.add_argument("--revision")
    args=parser.parse_args()
    if args.mode=="snapshot":
        value=snapshot()
    elif args.mode=="detail":
        value=device_detail(args.target) if (args.target or "").startswith("device:") else activation_detail(args.target) if (args.target or "").startswith("activation:") else service_detail(args.target) if (args.target or "").startswith("service:") else deep_process(args.target)
    else:
        value=dispatch_action(args.target,args.operation,args.property_name,args.value,args.revision)
    print(json.dumps(value,ensure_ascii=True,separators=(",",":")))

if __name__=="__main__":
    main()
