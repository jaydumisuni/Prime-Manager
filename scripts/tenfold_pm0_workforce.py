"""Actual qualified Tenfold Gen 1 bounded parallel fixture/ledger proof."""
from dataclasses import asdict
from pathlib import Path
import json
import subprocess
import tempfile
from tenfold.assurance import FOUNDING_MATRIX
from tenfold.contracts import BlueprintManifest, Requirement, CampaignNode, Milestone, TaskPacket
from tenfold.derivation import derive_campaign
from tenfold.derivation_assurance import independently_assure
from tenfold.foreman import Foreman
from tenfold.scheduler import ResourceCapacity, ResourceScheduler, WorkItem
from tenfold.workers import LocalWorkerRuntime, WorkerSpec, WorkerJob, JobKind, ResourceRequest
from tenfold.workforce import LocalWorkforce

ROOT = Path(__file__).resolve().parents[1]
def git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args], text=True).strip()

def main():
    source = git("rev-parse", "HEAD")
    if git("status", "--porcelain", "--untracked-files=all"):
        raise RuntimeError("dirty source")
    # Explicit transitive source sets for isolated workers. Do not copy the
    # whole repository, runtime workspace or historical proof artifacts.
    view_scope = ("app/desktop/view.mjs","app/desktop/managed-view.mjs",
        "app/model/deep-inspection.mjs","app/model/telemetry.mjs","app/model/resources.mjs",
        "docs/PM0_UI_AUTHORITY_MATRIX.json")
    read_scope = ("app/adapters/p1-client.mjs","app/adapters/p1-unix.mjs","app/adapters/p1-read.mjs",
        "app/renderer/p1-preview.mjs","app/renderer/p1-accessories.mjs")
    specs = [
        ("ui-reference", "Verify immutable approved UI", ("Resources/ui-pack/Prime-Manager-UI-v2.html","scripts/check_ui.py"), ("python3","scripts/check_ui.py")),
        ("p1-fixture", "Verify non-authorizing P1 projection", ("app/renderer/p1-preview.mjs","tests/p1-preview.test.mjs"), ("node","--test","tests/p1-preview.test.mjs")),
        ("accessories", "Verify device-class fixture projection", ("app/renderer/p1-accessories.mjs","tests/p1-accessories.test.mjs"), ("node","--test","tests/p1-accessories.test.mjs")),
        ("ui-authority", "Verify functional UI bindings and historical exclusions", ("Resources/ui-pack/Prime-Manager-UI-v2.html","docs/PM0_UI_AUTHORITY_MATRIX.json","scripts/check_pm0_ui_authority.mjs"), ("node","scripts/check_pm0_ui_authority.mjs")),
        ("inventory-model", "Prove Manager snapshot and lifecycle replay", ("app/model/inventory.mjs","tests/inventory.test.mjs"), ("node","--test","tests/inventory.test.mjs")),
        ("telemetry-model", "Prove exact resource measurements and graph continuity", ("app/model/telemetry.mjs","tests/telemetry.test.mjs"), ("node","--test","tests/telemetry.test.mjs")),
        ("operation-model", "Prove Manager operation result reconciliation", ("app/model/operations.mjs","tests/operations.test.mjs"), ("node","--test","tests/operations.test.mjs")),
        ("resource-model", "Prove source constraint, suspension and blocker projections", ("app/model/resources.mjs","tests/resources.test.mjs"), ("node","--test","tests/resources.test.mjs")),
        ("p1-read-adapter", "Prove recovered P1 read compatibility and unavailable behavior", ("app/adapters/p1-read.mjs","app/renderer/p1-preview.mjs","app/renderer/p1-accessories.mjs","tests/p1-read.test.mjs"), ("node","--test","tests/p1-read.test.mjs")),
        ("detail-operation", "Prove revision-bound selection and operation preparation", ("app/model/detail.mjs","app/model/inventory.mjs","app/model/operations.mjs","tests/detail-operation.test.mjs"), ("node","--test","tests/detail-operation.test.mjs")),
        ("p1-client", "Prove bounded reusable read client and independent panel failures", ("app/adapters/p1-client.mjs","app/adapters/p1-read.mjs","app/renderer/p1-preview.mjs","app/renderer/p1-accessories.mjs","tests/p1-client.test.mjs"), ("node","--test","tests/p1-client.test.mjs")),
        ("functional-view", "Prove thirteen functional pages use normalized fixture data", ("app/renderer/functional-view.mjs","app/model/inventory.mjs","docs/PM0_UI_AUTHORITY_MATRIX.json","tests/functional-view.test.mjs"), ("node","--test","tests/functional-view.test.mjs")),
        ("desktop-read", "Prove Manager native Unix read transport and desktop projection", view_scope + read_scope + ("tests/desktop-read.test.mjs",), ("node","--test","tests/desktop-read.test.mjs")),
        ("p1-deep-detail", "Prove existing P1 hardware and storage detail", view_scope + ("app/adapters/p1-details.mjs","tests/p1-details.test.mjs"), ("node","--test","tests/p1-details.test.mjs")),
        ("managed-view", "Prove normalized inventory and structured inspection presentation", view_scope + ("app/model/inventory.mjs","tests/managed-view.test.mjs"), ("node","--test","tests/managed-view.test.mjs")),
        ("native-linux-view", "Prove standalone native projection without Prime Core", view_scope + ("app/providers/linux-view.mjs","tests/linux-view.test.mjs"), ("node","--test","tests/linux-view.test.mjs")),
        ("native-linux-proof", "Prove native reads and disposable process lifecycle", ("app/providers/linux_native.py","tests/linux_native_proof.py"), ("/usr/bin/python3","-B","tests/linux_native_proof.py")),
        ("native-resource-contract", "Prove native resource input and independent kernel readback semantics", ("app/providers/linux_native.py","tests/linux_resource_proof.py"), ("/usr/bin/python3","-B","tests/linux_resource_proof.py")),
        ("native-rates", "Prove exact per-device counter rate and continuity", ("app/desktop/native-rates.js","tests/native-rates.test.mjs"), ("node","--test","tests/native-rates.test.mjs")),
        ("native-snapshot", "Prove native bounded snapshot parser and identity", read_scope + ("app/providers/linux-snapshot.mjs","tests/linux-snapshot.test.mjs"), ("node","--test","tests/linux-snapshot.test.mjs")),
        ("native-bridge", "Prove native helper failure identity and real disposable action response loss", ("app/desktop/manager.py","app/desktop/native_receipts.py","app/providers/linux_native.py","tests/native_bridge_proof.py"), ("/usr/bin/python3","-B","tests/native_bridge_proof.py")),
        ("native-race", "Prove native exec and observed revision changes, external signal conflict and captured fork boundary", ("app/providers/linux_native.py","tests/linux_race_proof.py"), ("/usr/bin/python3","-B","tests/linux_race_proof.py")),
        ("exit-ledger", "Verify recorded functional PM0 freeze and gate coverage", ("ROADMAP.md","docs/PM0_EXIT_LEDGER.json","docs/PM0_FREEZE.json","docs/PM0_NATIVE_CONTRACT_AMENDMENT.json","scripts/check_pm0_ledger.py"), ("python3","scripts/check_pm0_ledger.py")),
    ]
    ledger=json.loads((ROOT/"docs/PM0_EXIT_LEDGER.json").read_text())
    authority=("ROADMAP.md blob:"+ledger["scope_amendment"]["active_roadmap_blob_sha"] if ledger.get("scope_amendment") else "ROADMAP.md@"+ledger["roadmap_base"],"Manager-local approved UI and fixtures; historical proof does not qualify native backend")
    bp=BlueprintManifest("prime-manager-pm0-conformance",1,authority,
        tuple(Requirement(n,objective,authority[0]) for n,objective,_,_ in specs))
    nodes=tuple(CampaignNode(n,"PM0-CONFORMANCE",(n,),objective,evidence_obligations=("isolated-command-proof",))
                for n,objective,_,_ in specs)
    campaign=derive_campaign(bp,nodes=nodes,milestones=(Milestone("PM0-CONFORMANCE",1,tuple(n.node_id for n in nodes),("prime","manager")),),matrix=FOUNDING_MATRIX)
    proof=independently_assure(bp,campaign)
    if not proof.passed or set(Foreman(campaign).frontier()["ready"]) != {n.node_id for n in nodes}:
        raise RuntimeError("invalid frontier")
    scratch=ROOT/".workspace"/"tenfold-tmp"
    scratch.mkdir(parents=True,exist_ok=True)
    tempfile.tempdir=str(scratch)
    scheduler=ResourceScheduler()
    runtimes={}
    for i in range(2):
        worker_id=f"pm0-private-{i+1}"
        scheduler.register_worker(worker_id,frozenset({"process"}),ResourceCapacity(1,128))
        runtimes[worker_id]=LocalWorkerRuntime(WorkerSpec(worker_id,frozenset({"process"}),frozenset({"read"}),str(ROOT)),source_identity=source)
    jobs={}
    items=[]
    request=ResourceRequest(cpu_slots=1,memory_mb=64)
    for n,objective,scope,argv in specs:
        task=TaskPacket("pm0-"+n,campaign.campaign_id,1,n,"pm0-"+n+"-worker",1,objective,scope,
            ("process",),("read",),("isolated-command-proof",),("source_moved",),"pm0-conformance",source).sealed()
        jobs[n]=WorkerJob(n,task,JobKind.PROCESS,"process",".",argv=argv,timeout_seconds=25,resource_request=request).sealed()
        items.append(WorkItem(n,n,n,"process",request,1).sealed())
    result=LocalWorkforce(scheduler,runtimes).run(jobs,tuple(items),max_threads=2)
    if result.failures or len(result.evidence)!=len(specs):
        raise RuntimeError(str(result.failures)+"\n"+ "\n".join(f"{e.job_id}: {e.stdout[-3000:]} {e.stderr[-2000:]}" for e in result.evidence if e.status!="completed"))
    for e in result.evidence:
        if e.status!="completed" or e.exit_code!=0 or e.touched_paths or not e.isolated or e.source_binding!=source:
            raise RuntimeError(str(e))
    if source!=git("rev-parse","HEAD") or git("status","--porcelain","--untracked-files=all"):
        raise RuntimeError("source moved")
    print(json.dumps({"scope":"PM0 functional regression and PM1/PM2 client conformance; no new milestone acceptance","source":source,
        "campaign":campaign.digest,"derivation":asdict(proof),"evidence":[asdict(e) for e in result.evidence]},sort_keys=True))

if __name__=="__main__":
    main()
