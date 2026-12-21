"""Smoke test for scripts/evaluate.py (needs SUMO): a short run writes a complete report.

600 s is long enough for the ambulance departing at 300 s to arrive.
Partitions: the controller table has the three controllers; the ambulance table has a row
for the ambulance that departs within the run; the known-limitations section is present.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "scripts" / "evaluate.py"


@pytest.mark.sumo
def test_short_evaluation_writes_report(tmp_path: Path) -> None:
    out = tmp_path / "RESULTS.md"
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "--seconds", "600", "--out", str(out)],
        cwd=REPO, capture_output=True, text=True, timeout=600,
    )  # fmt: skip
    assert proc.returncode == 0, proc.stdout[-2000:] + proc.stderr[-2000:]
    text = out.read_text()
    for row in ("Fixed time", "Max pressure", "MPLight", "amb_w", "Known limitations"):
        assert row in text
