# SignalMind — Event-Triggered Traffic Agents (SE-314 Semester Project)

> Put this file at the root of the repo as `CLAUDE.md`. Claude Code reads it automatically.
> Domain: **Smart Cities & Transport — adaptive traffic signals + emergency vehicle passage.**
> Language: **Python 3.11+**. Simulator: **SUMO**. Licence: **GPL-3.0** (because we vendor GPL-3.0 code).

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
  copied from `github.com/Pi-Star-Lab/RESCO` at commit `f1ed9a1` into `vendor/resco/`, **unmodified except for
  import paths**, with RESCO's `LICENSE` and a `vendor/resco/README.md` listing every file and change.
- **Trained by us with their code:** `scripts/train_mplight.py` calls RESCO's own training runner on grid4x4
  and saves the model to `models/mplight/`. Training happens offline, before the demo.
- **Written by us:** everything graded — the simulator wrapper, events, trigger DSL, ADTs and invariants, the
  agents (the PressureAgent *uses* the trained network through an adapter), EMVLight routing and pre-emption,
  concurrency, tests and docs.
- **Left out of EMVLight for now (stretch goal):** its decentralized RL signal agents. Optional branch
  `feature/emvlight-rl` reuses the vendored DQN machinery with EMVLight's agent types and reward, if time allows.

## 2. Tech stack (keep it exactly this)

- Python 3.11+, package `signalmind`, `pyproject.toml` (`pip install -e ".[dev]"`).
- Runtime deps: `eclipse-sumo`, `traci`, `libsumo` (Linux; on Windows/macOS use `traci` — config flag
  `use_libsumo`), `torch`, `pfrl`, `gymnasium`, `numpy<2`, `antlr4-python3-runtime==4.13.2`, plus whatever the
  vendored RESCO files import (pin versions in `pyproject.toml`). Dev deps: `pytest`, `mypy`, `ruff`, `pdoc`,
  `antlr4-tools` (Java needed only to regenerate the parser).
- `SUMO_HOME` must point at the `sumo` package folder (README shows how).
- Grammar `grammar/TriggerPolicy.g4`, generated with the Python3 target into `signalmind/dsl/generated/`
  (`-visitor -no-listener`), and **committed**.
- `mypy --strict signalmind` (vendor excluded) and `ruff check signalmind tests` must pass.
- **Never run with `python -O`** (it strips `assert`, which disables `_check_rep`).
- Run: `python -m signalmind policies/city.tp [--seconds N] [--seed S] [--controller fixed|maxpressure|mplight] [--gui]`.
- API docs: `pdoc signalmind -o docs/api` (our Javadoc equivalent).

## 3. Package layout

