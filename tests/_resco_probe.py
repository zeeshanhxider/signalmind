"""Child-process probe for test_resco_bridge.py (not collected by pytest).

Imports RESCO in-process through ``signalmind.resco_bridge`` in a fresh interpreter and
prints a JSON report: files created/deleted/changed in the repo, process state before and
after (cwd, argv, root logging, stdout), and a FRAP forward pass plus a weights-only
checkpoint round trip.
"""

from __future__ import annotations

import json
import logging
import os
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SKIP_DIRS = {".venv", ".git", "__pycache__", ".mypy_cache", ".ruff_cache", ".pytest_cache"}


def snapshot() -> dict[str, tuple[int, int]]:
    out: dict[str, tuple[int, int]] = {}
    for root, dirs, files in os.walk(REPO):
        # .egg-info folders are NOT skipped: they are one of the kinds RESCO deletes.
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for name in files:
            p = Path(root, name)
            st = p.stat()
            out[p.relative_to(REPO).as_posix()] = (st.st_size, st.st_mtime_ns)
    return out


def process_state() -> dict[str, object]:
    root = logging.getLogger()
    return {
        "cwd": os.getcwd(),
        "argv": list(sys.argv),
        "root_handlers": [id(h) for h in root.handlers],
        "root_level": root.level,
        "stdout": id(sys.stdout),
        "stderr": id(sys.stderr),
    }


def main() -> None:
    before_files = snapshot()
    before_state = process_state()

    from signalmind.resco_bridge import load_resco

    mods = load_resco(use_libsumo=True)

    after_state = process_state()
    after_files = snapshot()

    import torch

    cfg = mods.config
    phase_pairs = [list(p) for p in cfg.phase_pairs]
    mask = mods.mplight.build_comp_mask(phase_pairs)
    frap = mods.mplight.FRAP(len(phase_pairs), phase_pairs, mask, torch.device("cpu"))
    frap.eval()
    obs = torch.tensor([[0.0] + [float(i) for i in range(12)]])
    with torch.no_grad():
        q = frap(obs).q_values

    # Weights-only checkpoint round trip: the format scripts/train_mplight.py writes.
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp, "mplight.pt")
        torch.save({"model_state_dict": frap.state_dict()}, path)
        state = torch.load(path, weights_only=True, map_location="cpu")
        frap2 = mods.mplight.FRAP(len(phase_pairs), phase_pairs, mask, torch.device("cpu"))
        frap2.load_state_dict(state["model_state_dict"])
        frap2.eval()
        with torch.no_grad():
            q2 = frap2(obs).q_values

    second = load_resco(use_libsumo=True)
    try:
        load_resco(use_libsumo=False)
        mismatch_raises = False
    except ValueError:
        mismatch_raises = True

    report = {
        "created": sorted(set(after_files) - set(before_files)),
        "deleted": sorted(set(before_files) - set(after_files)),
        "changed": sorted(
            k for k in before_files.keys() & after_files.keys() if before_files[k] != after_files[k]
        ),
        "before": before_state,
        "after": after_state,
        "q_shape": list(q.shape),
        "roundtrip_equal": bool(torch.equal(q, q2)),
        "num_tensors": len(state["model_state_dict"]),
        "phase_pairs": len(phase_pairs),
        "directions": dict(cfg.directions),
        "demand_shape": int(cfg.demand_shape),
        "mplight_state_callable": callable(mods.states.mplight),
        "network": str(cfg.network),
        "network_exists": os.path.isabs(cfg.network) and os.path.isfile(cfg.network),
        "route": cfg.route,
        "map": cfg.map,
        "algorithm": cfg.algorithm,
        "cached": second is mods,
        "mismatch_raises": mismatch_raises,
    }
    print("PROBE_REPORT=" + json.dumps(report))


if __name__ == "__main__":
    main()
