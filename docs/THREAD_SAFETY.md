# Thread safety

SignalMind runs these threads:

| Thread | Created by | Does |
|---|---|---|
| main | `python -m signalmind` | parses arguments, hot-reloads the policy, prints the dashboard |
| `sumo-simulation` | `SumoSimulation` | owns SUMO: applies commands, steps, observes, publishes events and network snapshots |
| `trigger-dispatcher` | `TriggerDispatcher` | takes events, updates telemetry, matches triggers, checks cooldowns, submits agents |
| `agent_*` (pool, 8) | `ThreadPoolExecutor` in the dispatcher | runs `PressureAgent.run` / `EmvAgent.run`, one firing each |

Both concurrency models are used. **Message passing**: events flow simulator → dispatcher on
the `EventBus`, and commands flow agents → simulator on the `CommandBus`. **Shared memory**:
`CityGrid`, `SharedEventLog`, `MplightPolicy`, `EngineRef`, the cooldown tracker and the
counters, each with its own lock.

## Every shared object

| Object | Who touches it | Why it is safe |
|---|---|---|
| SUMO connection (traci/libsumo) and RESCO `Signal` objects | simulator thread only | **Thread confinement**: opened, used and closed inside `SumoSimulation.run()`. No other thread holds a reference. `sumo_thread_ids` records every thread that called SUMO, and `test_sumo_integration` asserts it is exactly the simulator thread. |
| `EventBus` | simulator (put, close), dispatcher (get) | `queue.Queue` locks internally. `put` and `close` share `_lock`, so "closed? then put" is atomic and nothing can follow the close sentinel. It carries only immutable `TrafficEvent`s. |
| `CommandBus` | agents through `CityGrid` (put), simulator (drain) | `queue.Queue`. It carries only immutable `IssuedCommand`s. |
| `CityGrid` | dispatcher (telemetry), agents (commands, reads), simulator callback (network snapshots), main (dashboard) | An `RLock` is held for the whole body of every public method (monitor pattern). In `apply_command`, the hold check, the state change and the CommandBus put happen in **one** critical section, so the ambulance always wins and the bus order equals the order of state changes. Getters return frozen snapshots or read-only copies (no rep exposure). `wait_for_network` uses a `Condition` on the same lock. |
| `IntersectionState` | only inside `CityGrid` | It is not thread-safe itself, but it is only reachable through the grid's lock. |
| `RoadGraph`, `TelemetryRecord`, `TrafficEvent`, commands, AST, `Program`, `NetworkSnapshot` | everyone | **Immutable**: frozen dataclasses with tuples / `MappingProxyType` over private copies. Nothing can change, so no lock is needed. |
| `TriggerEngine` | dispatcher | It holds only the immutable `Program`, so `match` is a pure function. |
| `EngineRef` | dispatcher (`get`), main (`reload`) | A lock guards the reference. Parsing happens outside the lock, and the swap happens only if the new policy is valid. Readers use the engine they got without the lock (safe: it is immutable). |
| `CooldownTracker` | dispatcher | `try_acquire` checks and records in one critical section (race proof 2). |
| `LockedCounter`s | dispatcher, agent pool callbacks, main | The read-modify-write runs under a lock (race proof 1). |
| `SharedEventLog` | every agent, simulator (alerts), dispatcher, main | A list under a lock. Readers only get copies (`snapshot()` → immutable `EventLog`, `tail()` → tuple). |
| `MplightPolicy` | `PressureAgent` runs (many at once), `MplightBaseline` (simulator thread) | One shared network (MPLight's parameter sharing), with every forward pass under `_lock`. torch modules are not documented as thread-safe for concurrent calls. |
| `resco_bridge` module state | whoever calls `load_resco` first | A module lock makes the import happen once. The SUMO binding is fixed by the first call, and a conflicting later call raises. |

## Race proofs (`tests/test_concurrency.py`)

1. **Lost updates.** 8 threads × 2000 increments with `sys.setswitchinterval(1e-6)`. An unlocked
   read-modify-write counter ends below 16000, while `LockedCounter` always ends at exactly 16000.
   Honesty note: in CPython 3.12 a bare `self.n += 1` almost never interleaves, because the
   interpreter only checks for a thread switch at certain instructions (calls, backward jumps).
   But that is an implementation detail, not a guarantee (and it is false on free-threaded
   builds). The test therefore makes the read → write window explicit, with a `time.sleep(0)`
   between the read and the write, to show the race reliably. The lesson is unchanged: the GIL
   does not make `+=` atomic.
2. **Check-then-set cooldown.** For 100 simultaneous events, a separate "may it fire?" check
   followed by "record that it fired" lets every thread fire. A barrier between the two steps
   forces that interleaving, so the test is deterministic. `CooldownTracker.try_acquire` does
   both steps in one critical section and fires exactly once.
3. **Ambulance vs MPLight on one signal.** 3 threads issue `SetPhase` while 1 thread issues
   `Preempt`, over 30 trials. Because `CityGrid.apply_command` performs the hold check and the
   change under one lock, no `SetPhase` is accepted after the `Preempt`, and the signal always
   ends on the ambulance's phase.

## Shutdown order

1. The simulation reaches its end time, or `stop` is set (Ctrl-C).
2. The simulator closes SUMO, publishes a final `NetworkSnapshot(ended=True)` (waking any
   `EmvAgent` blocked in `wait_for_network`) and closes the `EventBus`.
3. The dispatcher drains the remaining events, sees the bus closed, sets `stop` (agents check
   it), and calls `executor.shutdown(wait=True)`.
4. Every `EmvAgent` releases its pre-emptions in `finally`, so `held at end: none`.
