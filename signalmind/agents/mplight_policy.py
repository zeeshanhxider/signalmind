"""MplightPolicy: the trained MPLight network (RESCO's FRAP model) behind a small, locked API.

This is the only module that touches the vendored RESCO model classes (CLAUDE.md section 10).
"""

from __future__ import annotations

import json
import threading
from collections.abc import Sequence
from os import PathLike
from pathlib import Path
from typing import Any

import torch

from signalmind.resco_bridge import load_resco

REPO = Path(__file__).resolve().parent.parent.parent
#: Where scripts/train_mplight.py writes the model by default.
DEFAULT_MODEL_DIR = REPO / "models" / "mplight"


class MplightPolicy:
    """The trained MPLight Q-network, used read-only for inference.

    The model is RESCO's FRAP network, rebuilt from RESCO's grid4x4 config and loaded from
    ``mplight.pt`` (weights only) in evaluation mode: no exploration, no learning. One
    network serves all signals: this is MPLight's parameter sharing.

    Thread safety: torch modules are not guaranteed thread-safe, so every forward pass runs
    under ``_lock``. All other fields are fixed after construction.
    """

    def __init__(
        self, model_dir: str | PathLike[str] = DEFAULT_MODEL_DIR, *, use_libsumo: bool = True
    ) -> None:
        """Load the model.

        Requires: model_dir holds ``mplight.pt`` and ``meta.json`` written by
                  scripts/train_mplight.py; use_libsumo matches the binding the rest of the
                  process uses for RESCO.
        Effects:  imports RESCO through the bridge (once per process) and loads the weights.

        Args:
            model_dir: folder with the trained model.
            use_libsumo: SUMO binding to import RESCO with (see resco_bridge.load_resco).
        Raises:
            FileNotFoundError: if mplight.pt or meta.json is missing (the message says to run
                scripts/train_mplight.py).
            ValueError: if meta.json does not match RESCO's grid4x4 config.
        """
        folder = Path(model_dir)
        weights, meta_path = folder / "mplight.pt", folder / "meta.json"
        for path in (weights, meta_path):
            if not path.is_file():
                raise FileNotFoundError(
                    f"{path} not found: train the model first with "
                    f"'python scripts/train_mplight.py --out {folder}'"
                )
        mods = load_resco(use_libsumo=use_libsumo)
        cfg = mods.config
        pairs = [list(p) for p in cfg.phase_pairs]
        obs_length = 1 + len(cfg.directions) * int(cfg.demand_shape)
        meta = json.loads(meta_path.read_text())
        if meta.get("num_actions") != len(pairs):
            raise ValueError(
                f"model num_actions {meta.get('num_actions')} != "
                f"{len(pairs)} phases in RESCO's config"
            )
        if meta.get("obs_length") != obs_length:
            raise ValueError(f"model obs_length {meta.get('obs_length')} != {obs_length}")
        if "phase_pairs" in meta and meta["phase_pairs"] != pairs:
            raise ValueError("model phase_pairs differ from RESCO's grid4x4 config")

        model: Any = mods.mplight.FRAP(
            len(pairs), pairs, mods.mplight.build_comp_mask(pairs), torch.device("cpu")
        )
        state = torch.load(weights, weights_only=True, map_location="cpu")
        model.load_state_dict(state["model_state_dict"])
        model.eval()
        self._model = model
        self._num_actions = len(pairs)
        self._obs_length = obs_length
        self._lock = threading.Lock()

    @property
    def num_actions(self) -> int:
        """Number of phases the model chooses between."""
        return self._num_actions

    @property
    def obs_length(self) -> int:
        """Length of the observation the model expects."""
        return self._obs_length

    def q_values(self, obs: Sequence[float]) -> tuple[float, ...]:
        """Return the model's Q-value for every phase.

        Requires: len(obs) == obs_length (the MPLight observation from telemetry).
        Effects:  none (inference only, under the lock).

        Args:
            obs: current phase followed by the pressure of each movement.
        Returns:
            One Q-value per phase; higher is better.
        Raises:
            ValueError: if obs has the wrong length.
        """
        if len(obs) != self._obs_length:
            raise ValueError(f"obs must have {self._obs_length} entries, got {len(obs)}")
        batch = torch.tensor([list(obs)], dtype=torch.float32)
        with self._lock, torch.no_grad():
            q = self._model(batch).q_values[0]
        return tuple(float(v) for v in q.tolist())

    def best_phase(self, obs: Sequence[float], num_phases: int | None = None) -> int:
        """Return the phase with the highest Q-value.

        Requires: len(obs) == obs_length; num_phases is None or in 1..num_actions.
        Effects:  none.

        Args:
            obs: the MPLight observation.
            num_phases: consider only phases 0..num_phases-1 (for a signal with fewer phases).
        Returns:
            The best phase index.
        Raises:
            ValueError: if obs has the wrong length or num_phases is out of range.
        """
        n = self._num_actions if num_phases is None else num_phases
        if not 1 <= n <= self._num_actions:
            raise ValueError(f"num_phases must be in 1..{self._num_actions}, got {n}")
        q = self.q_values(obs)
        return max(range(n), key=q.__getitem__)
