"""Whitebox tests for signalmind.resco_bridge: RESCO imported in-process, side effects contained.

RESCO's ``config/config.py`` runs code at import time: it parses ``sys.argv``, may
``os.chdir("..")``, deletes folders ending in build/dist/.egg-info next to the package,
creates run folders and can take over logging/stdout. The bridge must contain all of it.

The import runs once per interpreter, so these tests run a fresh child process
(``tests/_resco_probe.py``) and inspect its JSON report.

Partitions:
- filesystem: no file in the repo created / deleted / modified by the import;
- process state: cwd, argv, root logging handlers and level, stdout/stderr identical before/after;
- usefulness: FRAP builds from RESCO's grid4x4 config (8 phase pairs, 12 directions,
  demand_shape 1) and returns one Q-value per phase; the ``mplight`` state function is exposed;
- checkpoint format: weights-only save → ``torch.load(weights_only=True)`` → identical Q-values;
- repeated calls: same cached object; asking for the other SUMO binding raises ValueError;
- completed config: ``network`` is an absolute path to an existing file, ``route`` is None (the
  caller picks the demand file), ``map``/``algorithm`` are grid4x4/MPLight.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def report() -> dict[str, Any]:
    proc = subprocess.run(
        [sys.executable, str(REPO / "tests" / "_resco_probe.py")],
        cwd=REPO,
        capture_output=True,
        text=True,
        timeout=300,
    )
    assert proc.returncode == 0, proc.stderr[-3000:]
    line = next(x for x in proc.stdout.splitlines() if x.startswith("PROBE_REPORT="))
    data: dict[str, Any] = json.loads(line.removeprefix("PROBE_REPORT="))
    return data


def test_import_creates_deletes_or_changes_no_repo_file(report: dict[str, Any]) -> None:
    assert report["created"] == []
    assert report["deleted"] == []
    assert report["changed"] == []


def test_import_leaves_process_state_unchanged(report: dict[str, Any]) -> None:
    assert report["after"] == report["before"]


def test_frap_builds_from_grid4x4_config(report: dict[str, Any]) -> None:
    assert report["phase_pairs"] == 8
    assert len(report["directions"]) == 12
    assert sorted(report["directions"].values()) == list(range(12))
    assert report["demand_shape"] == 1
    assert report["q_shape"] == [1, 8]
    assert report["mplight_state_callable"] is True


def test_weights_only_checkpoint_round_trip(report: dict[str, Any]) -> None:
    assert report["roundtrip_equal"] is True
    assert report["num_tensors"] == 14


def test_repeated_load_is_cached_and_binding_mismatch_raises(report: dict[str, Any]) -> None:
    assert report["cached"] is True
    assert report["mismatch_raises"] is True


def test_config_is_completed_with_absolute_network(report: dict[str, Any]) -> None:
    assert report["network_exists"] is True
    assert report["network"].endswith(
        "vendor/resco/resco_benchmark/environments/grid4x4/grid4x4.net.xml"
    )
    assert report["route"] is None
    assert report["map"] == "grid4x4"
    assert report["algorithm"] == "MPLight"
