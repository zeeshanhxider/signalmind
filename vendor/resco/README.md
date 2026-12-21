# Vendored RESCO (MPLight subset)

This folder holds an **unmodified** copy of part of
[RESCO](https://github.com/Pi-Star-Lab/RESCO), the Reinforcement Learning Benchmarks
for Traffic Signal Control by James Ault and Guni Sharon (NeurIPS 2021 Datasets and
Benchmarks). We use its MPLight implementation (FRAP network + DQN), its SUMO signal
wrapper and its grid4x4 scenario.

- **Source:** https://github.com/Pi-Star-Lab/RESCO
- **Commit:** `f1ed9a174f8de41fc9d8689373b836bc882570dc` ("RESCO v2.0", 2025-10-28)
- **Changes:** none. Every file is byte-for-byte the upstream file. The package keeps its
  name `resco_benchmark`, so not even import paths change. `MANIFEST.sha256` lists the
  SHA-256 of every file, and `tests/test_vendor_resco.py` fails if any file is edited,
  removed or added.
- **How it is imported:** `pyproject.toml` installs `vendor/resco/resco_benchmark` as the
  top-level package `resco_benchmark`. In-process use goes only through
  `signalmind/resco_bridge.py` (see "Import-time side effects" below). Training goes
  through `scripts/train_mplight.py`.

## Licences

- **Code:** GPL-3.0 (`LICENSE`, RESCO's own copy). This is why SignalMind is GPL-3.0.
- **grid4x4 network and demand files:** **CC BY-NC-SA 4.0**
  (`resco_benchmark/environments/grid4x4/LICENSE`). They are *not* GPL. Keep the attribution
  and the non-commercial, share-alike terms.
  `resco_benchmark/environments/LICENSE` is RESCO's note that each environment
  has its own licence.

## Files

Code (GPL-3.0), all under `resco_benchmark/`:

| File | What it is | Why we need it |
|---|---|---|
| `agents/action_value/mplight.py` | `MPLight` agent and the `FRAP` network, `build_comp_mask` | **the model we train and run** (PressureAgent) |
| `agents/action_value/pfrl_dqn.py` | `DQNAgent` / `SharedDQN` on top of pfrl | MPLight's DQN learner (parameter sharing across all 16 signals) |
| `agents/agent.py` | `Agent`, `SharedAgent` base classes | imported by the two files above |
| `mdp_options/states.py` | state functions, incl. **`mplight`** (current phase + pressure per direction) | the exact observation the model was trained on |
| `mdp_options/rewards.py` | reward functions, incl. **`pressure`** | MPLight's training reward |
| `traffic_signal.py` | `Signal`: per-intersection SUMO wrapper (phases, lanes, queues) | builds the observations; used by `sim/` |
| `multi_signal.py` | `MultiSignal`: the gym environment over all signals | RESCO's training environment |
| `main.py` | `run_trial()`: RESCO's training/evaluation runner | `scripts/train_mplight.py` trains through it |
| `config/config.py` + `config.yaml`, `agent.yaml`, `signal.yaml`, `pretty_names.yaml` | quik_config loader and profiles (`@grid4x4`, `@MPLight`, phase pairs and lane sets per signal) | every module above reads this global config |
| `agents/static/fixed.py`, `maxpressure.py`, `maxwave.py` | fixed-time and max-pressure controllers | imported by `multi_signal.py`; max-pressure is our baseline |
| `mdp_options/actions.py`, `mdp_options/state_builder.py` | action sets, configurable state builder | imported by `multi_signal.py` / `main.py` |
| `utils/utils.py`, `utils/logs.py`, `utils/add_flow.py`, `utils/csv_to_flo.py` | helpers, result-log parsing, demand scaling | imported by the files above |
| `config/optuna_objectives.py` | hyper-parameter search objectives | imported by `main.py` (never used by us) |
| `__init__.py`, `agents/__init__.py`, `config/__init__.py`, `mdp_options/__init__.py` | package markers | |

Data (CC BY-NC-SA 4.0), under `resco_benchmark/environments/grid4x4/`:

| File | What it is |
|---|---|
| `grid4x4.net.xml` | the 4×4 SUMO network: 16 signalised junctions `A0`…`D3` |
| `grid4x4.sumocfg` | RESCO's SUMO config for the network |
| `grid4x4_1.rou.xml` … `grid4x4_4.rou.xml` | **training** demand (one simulated hour each, about 1,500 vehicles) |
| `grid4x4_5.rou.xml` | **held-out** demand for `scripts/evaluate.py`, never used in training |
| `LICENSE` | CC BY-NC-SA 4.0 notice |

The five demand files are extracted unchanged, names included, from RESCO's
`grid4x4.zip`, which holds 1,400 such files (245 MB unzipped). We do not vendor the
19.7 MB zip itself.

Not copied: the other algorithms (IDQN, MA2C, CoSLight, …), the other maps, the
experiment runners and the plotting utilities. None of them is imported by the files above.

## Upstream quirks and our workarounds (no vendored file is changed)

1. **grid4x4 route path points to nothing.** `config.yaml` sets grid4x4 to
   `route: grid4x4`, but no such file exists (RESCO v1 appended `_<n>.rou.xml` itself; v2
   dropped that). A plain `python main.py @grid4x4 @MPLight` fails with
   `FileNotFoundError: Route file not found`. Also, with the default `flow: 1.0`, RESCO's
   flow step looks for a single `grid4x4.rou.xml`.
   **Workaround** (in `scripts/resco_train_driver.py` and its arguments): pass
   `route:grid4x4_1.rou.xml flow:0`. `flow:0` only skips RESCO's flow step. A
   `MultiSignal` subclass then switches to the next training demand file before each
   episode, and writes a copy with `departLane="free"` on every vehicle. That
   attribute is the only effect RESCO's flow step has at `flow: 1.0`.
2. **torch ≥ 2.6 cannot reload RESCO checkpoints by default.** `DQNAgent.save` stores the
   optimizer state, which contains the learning rate as a ruamel-YAML `ScalarFloat` from
   the config. Since torch 2.6, `torch.load` defaults to `weights_only=True` and refuses it
   (`UnpicklingError: Unsupported global ... ScalarFloat`).
   **Workaround:** `scripts/train_mplight.py` re-saves the FRAP weights alone as
   `models/mplight/mplight.pt`, which loads with `weights_only=True`. To reload a raw RESCO
   checkpoint with RESCO's own `load_model:` option, set
   `TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD=1` (only for checkpoints you produced yourself).
3. **Import-time side effects** of `config/config.py`:
   - it parses `sys.argv` with quik_config;
   - it calls `os.chdir("..")` unless the working directory ends in `resco_benchmark`;
   - it deletes any folder ending in `build`, `dist` or `.egg-info` directly inside
     `vendor/resco/`;
   - it creates run folders under `log_dir`;
   - it can redirect stdout and logging.

   **Workaround:**
   - Training runs RESCO in a subprocess whose working directory is `resco_benchmark/`.
   - In-process use goes through `signalmind/resco_bridge.py`. It swaps `sys.argv`
     only during the import, with an `argv[0]` containing `utils`, which makes RESCO
     skip its chdir, run-folder and logging setup. It restores cwd, argv, logging and
     stdout afterwards, then completes the config fields we read (directions,
     absolute network path, map, algorithm; route left to the caller).
   - `tests/test_resco_bridge.py` proves the import creates, deletes and changes nothing in the repo.
   - The `rmtree` itself cannot be switched off. So before any import of RESCO's config
     (bridge and training driver), `vendored_resco_dir()` checks that `resco_benchmark`
     comes from this folder, not from site-packages after a non-editable install, and
     that nothing here ends in `build`, `dist` or `.egg-info`. Otherwise it refuses to
     import (`tests/test_resco_bridge_guard.py`). Install with `pip install -e .`.
4. Minor and harmless: `main.py` calls `logger.error(msg, e)` with a stray argument, so a
   failed `load_model` also prints a logging `TypeError`. RESCO ignores its `seed` option
   and starts SUMO with `--random`, so training is not reproducible run to run.

## Re-vendoring (only if we ever move to another commit)

```bash
git clone https://github.com/Pi-Star-Lab/RESCO /tmp/resco && git -C /tmp/resco checkout <commit>
# copy the files listed above into vendor/resco/ (same relative paths), then:
unzip -p /tmp/resco/resco_benchmark/environments/grid4x4/grid4x4.zip grid4x4_1.rou.xml \
  > vendor/resco/resco_benchmark/environments/grid4x4/grid4x4_1.rou.xml   # likewise 2..5
cd vendor/resco && find . -type f ! -name README.md ! -name MANIFEST.sha256 \
  | LC_ALL=C sort | sed 's|^\./||' | xargs shasum -a 256 > MANIFEST.sha256
```

Then update the commit hash in this file and in `signalmind/resco_bridge.py`
(`RESCO_COMMIT`) and `scripts/train_mplight.py`, and retrain the model.
