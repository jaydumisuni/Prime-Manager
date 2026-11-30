"""Check functional gate coverage and the recorded historical PM0 freeze receipt."""
from pathlib import Path
import hashlib
import json
import re

root = Path(__file__).resolve().parents[1]
raw = (root / "ROADMAP.md").read_bytes()
ledger = json.loads((root / "docs/PM0_EXIT_LEDGER.json").read_text())
assert ledger["schema"] == "prime.manager.pm0-exit-ledger.v1"
amendment = ledger.get("scope_amendment")
if amendment:
    # The original SHA-256 remains the historical freeze binding. The
    # current roadmap is bound separately to the exact Git content blob.
    blob = b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw
    assert hashlib.sha1(blob).hexdigest() == amendment["active_roadmap_blob_sha"]
    assert amendment["status"] in {"OPEN", "ACCEPTED"}
else:
    assert hashlib.sha256(raw).hexdigest() == ledger["roadmap_sha256"]
# Scope regression: the only security reference in the roadmap is the explicit exclusion.
roadmap = raw.decode()
scope_line = next(l for l in roadmap.splitlines() if l.startswith("Security architecture, design, implementation and qualification belong"))
assert "They are not Manager features, milestones, prerequisites or workforce assignments." in scope_line
functional = roadmap.replace(scope_line, "", 1)
assert not re.search(r"(?i)\b(?:security|authentication|authorization|sandbox(?:ing)?|disclosure|cryptographic|grants?|privilege separation|trust.anchor|permission mediation)\b", functional)
assert not re.search(r"(?m)^# (?:45|46|47|48|73|98|103)\.", roadmap)
assert "Do not modify Prime OS from Manager work." in scope_line

section = raw.decode().split("# 56. PM0 exit gate", 1)[1].split("# PM1 —", 1)[0]
requirements = [(int(n), t.rstrip(";.")) for n,t in re.findall(r"^([0-9]+)\. (.+);?$",section,re.M)]
assert len(requirements) == 20
assert ledger["withdrawn_original_gate_ids"] == [3,4,16,17,18,20]
assert set(n for n,_ in requirements).isdisjoint(ledger["withdrawn_original_gate_ids"])
historical = {g["gate"]: g["requirement"] for g in ledger["gates"]}
active = dict(historical)
if amendment:
    delta = amendment["affected_gates"]
    assert {g["gate"] for g in delta} == {2, 23} and len(delta) == 2
    for g in delta:
        assert historical[g["gate"]] == g["previous_requirement"]
        assert g["state"] == amendment["status"]
        active[g["gate"]] = g["requirement"]
    assert "native host and Prime adapters" in active[2]
    assert "standalone mode" in active[23]
    if amendment["status"] == "ACCEPTED":
        receipt_path = root / amendment["receipt"]
        native = json.loads(receipt_path.read_text())
        assert native["schema"] == "prime.manager.native-contract-amendment.v1"
        assert native["status"] == "ACCEPTED"
        assert native["active_roadmap_blob_sha"] == amendment["active_roadmap_blob_sha"]
        assert {g["gate"] for g in native["gates"] if g["state"]=="ACCEPTED"} == {2,23}
        review = native["review"]["state"]
        assert review["commit_sha"] == native["source"]
        assert review["status"] == "completed"
        assert review["has_any_findings"] is False and review["has_unresolved_findings"] is False
        for mode in ("micro","heavy"):
            proof = native["proofs"][mode]
            assert proof["source"] == native["source"] and proof["status"] == "PASS"
            assert proof["functional_tests"] == 86 and re.fullmatch(r"[0-9a-f]{64}",proof["sha256"])
        assert len(native["proofs"]["heavy"]["tenfold_jobs"]) == 22
        for name in ("portable","native-desktop","process-ui"):
            proof=native["proofs"][name]
            assert proof["source"] == native["source"] and proof["evidence"]["status"]=="PASS"
            assert proof["evidence"]["cleanup"] is True

assert list(active.items()) == requirements
if ledger["status"] == "OPEN":
    assert all(g["state"] in {"OPEN","CANDIDATE"} and g["remaining"] for g in ledger["gates"])
    print("PASS: 20/20 functional exit requirements tracked; no accepted gate inferred")
else:
    assert ledger["status"] == "CLOSED"
    assert all(g["state"] == "ACCEPTED" and g["remaining"] is None for g in ledger["gates"])
    receipt = json.loads((root / "docs/PM0_FREEZE.json").read_text())
    assert receipt["schema"] == "prime.manager.pm0-freeze.v1"
    assert receipt["status"] == "CLOSED" and receipt["current_phase"] == "PM1"
    assert receipt["accepted_gates"] == [g["gate"] for g in ledger["gates"]]
    assert receipt["frozen_source"] == ledger["frozen_source"]
    assert receipt["reviewed_roadmap_sha256"] == ledger["reviewed_roadmap_sha256"]
    if amendment:
        assert receipt["current_roadmap_sha256"] == ledger["roadmap_sha256"]
    review = receipt["review"]["state"]
    assert review["commit_sha"] == receipt["frozen_source"]
    assert review["status"] == "completed"
    assert review["has_any_findings"] is False and review["has_unresolved_findings"] is False
    for mode in ("micro","heavy"):
        proof = receipt["proofs"][mode]
        assert proof["head"] == receipt["frozen_source"] and proof["status"] == "PASS"
        assert proof["tests"] == 53 and re.fullmatch(r"[0-9a-f]{64}",proof["sha256"])
    jobs = set(receipt["proofs"]["heavy"]["tenfold_jobs"])
    assert len(jobs) == 13
    assert all(set(g.get("proof_jobs",[])) <= jobs for g in ledger["gates"])
    assert receipt["owner_instruction"]["text"] == "proceed"
    assert receipt["manager_instance_decision"]["model"] == "MULTIPLE_INDEPENDENT_CLIENT_INSTANCES"
    print("PASS: 20/20 historical PM0 functional gates accepted; recorded freeze; PM1 open")
    if amendment:
        print("Standalone native-provider contract amendment:", amendment["status"], "(not inferred from historical freeze)")
