"""Blackbox tests for MplightPolicy (adapter to the vendored MPLight/FRAP model).

Partitions:
- a tiny model saved by a fixture (random FRAP weights, weights-only file + meta.json) loads;
  q_values has one entry per phase; best_phase is the argmax and a valid index;
- best_phase restricted to the first n phases (a signal with fewer phases);
- the committed models/mplight model loads and answers;
- missing model file → FileNotFoundError that tells the user to run
  scripts/train_mplight.py;
- meta.json that does not match RESCO's grid4x4 config → ValueError;
- an observation of the wrong length → ValueError;
- inference is deterministic (evaluation mode, no exploration).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import torch

from signalmind.agents import MplightPolicy
from signalmind.resco_bridge import load_resco

REPO = Path(__file__).resolve().parent.parent
OBS = (0.0, 3.0, 1.0, 0.0, 2.0, 5.0, 0.0, 1.0, 1.0, 0.0, 4.0, 0.0, 2.0)


@pytest.fixture(scope="module")
def tiny_model(tmp_path_factory: pytest.TempPathFactory) -> Path:
    mods = load_resco(use_libsumo=True)
    pairs = [list(p) for p in mods.config.phase_pairs]
    torch.manual_seed(0)
    frap = mods.mplight.FRAP(len(pairs), pairs, mods.mplight.build_comp_mask(pairs),
                             torch.device("cpu"))  # fmt: skip
    out = tmp_path_factory.mktemp("model")
    torch.save({"model_state_dict": frap.state_dict()}, out / "mplight.pt")
    meta = {"num_actions": len(pairs), "obs_length": 13, "phase_pairs": pairs}
    (out / "meta.json").write_text(json.dumps(meta))
    return out


def test_tiny_model_answers(tiny_model: Path) -> None:
    policy = MplightPolicy(tiny_model)
    q = policy.q_values(OBS)
    assert len(q) == 8 == policy.num_actions
    best = policy.best_phase(OBS)
    assert 0 <= best < 8
    assert q[best] == max(q)
    assert policy.q_values(OBS) == q  # deterministic


def test_best_phase_restricted_to_signal_phases(tiny_model: Path) -> None:
    policy = MplightPolicy(tiny_model)
    q = policy.q_values(OBS)
    assert policy.best_phase(OBS, num_phases=3) == max(range(3), key=q.__getitem__)


def test_committed_model_loads() -> None:
    policy = MplightPolicy(REPO / "models" / "mplight")
    assert 0 <= policy.best_phase(OBS) < 8


def test_missing_model_tells_user_to_train(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="train_mplight.py"):
        MplightPolicy(tmp_path)


def test_meta_mismatch_rejected(tiny_model: Path, tmp_path: Path) -> None:
    (tmp_path / "mplight.pt").write_bytes((tiny_model / "mplight.pt").read_bytes())
    (tmp_path / "meta.json").write_text(json.dumps({"num_actions": 4, "obs_length": 13}))
    with pytest.raises(ValueError, match="num_actions"):
        MplightPolicy(tmp_path)


def test_wrong_observation_length(tiny_model: Path) -> None:
    with pytest.raises(ValueError, match="obs"):
        MplightPolicy(tiny_model).q_values(OBS[:5])
