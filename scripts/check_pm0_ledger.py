"""Mechanical ledger coverage check. Coverage is not acceptance."""
from pathlib import Path
import hashlib
import json
import re

root = Path(__file__).resolve().parents[1]
raw = (root / "ROADMAP.md").read_bytes()
ledger = json.loads((root / "docs/PM0_EXIT_LEDGER.json").read_text())
assert ledger["schema"] == "prime.manager.pm0-exit-ledger.v1"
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
assert [(g["gate"],g["requirement"]) for g in ledger["gates"]] == requirements
assert all(g["state"] in {"OPEN","CANDIDATE"} and g["remaining"] for g in ledger["gates"])
assert ledger["status"] == "OPEN"
print("PASS: 20/20 functional exit requirements tracked; six original gates withdrawn from scope; no accepted gate inferred")
