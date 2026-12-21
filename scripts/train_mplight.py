"""Train the MPLight network on grid4x4 with RESCO's own training runner.

Usage::

    python scripts/train_mplight.py                      # 100 episodes -> models/mplight/
    python scripts/train_mplight.py --episodes 1 --out /tmp/mplight-smoke --verify

Training uses demand files ``grid4x4_1..4.rou.xml`` in turn, one per episode;
``grid4x4_5.rou.xml`` is held out for ``scripts/evaluate.py``. RESCO runs in a
subprocess (``scripts/resco_train_driver.py``) so that its import-time config
handling never touches this process.

Outputs in ``--out``:

- ``mplight.pt``: ``{"model_state_dict": ...}`` with the FRAP weights only, so it loads
  with ``torch.load(weights_only=True)``. RESCO's own checkpoint also pickles a YAML
  float from its config into the optimizer state, which torch >= 2.6 refuses to load
  by default.
- ``meta.json``: episodes, measured seconds per episode, demand files, RESCO commit,
  model shape (phase pairs, directions, observation length) and library versions.

Training is not reproducible run to run: RESCO ignores its ``seed`` option and starts
SUMO with ``--random``.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import re
import subprocess
import sys
import tempfile
import time
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parent.parent
RESCO_DIR = REPO / "vendor" / "resco" / "resco_benchmark"
DRIVER = Path(__file__).resolve().parent / "resco_train_driver.py"
TRAIN_ROUTES = [f"grid4x4_{i}.rou.xml" for i in (1, 2, 3, 4)]
HELD_OUT_ROUTE = "grid4x4_5.rou.xml"
RESCO_COMMIT = "f1ed9a174f8de41fc9d8689373b836bc882570dc"

_EPISODE = re.compile(r"Episode: (\d+), Best: \d+, Best Reward: \S+, Episode Reward: (\S+)")
_RUN_PATH = "[signalmind] RUN_PATH="
_NOISE = (
    "Gym has been unmaintained",
    "Please upgrade to Gymnasium",
    "Users of this version of Gym",
    "See the migration guide",
)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments."""
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument(
        "--episodes",
        type=int,
        default=100,
        help="training episodes, one simulated hour each (default 100, as RESCO)",
    )
    p.add_argument(
        "--out",
        type=Path,
        default=REPO / "models" / "mplight",
        help="output folder for mplight.pt and meta.json (default models/mplight)",
    )
    p.add_argument(
        "--libsumo",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="use libsumo (fast, default) or traci",
    )
    p.add_argument(
        "--verify",
        action="store_true",
        help="also run one greedy episode and reload the saved model",
    )
    args = p.parse_args(argv)
    if args.episodes < 1:
        p.error("--episodes must be at least 1")
    return args


def resco_command(args: argparse.Namespace, log_dir: str) -> list[str]:
    """Build the driver command line (RESCO's own `key:value` arguments)."""
    return [
        sys.executable,
        str(DRIVER),
        "@grid4x4",
        "@MPLight",
        f"route:{TRAIN_ROUTES[0]}",
        "flow:0",
        f"episodes:{args.episodes}",
        "save_model:True",
        f"save_frequency:{args.episodes}",
        f"testing:{1 if args.verify else 0}",
        "save_console_log:False",
        f"log_dir:{log_dir}",
        f"libsumo:{args.libsumo}",
        "gui:False",
    ]


