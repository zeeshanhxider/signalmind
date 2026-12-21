"""Smoke test for scripts/evaluate.py (needs SUMO): a short run writes a complete report.

Partitions: the controller table has the three controllers; the ambulance table has a row
for the ambulance that departs within the run; the known-limitations section is present.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent


@pytest.mark.sumo
def test_short_evaluation_writes_report(tmp_path: Path) -> None:
    out = tmp_path / "RESULTS.md"
    proc = subprocess.run(
        [sys.executable, str(REPO / "scripts" / "evaluate.py"), "--seconds", "420", "--out", str(out)],
        cwd=REPO, capture_output=True, text=True, timeout=600,
    )  # fmt: skip
    assert proc.returncode == 0, proc.stdout[-2000:] + proc.stderr[-2000:]
    text = out.read_text()
    for row in ("Fixed time", "Max pressure", "MPLight", "amb_w", "Known limitations"):
        assert row in text
