"""Blackbox tests for scripts/train_mplight.py.

Partitions:
- arguments: valid (1 episode) / invalid (0 episodes → usage error, exit code 2);
- output of a 1-episode run (needs SUMO): ``mplight.pt`` loads with
  ``torch.load(weights_only=True)`` and holds the 14 FRAP tensors; ``meta.json`` records
  episodes, measured seconds per episode, demand files 1–4 for training and file 5 held
  out, the RESCO commit and the model shape (8 phase pairs, 12 directions, obs length 13);
- ``--verify``: a greedy episode reward and the reloaded model's Q-values are reported.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "scripts" / "train_mplight.py"


def test_zero_episodes_is_a_usage_error(tmp_path: Path) -> None:
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "--episodes", "0", "--out", str(tmp_path)],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert proc.returncode == 2
    assert "episodes" in proc.stderr


@pytest.mark.sumo
def test_one_episode_saves_weights_only_model_and_meta(tmp_path: Path) -> None:
    import torch

    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "--episodes", "1", "--out", str(tmp_path), "--verify"],
        cwd=REPO,
        capture_output=True,
        text=True,
        timeout=600,
    )
    assert proc.returncode == 0, proc.stdout[-3000:] + proc.stderr[-3000:]

    checkpoint = torch.load(tmp_path / "mplight.pt", weights_only=True, map_location="cpu")
    assert len(checkpoint["model_state_dict"]) == 14

    meta = json.loads((tmp_path / "meta.json").read_text())
    assert meta["episodes"] == 1
    assert meta["seconds_per_episode"] > 0
    assert meta["train_routes"] == [f"grid4x4_{i}.rou.xml" for i in (1, 2, 3, 4)]
    assert meta["held_out_route"] == "grid4x4_5.rou.xml"
    assert meta["resco_commit"].startswith("f1ed9a1")
    assert len(meta["phase_pairs"]) == 8
    assert len(meta["directions"]) == 12
    assert meta["obs_length"] == 13
    assert isinstance(meta["greedy_episode_reward"], float)
    assert "verify: Q-values" in proc.stdout
