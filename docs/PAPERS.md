# Papers and what came from where

## Citations

- **MPLight**: Chacha Chen, Hua Wei, Nan Xu, Guanjie Zheng, Ming Yang, Yuanhao Xiong, Kai Xu,
  Zhenhui Li. *Toward A Thousand Lights: Decentralized Deep Reinforcement Learning for
  Large-Scale Traffic Signal Control.* Proceedings of the AAAI Conference on Artificial
  Intelligence (AAAI), 2020.
- **EMVLight**: Haoran Su, Yaofeng D. Zhong, Biswadip Dey, Amit Chakraborty. *EMVLight: A
  Decentralized Reinforcement Learning Framework for Efficient Passage of Emergency
  Vehicles.* Proceedings of the AAAI Conference on Artificial Intelligence (AAAI), 2022.
- **FRAP** (the network MPLight uses): Guanjie Zheng et al. *Learning Phase Competition for
  Traffic Signal Control.* CIKM 2019.
- **RESCO** (the code we vendor): James Ault, Guni Sharon. *Reinforcement Learning Benchmarks
  for Traffic Signal Control.* NeurIPS 2021 Datasets and Benchmarks Track.
  Code: <https://github.com/Pi-Star-Lab/RESCO>, commit `f1ed9a174f8de41fc9d8689373b836bc882570dc`
  (RESCO v2.0). The code is GPL-3.0; the grid4x4 network and demand files are CC BY-NC-SA 4.0.
  See `vendor/resco/README.md`.

## PressureAgent (MPLight)

| From the paper | Copied from RESCO (unmodified) | Written by us | Left out, and why |
|---|---|---|---|
| Max-pressure-based state (current phase + pressure per movement) and reward (−pressure) | `mdp_options/states.py` (`mplight`), `mdp_options/rewards.py` (`pressure`) | `sim/telemetry_builder.py` turns the observation into our `TelemetryRecord` | — |
| FRAP phase-competition network; one network shared by all signals (parameter sharing) | `agents/action_value/mplight.py` (`FRAP`, `MPLight`), `agents/action_value/pfrl_dqn.py` (shared DQN) | `agents/mplight_policy.py` (adapter: weights-only load, eval mode, lock around inference) | — |
| Decentralised training with DQN | `main.py` (`run_trial`), `multi_signal.py`, `traffic_signal.py` | `scripts/train_mplight.py` + `resco_train_driver.py` (rotates demand files 1–4; clean checkpoint + `meta.json`) | Training 100 short episodes instead of the paper's long runs (time) |
| Acting at every signal, every step | — | `PressureAgent`: runs only when a DSL trigger fires (event-triggered), skips held signals; `MplightBaseline` reproduces "every signal, every step" for evaluation | — |

## EmvAgent (EMVLight)

| From the paper | Copied from RESCO | Written by us | Left out, and why |
|---|---|---|---|
| Dynamic routing: recompute the EMV's fastest route at each intersection from live travel times | — | `routing/emv_router.py` (recursive branch-and-bound `find_route`; Dijkstra reference), `EmvAgent` re-routing | — |
| Pre-empt signals ahead of the EMV (green wave) and release behind | — | `EmvAgent` (phase per turn from `RoadGraph.movements`), `CityGrid` hold invariant, simulator hold handling | — |
| Decentralised RL signal agents with EMV-aware state and reward (multi-class agents) | — | — | **Left out**: no public code, and the rule-based pre-emption already gives the green wave. Stretch goal `feature/emvlight-rl` could reuse the vendored DQN machinery. |
| Their own simulator setup and maps | — | We use RESCO's grid4x4 and SUMO | Different evaluation network; numbers are not comparable to the paper's |

Everything that is graded (events, DSL, ADTs and invariants, agents, concurrency, tests, docs)
is ours. The vendored files are byte-identical to upstream (`vendor/resco/MANIFEST.sha256`).
