"""Deterministic integrity and syntax checks for the approved reference."""
import hashlib
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UI = ROOT / "Resources/ui-pack/Prime-Manager-UI-v2.html"
EXPECTED = "ed4dc403a9fbe9ee2a2ca391e5bb797fa9177ad6a0ea858df325c09741283df1"

def main():
    raw = UI.read_bytes()
    if hashlib.sha256(raw).hexdigest() != EXPECTED:
        raise ValueError("approved UI baseline changed")
    html = raw.decode("utf-8")
    for marker in ('data-theme="dark"', 'html[data-theme=light]', 'Human Interface Devices',
                   'Keyboards', 'Mice and other pointing devices', 'renderAccessoryTree',
                   'Preview only — controls do not modify the host.'):
        if marker not in html:
            raise ValueError(f"missing UI marker: {marker}")
    scripts = re.findall(r"<script>(.*?)</script>", html, re.S)
    if len(scripts) != 1:
        raise ValueError("unexpected script count")
    subprocess.run(["node", "--check", "-"], input=scripts[0], text=True, check=True)
    print("PASS: exact approved UI bytes, theme/device-class markers, JavaScript syntax")

if __name__ == "__main__":
    main()
