# UML

## Class diagram (main types)

```mermaid
classDiagram
    direction LR
    class SumoSimulation {
        <<Thread>>
        -holds: dict
        -preempted: dict
        +run()
        +sumo_thread_ids: set
        +error
    }
    class TriggerDispatcher {
        <<Thread>>
        +run()
        +events_seen: LockedCounter
        +agents_started: LockedCounter
    }
    class EventBus { +put(TrafficEvent) +get(timeout) +close() +is_closed }
    class CommandBus { +put(IssuedCommand) +get(timeout) +drain() }
    class CityGrid {
        -states: dict~str, IntersectionState~
        -graph: RoadGraph
        -lock: RLock
        +apply_command(node, Command, agent) bool
        +send(Reroute|Alert, agent)
        +update_telemetry(TelemetryRecord)
        +update_network(NetworkSnapshot)
        +wait_for_network(after, timeout)
        +state(node) IntersectionSnapshot
    }
    class IntersectionState {
        -phase -num_phases -mode -held_by -since
        +set_phase(p, now) bool
        +preempt(p, vehicle, now) bool
        +release(vehicle, now) bool
        -_check_rep()
    }
    class RoadGraph { <<frozen>> +nodes +edges +signals +movements +phase_for() }
    class EngineRef { +get() TriggerEngine +reload(path) LoadResult }
    class TriggerEngine { +match(TrafficEvent) tuple~Trigger~ }
    class Program { <<frozen>> +triggers }
    class Agent { <<Protocol>> +name +run(AgentContext) AgentResult }
    class PressureAgent
    class EmvAgent
    class MplightPolicy { +q_values(obs) +best_phase(obs, n) }
    class SharedEventLog { +append(LogEntry) +snapshot() EventLog }
    class Command { <<union>> SetPhase | Preempt | ReleasePreemption | Reroute | Alert }

    SumoSimulation --> EventBus : publishes TrafficEvent
    SumoSimulation --> CommandBus : drains IssuedCommand
    SumoSimulation ..> CityGrid : on_network(NetworkSnapshot)
    TriggerDispatcher --> EventBus : takes
    TriggerDispatcher --> EngineRef
    EngineRef --> TriggerEngine
    TriggerEngine --> Program
    TriggerDispatcher --> Agent : submits to thread pool
    Agent <|.. PressureAgent
    Agent <|.. EmvAgent
    PressureAgent --> MplightPolicy
    PressureAgent --> CityGrid : SetPhase
    EmvAgent --> CityGrid : Preempt / Release / Reroute
    CityGrid *-- IntersectionState
    CityGrid --> RoadGraph
    CityGrid --> CommandBus : accepted commands
    TriggerDispatcher --> SharedEventLog
```

## Sequence: an ambulance

```mermaid
sequenceDiagram
    participant S as SumoSimulation (thread)
    participant E as EventBus
    participant D as TriggerDispatcher (thread)
    participant A as EmvAgent (pool thread)
    participant G as CityGrid
    participant C as CommandBus
    S->>E: EMERGENCY_DISPATCH(amb1, severity 3)
    E->>D: get()
    D->>D: engine.match -> trigger "ambulance"; cooldown ok
    D->>A: submit run(ctx)
    loop every 5 s step until arrival
        S->>G: update_network(snapshot)
        G-->>A: wait_for_network wakes
        A->>G: apply_command(passed, ReleasePreemption)
        A->>A: find_route(live travel times)
        A->>G: send(Reroute) if the route changed
        A->>G: apply_command(next, Preempt(phase for the turn))
        G->>C: put(IssuedCommand) (same critical section)
        S->>C: drain() and apply in SUMO
    end
    A->>G: finally: release every hold
```
