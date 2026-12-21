"""Run RESCO's own MPLight training runner, rotating demand files per episode.

Started by ``scripts/train_mplight.py`` as a subprocess with
``cwd=vendor/resco/resco_benchmark`` and RESCO's own command-line arguments in
``sys.argv``, so RESCO's import-time config handling behaves exactly as in a normal
RESCO run and stays out of the parent process.

What is ours (nothing under vendor/ is edited):
- ``RotatingDemand`` subclasses RESCO's ``MultiSignal`` and, before each episode,
  points the simulation at the next training demand file (``SIGNALMIND_TRAIN_ROUTES``,
  comma-separated file names in the grid4x4 folder). RESCO's own flow step, which only
  knows one route file per map, is switched off with ``flow:0``. Its one effect at
  flow 1.0, ``departLane="free"`` on every vehicle, is reproduced on a copy written
  to the run folder.
- After RESCO's ``run_trial()`` finishes, the model shape is written to
  ``signalmind_meta.json`` in the run folder and the run folder is printed.
"""

from __future__ import annotations

import json
import os
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from signalmind.resco_bridge import vendored_resco_dir

# Before RESCO's config is imported: it rmtrees build/dist/.egg-info entries next to its
# package, which would be site-packages after a non-editable install.
vendored_resco_dir()

import resco_benchmark.main as resco_main  # noqa: E402
from resco_benchmark.config.config import config as cfg  # noqa: E402
from resco_benchmark.multi_signal import MultiSignal  # noqa: E402

ENV_DIR = Path(cfg.network).parent
ROUTES = [ENV_DIR / name for name in os.environ["SIGNALMIND_TRAIN_ROUTES"].split(",")]


def free_lane_copy(src: Path, run_path: str) -> str:
    """Copy a demand file into the run folder with departLane="free" on every vehicle."""
    dst = Path(run_path) / f"demand_{src.name}"
    tree = ET.parse(src)
    for child in tree.getroot():
        if child.tag in ("vehicle", "trip"):
            child.set("departLane", "free")
    tree.write(dst)
    return str(dst)


class RotatingDemand(MultiSignal):  # type: ignore[misc]
    """RESCO's MultiSignal environment, with one training demand file per episode in turn."""

    def reset(self, seed: Any = None, options: Any = None) -> Any:
        """Switch to the next demand file, then reset as RESCO does."""
        src = ROUTES[self.cumulative_episode % len(ROUTES)]
        cfg.route = free_lane_copy(src, cfg.run_path)
        self.original_route = cfg.route
        self.sumo_cmd = None  # RESCO caches the SUMO command; rebuild it with the new route
        print(f"[signalmind] episode {self.cumulative_episode + 1}: demand {src.name}", flush=True)
        return super().reset(seed=seed, options=options)


def main() -> None:
    """Run RESCO's training loop with RotatingDemand, then record the model shape."""
    resco_main.MultiSignal = RotatingDemand
    resco_main.run_trial()

    directions = dict(cfg.directions)
    meta = {
        "phase_pairs": [list(p) for p in cfg.phase_pairs],
        "directions": {str(k): int(v) for k, v in directions.items()},
        "demand_shape": int(cfg.demand_shape),
        "num_actions": len(cfg.phase_pairs),
        "obs_length": 1 + len(directions) * int(cfg.demand_shape),
        "step_length": int(cfg.step_length),
        "yellow_length": int(cfg.yellow_length),
        "run_uuid": str(cfg.uuid),
    }
    Path(cfg.run_path, "signalmind_meta.json").write_text(json.dumps(meta, indent=2))
    print(f"[signalmind] RUN_PATH={cfg.run_path}", flush=True)


if __name__ == "__main__":
    main()
