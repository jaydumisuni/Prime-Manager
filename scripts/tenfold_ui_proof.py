"""Bounded UI baseline proof through the qualified Tenfold Gen 1 worker."""
from dataclasses import asdict
from pathlib import Path
import hashlib
import json
import os
import subprocess
import tempfile
from tenfold.assurance import FOUNDING_MATRIX
from tenfold.contracts import BlueprintManifest, Requirement, CampaignNode, Milestone, TaskPacket
from tenfold.derivation import derive_campaign
from tenfold.derivation_assurance import independently_assure
from tenfold.foreman import Foreman
from tenfold.workers import LocalWorkerRuntime, WorkerSpec, WorkerJob, JobKind

ROOT = Path(__file__).resolve().parents[1]
UI = "Resources/ui-pack/Prime-Manager-UI-v2.html"
EXPECTED = "ed4dc403a9fbe9ee2a2ca391e5bb797fa9177ad6a0ea858df325c09741283df1"
def git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args], text=True).strip()

def main():
    source = git("rev-parse", "HEAD")
    if git("status", "--porcelain", "--untracked-files=all"):
        raise RuntimeError("dirty source is not exact-head evidence")
    bp = BlueprintManifest("prime-manager-ui-baseline", 1,
        ("ROADMAP.md@2b49936a82f8ad5ddbe30cb0e24f45b51957c312", "approved-ui-sha256:"+EXPECTED),
        (Requirement("UI-BASELINE", "Preserve approved UI and verify deterministic syntax", "approved-ui-sha256:"+EXPECTED),))
    node = CampaignNode("ui-baseline-proof", "UI-REFERENCE", ("UI-BASELINE",),
                        "Verify exact UI reference without host mutation", evidence_obligations=("hash","syntax"))
    campaign = derive_campaign(bp, nodes=(node,), milestones=(Milestone("UI-REFERENCE", 1, (node.node_id,), ("prime",)),), matrix=FOUNDING_MATRIX)
    proof = independently_assure(bp, campaign)
    if not proof.passed:
        raise RuntimeError(str(proof.findings))
    frontier = Foreman(campaign).frontier()
    if node.node_id not in frontier["ready"]:
        raise RuntimeError("proof node is not ready")
    task = TaskPacket("pm-ui-proof", campaign.campaign_id, campaign.generation, node.node_id,
        "pm-ui-proof-worker", 1, node.objective, (UI, "scripts/check_ui.py"),
        ("process",), ("read",), ("hash","syntax"), ("source_moved",), "ui-proof", source).sealed()
    scratch = ROOT / ".workspace" / "tenfold-tmp"
    scratch.mkdir(parents=True, exist_ok=True)
    tempfile.tempdir = str(scratch)
    worker = LocalWorkerRuntime(WorkerSpec("prime-manager-ui", frozenset({"process"}), frozenset({"read"}), str(ROOT)), source_identity=source)
    job = WorkerJob("ui-syntax-and-integrity", task, JobKind.PROCESS, "process", ".", argv=("python3","scripts/check_ui.py"), timeout_seconds=20).sealed()
    evidence = worker.execute(job)
    if evidence.status != "completed" or evidence.exit_code != 0 or evidence.touched_paths or not evidence.isolated:
        raise RuntimeError(str(evidence))
    projection_bp = BlueprintManifest("prime-manager-pm0-fixture", 1,
        ("ROADMAP.md@2b49936a82f8ad5ddbe30cb0e24f45b51957c312", "Prime-OS@c209d2178c83203626f0f9eda89682d796bd321d"),
        (Requirement("PM0-FIXTURE", "Prepare a renderer-only non-authorizing fixture projection", "ROADMAP.md functional owner scope and sections 53, 56"),))
    projection_node = CampaignNode("fixture-proof", "PM0-PREPARATION", ("PM0-FIXTURE",),
        "Prove fixture rejection and presentation-only boundaries", evidence_obligations=("fixture-tests",))
    projection_campaign = derive_campaign(projection_bp, nodes=(projection_node,),
        milestones=(Milestone("PM0-PREPARATION",1,(projection_node.node_id,),("prime","manager")),), matrix=FOUNDING_MATRIX)
    projection_review = independently_assure(projection_bp, projection_campaign)
    if not projection_review.passed or projection_node.node_id not in Foreman(projection_campaign).frontier()["ready"]:
        raise RuntimeError("fixture proof frontier invalid")
    projection_task = TaskPacket("pm-fixture-proof", projection_campaign.campaign_id, 1, projection_node.node_id,
        "pm-fixture-worker",1,projection_node.objective,("app/renderer/p1-preview.mjs","tests/p1-preview.test.mjs"),
        ("process",),("read",),("fixture-tests",),("source_moved",),"pm0-preparation",source).sealed()
    projection_job = WorkerJob("pm0-fixture-tests",projection_task,JobKind.PROCESS,"process",".",
        argv=("node","--test","tests/p1-preview.test.mjs"),timeout_seconds=20).sealed()
    projection_evidence = worker.execute(projection_job)
    if projection_evidence.status != "completed" or projection_evidence.exit_code != 0 or projection_evidence.touched_paths or not projection_evidence.isolated:
        raise RuntimeError(str(projection_evidence))
    print(json.dumps({"projection_campaign":projection_campaign.digest,"derivation":asdict(projection_review),
        "worker":asdict(projection_evidence),"worker_evidence_digest":projection_evidence.digest,
        "scope":"PM0 renderer preparation only"},sort_keys=True))
    if source != git("rev-parse","HEAD") or git("status","--porcelain","--untracked-files=all"):
        raise RuntimeError("source moved during proof")
    print(json.dumps({"source":source,"campaign":campaign.digest,"frontier":frontier,"derivation":asdict(proof),"worker":asdict(evidence),"worker_evidence_digest":evidence.digest,"scope":"UI reference only; no PM0/PM1 or release proof"}, sort_keys=True))

if __name__ == "__main__":
    main()