```
signalmind/
├── model/        frozen dataclasses: TelemetryRecord, TrafficEvent, LogEntry, EventLog, Command types, Route
├── adt/          CityGrid, IntersectionState (AF / RI / _check_rep)
├── routing/      road_graph.py (from SUMO net), emv_router.py (recursive search + Dijkstra reference)
├── dsl/          generated/ + ast.py + ast_builder.py (visitor) + policy_loader.py
├── engine/       TriggerEngine
├── agents/       Agent protocol, PressureAgent, MplightPolicy (adapter to vendored model), EmvAgent
├── sim/          SumoSimulation (the ONLY module that calls traci), scenario config
├── runtime/      EventBus, CommandBus, TriggerDispatcher, SharedEventLog
└── app/          __main__ (CLI + dashboard)
vendor/resco/     copied RESCO files + LICENSE + README.md (what, from where, which commit, what changed)
scripts/          train_mplight.py, evaluate.py
config/           city.yaml (network files, hospitals, ambulance spawn points, thresholds)
models/mplight/   trained model (git-lfs or a release asset if large)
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
  `total_pressure() -> int`.
- `TrafficEvent`: `type` (TRAFFIC_UPDATE, EMERGENCY_DISPATCH, ROAD_INCIDENT), `signal_id`, `sim_time`,
  `telemetry`, `severity`, `vehicle_id`, `origin_edge`, `target_hospital`.
- **Command hierarchy:** `SetPhase(phase_index, min_seconds)`, `Preempt(phase_index, vehicle_id)`,
  `ReleasePreemption(vehicle_id)`, `Reroute(vehicle_id, edges: tuple[str, ...])`, `Alert(message)`;
  `Command = SetPhase | Preempt | ReleasePreemption | Reroute | Alert`. Validate in `__post_init__`; dispatch with `match`.
- `LogEntry`, `EventLog` (`entries: tuple[...]`, `with_entry` returns a new log), `Route` (`nodes`, `edges`, `seconds`).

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

### sim/ (thread confinement)
- `SumoSimulation` owns the traci/libsumo connection and **is the only code that calls traci** (traci is not
  thread-safe: this is our thread-confinement argument). Runs in its own thread. Each control step (5 s, as in
  RESCO): drain the CommandBus and apply commands (`setPhase`, `vehicle.setRoute`), advance SUMO, read lanes,
  build `TelemetryRecord`s using the **vendored RESCO signal wrapper and `mplight` state function** (so inputs
  match training exactly), publish `TRAFFIC_UPDATE` events, and publish `EMERGENCY_DISPATCH` when an ambulance
  (vClass `emergency`) is inserted per `config/city.yaml`.
- Signals not currently driven by an agent keep running their own SUMO program (`--controller fixed`) or
  RESCO's max-pressure rule (`--controller maxpressure`) — the baselines for `docs/RESULTS.md`.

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
- `TriggerEngine.match(event) -> tuple[AgentCall, ...]`, pure and stateless. Hot reload swaps the engine
  reference under a lock.

### agents/
- `Agent` protocol: `run(ctx) -> AgentResult`. One call = wake, act, return.
- **`MplightPolicy`** (adapter, ours): loads the trained model from `models/mplight/` through the vendored
  RESCO classes in evaluation mode (no exploration, no learning) and exposes
  `best_phase(obs: tuple[float, ...]) -> int`. Inference is guarded by a lock (one shared network for all
  signals = MPLight's parameter sharing). If the model file is missing, raise a clear error telling the user to
  run `scripts/train_mplight.py`.
- **`PressureAgent`**: on wake, reads the event's telemetry, asks `MplightPolicy.best_phase(telemetry.mplight_obs)`,
  issues `SetPhase(phase, min_seconds)` (min from the DSL argument), logs the Q-value decision, exits. Skips held signals.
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
- `docs/THREAD_SAFETY.md`: every shared object, who touches it, why it's safe. **Race proofs:**
  (1) unlocked counter loses updates under 8 threads (`sys.setswitchinterval(1e-6)` in the test) — the GIL does
  not make `+=` atomic; locked counter never does. (2) separate check-then-set cooldown fires twice for 100
  simultaneous events; one critical section fires once. (3) PressureAgent and EmvAgent on one signal: hold check
  and change under one lock, so the ambulance always wins.

### scripts/
- `train_mplight.py`: runs the vendored RESCO trainer on grid4x4 with MPLight, `save_model=True`, a
  configurable number of episodes (default 30; RESCO's own default is 100), writes to `models/mplight/`. Print
  the expected run time per episode after the first one.
- `evaluate.py`: same seed and demand, three controllers (`fixed`, `maxpressure`, `mplight`), report average
  delay, queue and trip time; plus ambulance trip time with and without EmvAgent. Writes `docs/RESULTS.md`.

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
  when pressure > 12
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
  without EmvAgent. One sentence of interpretation each.
- `UML.md`, `CONCEPT_MAPPING.md` (include docstrings + type hints + pdoc as the Javadoc equivalent, and thread
  confinement of traci), `BUG_LOG.md` (≥ 2 real bugs), `THREAD_SAFETY.md`, `api/` (pdoc), `README.md`
  (install SUMO, set SUMO_HOME, train, run, test).

## 9. Git workflow (graded)

- `main` protected; `feature/*` and `bugfix/*` branches; `type(scope): summary` commits; tests committed before
  code where possible; every merge via a PR reviewed by a **teammate**. Claude Code never approves or merges its
  own PRs.

Branch order (do 2 first: it's the riskiest):
1. `feature/project-skeleton` (pyproject, layout, LICENSE GPL-3.0, CI with pytest/mypy/ruff)
2. `feature/vendor-resco` (copy files, fix imports, `vendor/resco/README.md`; prove `scripts/train_mplight.py`
   runs one short episode and saves a model) ← **spike: if this fails, stop and tell the team**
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
- Only `sim/` touches traci. Only `agents/mplight_policy.py` touches vendored RESCO model classes; only
  `sim/` touches vendored RESCO signal/state code.
- Never edit vendored files beyond import paths; record any change in `vendor/resco/README.md`.
- After each feature: `pytest`, `mypy --strict signalmind`, `ruff check` pass before committing.