def run_training(args: argparse.Namespace, log_dir: str) -> dict[str, Any]:
    """Run RESCO, stream its progress, and time the episodes."""
    env = dict(os.environ, SIGNALMIND_TRAIN_ROUTES=",".join(TRAIN_ROUTES))
    if "SUMO_HOME" not in env:
        import sumo

        env["SUMO_HOME"] = os.path.dirname(sumo.__file__)

    start = time.monotonic()
    episode_times: list[float] = []
    rewards: list[float] = []
    greedy_reward: float | None = None
    run_path: str | None = None
    proc = subprocess.Popen(
        resco_command(args, log_dir),
        cwd=RESCO_DIR,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    assert proc.stdout is not None
    for line in proc.stdout:
        line = line.rstrip()
        if line.startswith(_NOISE):
            continue
        if line.startswith(_RUN_PATH):
            run_path = line.removeprefix(_RUN_PATH)
            continue
        m = _EPISODE.search(line)
        if m is None:
            if "Traceback" in line or "Error" in line or line.startswith("[signalmind]"):
                print(line, flush=True)
            continue
        k, reward = int(m.group(1)), float(m.group(2))
        if k > args.episodes:  # the greedy (testing) episode after training
            greedy_reward = reward
            print(f"greedy episode: reward {reward:.0f}", flush=True)
            continue
        episode_times.append(time.monotonic() - start)
        rewards.append(reward)
        print(f"episode {k}/{args.episodes}: reward {reward:.0f}", flush=True)
        if k == 1:
            eta = episode_times[0] * args.episodes / 60
            print(
                f"  first episode took {episode_times[0]:.1f} s (incl. startup): "
                f"expect about {eta:.1f} min for {args.episodes} episodes",
                flush=True,
            )
    if proc.wait() != 0 or run_path is None or not rewards:
        raise SystemExit(f"RESCO training failed (exit code {proc.returncode}); see output above.")

    total = episode_times[-1]
    per_episode = (
        (total - episode_times[0]) / (len(episode_times) - 1)
        if len(episode_times) > 1
        else episode_times[0]
    )
    return {
        "run_path": run_path,
        "rewards": rewards,
        "greedy_reward": greedy_reward,
        "seconds_per_episode": round(per_episode, 2),
        "training_seconds": round(total, 1),
    }


def save_outputs(args: argparse.Namespace, result: dict[str, Any]) -> None:
    """Write the weights-only mplight.pt and meta.json to --out."""
    import torch

    run_path = Path(result["run_path"])
    # Our own checkpoint from this run, so loading it with pickle is safe.
    checkpoint = torch.load(run_path / "agt_MPLight.pt", weights_only=False, map_location="cpu")
    args.out.mkdir(parents=True, exist_ok=True)
    torch.save({"model_state_dict": checkpoint["model_state_dict"]}, args.out / "mplight.pt")

    shape = json.loads((run_path / "signalmind_meta.json").read_text())
    meta = {
        "episodes": args.episodes,
        "seconds_per_episode": result["seconds_per_episode"],
        "training_seconds": result["training_seconds"],
        "episode_rewards": result["rewards"],
        "greedy_episode_reward": result["greedy_reward"],
        "train_routes": TRAIN_ROUTES,
        "held_out_route": HELD_OUT_ROUTE,
        "resco_commit": RESCO_COMMIT,
        **shape,
        "sumo_binding": "libsumo" if args.libsumo else "traci",
        "versions": {pkg: version(pkg) for pkg in ("torch", "pfrl", "eclipse-sumo", "numpy")}
        | {"python": platform.python_version()},
        "trained_at_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "reproducible": False,
    }
    (args.out / "meta.json").write_text(json.dumps(meta, indent=2) + "\n")


def verify(out: Path) -> None:
    """Reload mplight.pt with weights_only=True into RESCO's FRAP and print Q-values."""
    import torch

    from signalmind.resco_bridge import load_resco

    mods = load_resco()
    pairs = [list(p) for p in mods.config.phase_pairs]
    frap = mods.mplight.FRAP(
        len(pairs), pairs, mods.mplight.build_comp_mask(pairs), torch.device("cpu")
    )
    state = torch.load(out / "mplight.pt", weights_only=True, map_location="cpu")
    frap.load_state_dict(state["model_state_dict"])
    frap.eval()
    obs = torch.tensor([[0.0] + [3.0, 1.0, 0.0] * 4])  # phase 0, some pressure per direction
    with torch.no_grad():
        q = frap(obs).q_values[0].tolist()
    print(
        "verify: Q-values "
        + ", ".join(f"{v:.2f}" for v in q)
        + f" -> best phase {max(range(len(q)), key=q.__getitem__)}",
        flush=True,
    )


def main(argv: list[str] | None = None) -> int:
    """Train, save and optionally verify. Returns the exit code."""
    args = parse_args(argv)
    with tempfile.TemporaryDirectory(prefix="signalmind-resco-") as log_dir:
        result = run_training(args, log_dir)
        save_outputs(args, result)
    print(
        f"saved {args.out / 'mplight.pt'} and meta.json "
        f"({result['seconds_per_episode']} s/episode, {result['training_seconds']} s total)"
    )
    if args.verify:
        verify(args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
