"""Runs the headless app smoke test when node and an exported site are present."""
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "app" / "site"


@pytest.mark.skipif(shutil.which("node") is None or not (SITE / "data" / "events.json").exists(),
                    reason="needs node and an exported site (python product/app/export.py)")
def test_every_view_renders():
    r = subprocess.run(["node", str(Path(__file__).with_name("app_smoke.mjs")), str(SITE)],
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stdout + r.stderr
