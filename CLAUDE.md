# SignalMind — Event-Triggered Traffic Agents (SE-314 Semester Project)

> Put this file at the root of the repo as `CLAUDE.md`. Claude Code reads it automatically.
> Domain: **Smart Cities & Transport — adaptive traffic signals + emergency vehicle passage.**
> Language: **Python 3.12** (team version; `requires-python >=3.11,<3.13`). Simulator: **SUMO 1.29.0**.
> Licence: **GPL-3.0** for code (because we vendor GPL-3.0 code); the vendored grid4x4 network and route
> files keep their own **CC BY-NC-SA 4.0** licence.

## 1. The use case in one paragraph (for the viva)

A city district (RESCO's 4×4 SUMO grid: 16 signalised intersections) runs in the SUMO traffic simulator. Our
simulator thread streams **events** onto an event bus. The city operator writes **trigger policies** in our own
DSL (`.tp` files, parsed with ANTLR) that say *which event, under which condition, wakes which agent*. When a
trigger fires, the agent **wakes up, does its one job, and exits**. There are two agents, each built on an
AAAI paper:

| Trigger (event + condition) | Agent woken | Based on |
|---|---|---|
| `traffic_update` at an intersection **when pressure is above a threshold** (congestion) | **PressureAgent**: runs the **trained MPLight network** (RESCO's implementation: FRAP model + DQN) on that intersection's state, gets the phase with the highest Q-value, applies it, exits | MPLight: Chen et al., *Toward A Thousand Lights: Decentralized Deep RL for Large-Scale Traffic Signal Control*, AAAI 2020. Code: RESCO (Ault & Sharon), GPL-3.0 |
| `emergency_dispatch` (an ambulance enters the network) **when severity ≥ N** | **EmvAgent**: EMVLight's dynamic routing — recomputes the ambulance's fastest route at every intersection from live SUMO travel times, reroutes the vehicle in SUMO, pre-empts the next signal toward the ambulance (green wave), releases it behind, exits on arrival | EMVLight: Su et al., *EMVLight: A Decentralized RL Framework for Efficient Passage of Emergency Vehicles*, AAAI 2022. No public code: implemented from the paper |

Invariants the system enforces: *an intersection held for an ambulance cannot be changed by any other agent*,
and *every intersection is always in exactly one valid SUMO phase*.

### What comes from where (say this plainly in the viva and in `docs/PAPERS.md`)
- **Copied (vendored) code:** RESCO's MPLight (`agents/action_value/mplight.py`: FRAP network),
  its DQN wrapper (`agents/action_value/pfrl_dqn.py`), the `mplight` state and `pressure` reward
  (`mdp_options/`), the SUMO signal wrapper (`traffic_signal.py`, `multi_signal.py`) and the `grid4x4` network,
  copied from `github.com/Pi-Star-Lab/RESCO` at commit `f1ed9a1` into `vendor/resco/`, **unmodified** (the
  package keeps its name `resco_benchmark`, so not even import paths change), with RESCO's `LICENSE` and a
  `vendor/resco/README.md` listing every file. Five demand files (`grid4x4_1..5.rou.xml`) are extracted
  unchanged from RESCO's `grid4x4.zip`; the network and routes stay CC BY-NC-SA 4.0 with their own `LICENSE`.
- **Trained by us with their code:** `scripts/train_mplight.py` calls RESCO's own training runner on grid4x4
  (demand files 1–4; file 5 is held out for evaluation) and saves the model to `models/mplight/`. Training
  happens offline, before the demo.
- **Written by us:** everything graded — the simulator wrapper, events, trigger DSL, ADTs and invariants, the
  agents (the PressureAgent *uses* the trained network through an adapter), EMVLight routing and pre-emption,
  concurrency, tests and docs.
- **Left out of EMVLight for now (stretch goal):** its decentralized RL signal agents. Optional branch
  `feature/emvlight-rl` reuses the vendored DQN machinery with EMVLight's agent types and reward, if time allows.

## 2. Tech stack (keep it exactly this)

- Python 3.12 (team version), package `signalmind`, `pyproject.toml` (`pip install -e ".[dev]"`).
- Runtime deps (pinned in `pyproject.toml`): `eclipse-sumo`, `sumolib`, `traci`, `libsumo` all `==1.29.0`
  (1.29.0.1 ships no macOS wheels); `torch>=2.6`, `pfrl==0.4.0` (+ `gym==0.26.2`, which pfrl imports),
  `gymnasium`, `numpy<2`, `quik_config` (RESCO's config loader), `antlr4-python3-runtime==4.13.2`, `pyyaml`
  (for `config/city.yaml`). Dev deps: `pytest`, `mypy`, `ruff`, `pdoc`, `antlr4-tools` (Java needed only to
  regenerate the parser).
- `libsumo` (in-process, fast) works on Linux **and macOS arm64** (tested with 1.29.0); config flag
  `use_libsumo`. The SUMO GUI cannot run under libsumo, so `--gui` falls back to `traci`.
- `SUMO_HOME` must point at the `sumo` package folder (README shows how).
- Grammar `grammar/TriggerPolicy.g4`, generated with the Python3 target into `signalmind/dsl/generated/`
  (`-visitor -no-listener`), and **committed**.
- `mypy --strict signalmind` and `ruff check signalmind tests` must pass. Both exclude `vendor/` and the
  ANTLR output in `signalmind/dsl/generated/` (generated code is not ours to type-check).
- **Never run with `python -O`** (it strips `assert`, which disables `_check_rep`).
- Run: `python -m signalmind policies/city.tp [--seconds N] [--seed S] [--controller fixed|maxpressure|mplight] [--gui]`.
- API docs: `pdoc signalmind -o docs/api` (our Javadoc equivalent).

## 3. Package layout

```
signalmind/
├── __main__.py   makes `python -m signalmind` work; delegates to app/__main__.py
├── model/        frozen dataclasses: TelemetryRecord, TrafficEvent, LogEntry, EventLog, Command types, Route
├── adt/          CityGrid, IntersectionState (AF / RI / _check_rep)
├── routing/      road_graph.py (from SUMO net), emv_router.py (recursive search + Dijkstra reference)
├── dsl/          generated/ + ast.py + ast_builder.py (visitor) + policy_loader.py
├── engine/       TriggerEngine
├── agents/       Agent protocol, PressureAgent, MplightPolicy (adapter to vendored model), EmvAgent
├── sim/          SumoSimulation (owns the SUMO connection; the only thread that talks to SUMO), scenario config
├── runtime/      EventBus, CommandBus, TriggerDispatcher, SharedEventLog
└── app/          __main__ (CLI + dashboard)
vendor/resco/     copied RESCO files (unmodified) + LICENSE + README.md (what, from where, which commit)
scripts/          train_mplight.py, evaluate.py
config/           city.yaml (network files, hospitals, ambulance spawn points, thresholds)
models/mplight/   trained model (~33 KB: committed directly, no git-lfs)
grammar/  policies/  tests/  docs/
```

## 4. Specifications: the docstring contract (our Javadoc)

Every public function, method and class in `signalmind/` has full type hints and a docstring in this shape:

```python
def apply_command(self, node_id: str, command: Command, agent: str) -> bool:
    """Apply a control command to one intersection.

    Requires: node_id is a signal of this grid; command and agent are not None.
    Effects:  if the node is held for an ambulance and command is not that vehicle's
              Preempt/Release, the grid is unchanged and returns False; otherwise the
              node's state reflects the command, the command is queued for the
              simulator, and returns True.

    Args:
        node_id: the intersection to change.
        command: the command to apply.
        agent: name of the issuing agent, for the log.
    Returns:
        True if the command took effect.
    Raises:
        KeyError: if node_id is not a signal of this grid.
    """
```

Specs are declarative. Vendored code keeps its own style and is excluded from these rules; our adapters around
it follow them.

## 5. Modules and what each one must show

### model/ (Phase 1: immutability, defensive copying, command hierarchy)
- `@dataclass(frozen=True, slots=True)` everywhere.
- `TelemetryRecord`: `signal_id`, `sim_time: float`, `current_phase: int`, `pressure_by_direction:
  tuple[int, ...]`, `queue_by_direction: tuple[int, ...]`, `wait_by_direction: tuple[float, ...]`,
  `mplight_obs: tuple[float, ...]` (the exact observation vector the trained model expects).
  `__post_init__` copies any sequence argument into a tuple (defensive copying) and validates.
  `total_pressure() -> int`. The three per-direction tuples have exactly 4 entries in `Direction` order
  (`NORTH, EAST, SOUTH, WEST`; `Direction` enum, used by the DSL's `queue(NORTH)`), with accessors
  `queue(d)`, `wait(d)`, `pressure(d)`.
- `TrafficEvent`: `type` (`EventType`: TRAFFIC_UPDATE, EMERGENCY_DISPATCH, ROAD_INCIDENT), `signal_id`, `sim_time`,
  `telemetry`, `severity` (`0..MAX_SEVERITY`, 5), `vehicle_id`, `origin_edge`, `target_hospital`. Built with
  factories `traffic_update(telemetry)`, `emergency_dispatch(...)`, `road_incident(...)`; each type's required
  fields are part of the rep invariant.
- **Command hierarchy:** `SetPhase(phase_index, min_seconds)`, `Preempt(phase_index, vehicle_id)`,
  `ReleasePreemption(vehicle_id)`, `Reroute(vehicle_id, edges: tuple[str, ...])`, `Alert(message)`;
  `Command = SetPhase | Preempt | ReleasePreemption | Reroute | Alert`. Validate in `__post_init__`; dispatch with `match`
  (`describe_command` ends in `assert_never`, so mypy flags a forgotten type). Commands say *what*; the envelope
  `IssuedCommand(command, issued_by, signal_id)` says *who* and *where* (signal_id required exactly for
  SetPhase/Preempt/ReleasePreemption, see `targets_signal`) and is what travels on the CommandBus.
- `LogEntry(sim_time, source, message, signal_id)`, `EventLog` (`entries: tuple[...]`, `with_entry` returns a new
  log), `Route` (`nodes`, `edges`, `seconds`; a simple path with `len(edges) == len(nodes) - 1`).

### adt/ (Phase 2: ADTs, AF, RI, _check_rep, no rep exposure)
- `IntersectionState`: `_phase: int`, `_num_phases: int`, `_mode` (NORMAL/PREEMPTED), `_held_by: str | None`,
  `_since: float`. RI: `0 <= phase < num_phases`; PREEMPTED ⇔ `held_by is not None`; `since >= 0`.
  AF: one SUMO traffic light showing phase `phase` since `since`, held for vehicle `held_by` if PREEMPTED.
- `CityGrid` (**the shared repository** between agents and the simulator): `_states`, `_graph` (immutable
  `RoadGraph` built once from the SUMO `.net.xml`), `_hospitals: frozenset`, `_last_telemetry`, `_lock: RLock`,
  `_commands: CommandBus`.
  - RI: every state key is a signal in the graph; hospitals ⊆ graph nodes; each telemetry's signal is known.
  - AF: the city as the controller believes it to be: each signal's phase and hold status plus the latest
    measurements, over a fixed road network.
  - `apply_command` validates against invariants, updates state and **puts the command on the CommandBus**
    for the simulator thread. Getters return frozen snapshots only. Every public method holds `_lock`.
- Both ADTs: `_check_rep()` with one `assert` per RI clause, called at the start and end of every public method.
- As built (branch 4): `IntersectionState` mutators are `set_phase(phase, now)`, `preempt(phase, vehicle_id, now)` and
  `release(vehicle_id, now)` (they return False instead of changing a held signal), plus `snapshot()` returning a frozen
  `IntersectionSnapshot`. `CityGrid.apply_command` takes only signal commands; `send(command, agent)` queues
  Reroute/Alert. State changes are stamped with the grid clock (`now`, the latest telemetry time). Other helpers:
  `is_held`, `held_by(vehicle)` (for EmvAgent's `finally`), `states()`, `latest_telemetry()`. `RoadGraph`
  (`routing/road_graph.py`, `RoadGraph.from_net_xml`) and `CommandBus` (`runtime/buses.py`) were added in this branch
  because CityGrid needs them.

### sim/ (thread confinement)
- `SumoSimulation` owns the traci/libsumo connection and **all SUMO calls happen on its thread** (traci is not
  thread-safe: this is our thread-confinement argument). The vendored RESCO `Signal` objects also call SUMO,
  but only through the connection `sim/` hands them and only from the simulator thread, so say "only the
  simulator thread talks to SUMO", not "only our module calls traci". Runs in its own thread. Each control step (5 s, as in
  RESCO): drain the CommandBus and apply commands (`setPhase`, `vehicle.setRoute`), advance SUMO, read lanes,
  build `TelemetryRecord`s using the **vendored RESCO signal wrapper and `mplight` state function** (so inputs
  match training exactly), publish `TRAFFIC_UPDATE` events, and publish `EMERGENCY_DISPATCH` when an ambulance
  (vClass `emergency`) is inserted per `config/city.yaml`.
- Signals not currently driven by an agent keep running their own SUMO program (`--controller fixed`) or
  RESCO's max-pressure rule (`--controller maxpressure`) — the baselines for `docs/RESULTS.md`.
- As built (branch 5): every signal is driven through RESCO's `Signal.switch_phase` (so yellow is inserted and
  `current_phase` stays correct); "fixed" is our `FixedTimeController` (10 s per green phase, like grid4x4's own
  program) and "maxpressure" our `MaxPressureController` on the MPLight observation. Each step a signal shows: its
  Preempt phase (until ReleasePreemption), else an unexpired SetPhase (held `min_seconds`, then back to the
  baseline), else the baseline's choice. The CityGrid's phase is the phase agents commanded; actual phases are in
  telemetry. Ambulances from `config/city.yaml` are inserted with vClass `emergency` on SUMO's fastest route to the
  nearest hospital; EMERGENCY_DISPATCH is published when they depart. `config/city.yaml` paths are relative to its
  folder; it uses held-out demand file 5 and seed 42. Still to add for the EmvAgent (branch 10): per-step ambulance
  positions and live edge travel times published from the simulator thread.

### routing/ (Phase 1: recursive search with a termination proof)
- `RoadGraph` (frozen): nodes = junctions, edges = SUMO edges with lengths and current travel-time estimates.
- `find_route(graph, travel_times, start, target) -> Route | None`: **recursive depth-first branch-and-bound**
  (`_search(current, target, visited, path, cost, best)`), base cases: target reached; cost ≥ best → prune.
  Termination: each call adds a node to `visited` ⊆ V (finite) → depth ≤ |V| (≤ 16 junctions + boundary nodes).
- `dijkstra_route(...)`: the paper's algorithm family, kept as a **reference implementation**; a test checks
  both return routes of equal cost on many random graphs (shows the recursive version is correct).

### dsl/ and engine/ (Phase 2/3)
- Grammar in section 7. AST = frozen dataclasses; `AstBuilder` visitor; `CollectingErrorListener`;
  `load_policy(source) -> LoadResult(program, errors)` never raises on bad syntax; semantic checks (unknown
  agent/argument, unknown signal in `at`, negative cooldown, duplicate name).
- As built (branch 7): `load_policy(source, signals=, hospitals=)` / `load_policy_file(path, ...)` return
  `LoadResult(program, errors)` (exactly one of them set; `PolicyError(line, column, message)`). Semantic checks:
  unique names; `pressure_agent` only on `traffic_update`, `emv_agent` only on `emergency_dispatch`; arguments
  `min_green` (number >= 0, default 10) and `target` (`nearest_hospital` or a hospital); `queue`/`wait`/`pressure`
  only in traffic_update conditions, `severity` only in emergency/incident ones; `at <signal>` must be known and is
  not allowed on emergency_dispatch. A negative cooldown is a *syntax* error (no minus sign in the grammar).
- `TriggerEngine.match(event) -> tuple[Trigger, ...]` (each Trigger carries its AgentCall, name and cooldown),
  pure and stateless. Hot reload: `EngineRef.reload(path)` swaps the engine reference under a lock, only if the new
  policy loads without errors.

### agents/
- `Agent` protocol: `run(ctx) -> AgentResult`. One call = wake, act, return.
- **`MplightPolicy`** (adapter, ours): loads the trained model from `models/mplight/` through the vendored
  RESCO classes in evaluation mode (no exploration, no learning) and exposes
  `best_phase(obs: tuple[float, ...]) -> int`. Inference is guarded by a lock (one shared network for all
  signals = MPLight's parameter sharing). If the model file is missing, raise a clear error telling the user to
  run `scripts/train_mplight.py`.
- **`PressureAgent`**: on wake, reads the event's telemetry, asks `MplightPolicy.best_phase(telemetry.mplight_obs)`,
  issues `SetPhase(phase, min_seconds)` (min from the DSL argument), logs the Q-value decision, exits. Skips held signals.
- As built (`feature/finish`): `AgentContext(event, call, grid, log, stop)`/`AgentResult`; `MplightBaseline` runs the
  model for every signal (`--controller mplight`). The simulator publishes a `NetworkSnapshot` (ambulance roads, live
  travel times, final `ended=True`) to `CityGrid.update_network`; the EmvAgent waits with `grid.wait_for_network`,
  gets the phase for a turn from `RoadGraph.phase_for` (built from the net's tl connections), and moves an existing
  hold to the new turn's phase after a re-route.
- **`EmvAgent`** (EMVLight routing): from the ambulance's current edge, loop until it reaches the hospital:
  read live travel times from the latest telemetry snapshot → `find_route` → if the route changed, issue
  `Reroute` → `Preempt` the next signal on the route with the phase that serves the ambulance's approach →
  wait until the ambulance passes that junction → `ReleasePreemption` → repeat. All pre-emptions are released
  in `try/finally`. Log trip time and number of re-routes.

### runtime/ (Phase 3: concurrency, both models)
- **Message passing:** `EventBus` (`queue.Queue[TrafficEvent]`, simulator → dispatcher) and `CommandBus`
  (`queue.Queue[Command]`, agents/grid → simulator).
- `TriggerDispatcher` (thread): take event → update grid telemetry → `engine.match` → cooldown check → submit
  agents to a `ThreadPoolExecutor`.
- **Shared memory:** `CityGrid` (lock), `SharedEventLog` (list under a lock, immutable snapshots),
  `MplightPolicy` (lock around inference), counters (int + lock).
- **Thread confinement:** traci only in the simulator thread.
- Cooldowns: check-and-set in one critical section.
- Shutdown: `threading.Event`, sentinel event, `executor.shutdown(wait=True)`, then close SUMO.
- As built: `TriggerDispatcher(events, grid, engine_ref, agents, log, stop=, on_event=)`; cooldown key = (trigger name,
  signal or vehicle), in simulation seconds; `SignalMindSystem` (app/system.py) wires everything for the CLI and
  `scripts/evaluate.py`.
- `docs/THREAD_SAFETY.md`: every shared object, who touches it, why it's safe. **Race proofs:**
  (1) unlocked counter loses updates under 8 threads (`sys.setswitchinterval(1e-6)` in the test) — the GIL does
  not make `+=` atomic; locked counter never does. (2) separate check-then-set cooldown fires twice for 100
  simultaneous events; one critical section fires once. (3) PressureAgent and EmvAgent on one signal: hold check
  and change under one lock, so the ambulance always wins.

### scripts/
- `train_mplight.py`: runs the vendored RESCO trainer on grid4x4 with MPLight, `save_model=True`, demand files
  1–4, a configurable number of episodes (default 100, RESCO's own default; an episode takes a few seconds
  with libsumo), writes to `models/mplight/`. Print the expected run time per episode after the first one.
- `evaluate.py`: three controllers (`fixed`, `maxpressure`, `mplight`), report average delay, queue and trip
  time; plus ambulance trip time with and without EmvAgent. Writes `docs/RESULTS.md`. **Fairness rule:** every
  controller runs with the **same fixed SUMO seed** (`--seed`) on the **held-out demand file
  `grid4x4_5.rou.xml`**, which is never used in training.
- Known limitation, to state in `RESULTS.md`: training itself is not reproducible (RESCO ignores its `seed`
  option and starts SUMO with `--random`), so two training runs give slightly different models.

## 6. Tests (write them FIRST, before each module)

Each test module's docstring says **Blackbox** or **Whitebox** and lists partitions and boundaries. Unit tests
never start SUMO (use a `FakeSimulation`); tests that need SUMO are marked `@pytest.mark.sumo` and skipped when
SUMO isn't installed.

- `test_telemetry_record.py`: tuple copying of list inputs; frozen fields; negative/empty validation.
- `test_intersection_state.py`: phase −1, 0, last, last+1; hold then release; release by wrong vehicle.
- `test_city_grid.py` (whitebox): snapshots can't change the grid; held signal rejects SetPhase; accepted
  commands appear on the CommandBus, rejected ones don't.
- `test_emv_router.py`: start == target; unreachable; cycles terminate; **recursive == Dijkstra cost on 200
  random graphs (seeded)**; congestion changes the route.
- `test_policy_loader.py`, `test_trigger_engine.py`: as before (missing operand/`;`, unknown agent/signal, empty
  file, broken-then-valid; threshold `>` vs `>=`; precedence; several matches).
- `test_mplight_policy.py`: loads a tiny model saved by a test fixture; `best_phase` returns a valid index;
  missing model → clear error.
- `test_pressure_agent.py`, `test_emv_agent.py` (fake simulation): held signal skipped; every pre-emption
  released even on interrupt; reroute issued when the route changes.
- `test_concurrency.py` (whitebox): the three race proofs.
- `test_sumo_integration.py` (`@pytest.mark.sumo`): 300 simulated seconds run without errors; an ambulance
  reaches the hospital.

## 7. Grammar (`grammar/TriggerPolicy.g4`)

Not yet compiled: generate first and fix anything ANTLR reports.

```antlr
grammar TriggerPolicy;

program   : trigger* EOF ;
trigger   : TRIGGER STRING ON eventType scope? (WHEN condition)? (COOLDOWN INT)? RUN agentCall SEMI ;
eventType : TRAFFIC_UPDATE | EMERGENCY_DISPATCH | ROAD_INCIDENT ;
scope     : AT (ANY | ID) ;

condition : NOT condition                          # notCond
          | condition AND condition                # andCond
          | condition OR condition                 # orCond
          | LPAREN condition RPAREN                # parenCond
          | expr compOp expr                       # compareCond
          ;

expr      : QUEUE LPAREN DIRECTION RPAREN          # queueExpr
          | WAIT LPAREN DIRECTION RPAREN           # waitExpr
          | PRESSURE                               # pressureExpr
          | SEVERITY                               # severityExpr
          | number                                 # numExpr
          ;
number    : INT | DECIMAL ;
compOp    : GT | GE | LT | LE | EQ | NEQ ;

agentCall : agentName LPAREN (arg (COMMA arg)*)? RPAREN ;
agentName : PRESSURE_AGENT | EMV_AGENT ;
arg       : ID COLON value ;
value     : number | ID | STRING ;

TRIGGER : 'trigger' ; ON : 'on' ; AT : 'at' ; ANY : 'any' ; WHEN : 'when' ;
COOLDOWN : 'cooldown' ; RUN : 'run' ;
AND : 'and' ; OR : 'or' ; NOT : 'not' ;
TRAFFIC_UPDATE : 'traffic_update' ; EMERGENCY_DISPATCH : 'emergency_dispatch' ; ROAD_INCIDENT : 'road_incident' ;
QUEUE : 'queue' ; WAIT : 'wait' ; PRESSURE : 'pressure' ; SEVERITY : 'severity' ;
PRESSURE_AGENT : 'pressure_agent' ; EMV_AGENT : 'emv_agent' ;
DIRECTION : 'NORTH' | 'SOUTH' | 'EAST' | 'WEST' ;
GE : '>=' ; LE : '<=' ; EQ : '==' ; NEQ : '!=' ; GT : '>' ; LT : '<' ;
LPAREN : '(' ; RPAREN : ')' ; COMMA : ',' ; SEMI : ';' ; COLON : ':' ;
DECIMAL : [0-9]+ '.' [0-9]+ ;
INT     : [0-9]+ ;
STRING  : '"' (~["\\\r\n])* '"' ;
ID      : [A-Za-z_][A-Za-z_0-9]* ;
LINE_COMMENT : '#' ~[\r\n]* -> skip ;
WS : [ \t\r\n]+ -> skip ;
```

Sample `policies/city.tp`:

```
# Congestion anywhere wakes the MPLight agent
trigger "congestion" on traffic_update at any
  when pressure > 4        # grid4x4: median -2, 99th percentile 5 (12 never fires)
  cooldown 2
  run pressure_agent(min_green: 10);

# Serious emergencies wake the EMVLight routing agent
trigger "ambulance" on emergency_dispatch at any
  when severity >= 2
  run emv_agent(target: nearest_hospital);
```

Plus `policies/broken.tp` (missing operand, missing `;`, unknown agent, then a valid trigger).

## 8. Documentation (in `docs/`)

- `PAPERS.md`: both papers, full citations; a table **"from the paper / copied from RESCO / written by us /
  left out and why"** for each agent; RESCO credited with link, commit and licence.
- `RESULTS.md` (from `scripts/evaluate.py`): fixed vs max-pressure vs MPLight; ambulance trip time with and
  without EmvAgent. One sentence of interpretation each. Includes a "Known limitations" section
  (non-reproducible training; evaluation on the held-out demand file only).
- `UML.md`, `CONCEPT_MAPPING.md` (include docstrings + type hints + pdoc as the Javadoc equivalent, and thread
  confinement of traci), `BUG_LOG.md` (≥ 2 real bugs), `THREAD_SAFETY.md`, `api/` (pdoc), `README.md`
  (install SUMO, set SUMO_HOME, train, run, test).

## 9. Git workflow (graded)

- Repo: private, on `zeeshanhxider`. Branch protection on private repos needs a paid plan, so `main` is
  protected **by convention**: nobody pushes to `main` directly; `feature/*` and `bugfix/*` branches;
  `type(scope): summary` commits; tests committed before code where possible; every change reaches `main`
  through a PR.
- **No human reviews.** For each branch Claude Code: writes tests first; implements; runs ruff,
  `mypy --strict` and pytest locally; opens the PR with `.github/pull_request_template.md` filled in; runs
  `/code-review` on the PR and posts its findings as one PR comment titled **"Automated review (Claude Code)"**;
  fixes every real finding (noting the fixing commit); then merges the PR itself with a **merge commit**,
  deletes the branch and starts the next one. No CI server: the three checks run locally before every commit.

Branch order (do 2 first: it's the riskiest):
1. `feature/project-skeleton` (pyproject, layout, LICENSE GPL-3.0, local checks: pytest/mypy/ruff)
2. `feature/vendor-resco` (copy files unmodified + hash manifest test, `vendor/resco/README.md`; prove
   `scripts/train_mplight.py` runs one short episode and saves a model; prove RESCO's FRAP model and `mplight`
   state import in-process without side effects on our repo, or else fall back to our own loader that rebuilds
   FRAP from `mplight.pt` + `meta.json`) ← **spike: if this fails, stop and tell the team**
3. `feature/model-immutables`
4. `feature/adt-citygrid`
5. `feature/sumo-simulation` (thread-confined traci wrapper, telemetry, CommandBus)
6. `feature/emv-router` (recursive + Dijkstra reference)
7. `feature/dsl-grammar`
8. `feature/trigger-engine`
9. `feature/pressure-agent` (MplightPolicy adapter + agent)
10. `feature/emv-agent`
11. `feature/runtime-concurrency` (dispatcher, cooldowns, hot reload, main, dashboard)
12. `feature/evaluation` (training run, evaluate.py, RESULTS.md)
13. `bugfix/*`
14. `feature/docs`
15. *(stretch)* `feature/emvlight-rl`

## 10. Coding conventions for Claude Code

- Every public function/method/class in `signalmind/`: docstring in the section 4 shape + type hints.
- Every ADT public method starts and ends with `self._check_rep()`.
- Never return a mutable internal field: tuples, `frozenset`, `MappingProxyType` over a copy, frozen dataclasses.
- Only the simulator thread (`sim/`) talks to SUMO. Only `agents/mplight_policy.py` touches vendored RESCO model
  classes; only `sim/` touches vendored RESCO signal/state code.
- Never edit vendored files (a hash-manifest test enforces it). Workarounds for upstream quirks go in our
  code or in arguments, and are documented in `vendor/resco/README.md`.
- After each feature: `pytest`, `mypy --strict signalmind`, `ruff check` pass before committing.