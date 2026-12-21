# SignalMind: event-triggered traffic agents

SE-314 semester project. A 4×4 grid of signalised intersections runs in the
[SUMO](https://eclipse.dev/sumo/) traffic simulator. The simulator streams
events; trigger policies written in our own DSL (`.tp` files) decide which
event, under which condition, wakes which agent. Two agents, each built on an
AAAI paper:

- **PressureAgent**: MPLight (Chen et al., AAAI 2020), using RESCO's FRAP + DQN
  implementation trained by us on grid4x4.
- **EmvAgent**: EMVLight dynamic routing and signal pre-emption for
  ambulances (Su et al., AAAI 2022), implemented from the paper.

> Status: project skeleton. Training, simulation and agents arrive in later
> branches (see `CLAUDE.md`, section 9).

## Install

Team Python version: **3.12** (3.11 also works; 3.13+ is not supported).

```bash
python3.12 -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
python -m pip install --upgrade pip
pip install -e ".[dev]"              # also installs SUMO 1.29.0 from PyPI
```

Always install in **editable** mode (`-e`). The vendored RESCO code must be loaded from
`vendor/resco/`. On import, RESCO deletes folders ending in `build`/`dist`/`.egg-info`
next to its package, so we refuse to load it from site-packages.

SUMO comes from the `eclipse-sumo` pip package; no separate install is needed.
Point `SUMO_HOME` at it (add the line to your shell profile):

```bash
export SUMO_HOME="$(python -c 'import sumo, os; print(os.path.dirname(sumo.__file__))')"
```

`libsumo` (fast, in-process) works on Linux and on macOS arm64; we tested it with SUMO
1.29.0. The SUMO GUI needs `traci` instead.

## Check

ruff, mypy --strict and pytest are run locally before every commit (there is no CI server):

```bash
ruff check signalmind tests
mypy --strict signalmind
pytest
```

**Never run anything with `python -O`.** It strips `assert` statements, which
disables the `_check_rep` invariant checks.

## Train

The trained MPLight model is committed in `models/mplight/` (`mplight.pt` plus
`meta.json`), so you only need this to retrain:

```bash
python scripts/train_mplight.py            # 100 episodes, a few seconds each with libsumo
python scripts/train_mplight.py --episodes 1 --out /tmp/mplight-smoke --verify   # smoke test
```

It trains with RESCO's own runner on demand files `grid4x4_1..4.rou.xml`.
`grid4x4_5.rou.xml` is held out for evaluation. See `vendor/resco/README.md` for
what is vendored and why.

## Run, evaluate

Coming in `feature/runtime-concurrency` and `feature/evaluation`.

## Licence

- Our code: **GPL-3.0** (see `LICENSE`), because we vendor GPL-3.0 code from
  [RESCO](https://github.com/Pi-Star-Lab/RESCO) (Ault & Sharon).
- The **grid4x4 network and route files** that come with RESCO keep their own licence,
  **CC BY-NC-SA 4.0**, with its own `LICENSE` file next to them under
  `vendor/resco/`. They are not GPL.
