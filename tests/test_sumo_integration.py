"""Integration tests: SumoSimulation drives real SUMO on grid4x4 (needs SUMO).

Partitions:
- a 300 s run with the fixed-time baseline finishes without error and closes the EventBus;
- every control step publishes one TRAFFIC_UPDATE per signal (16 signals, 5 s steps);
- telemetry is valid: 13-entry MPLight observation, phase within 0..7;
- the ambulance in the scenario produces exactly one EMERGENCY_DISPATCH when it departs;
- commands from the CommandBus are applied: a Preempt holds the signal on that phase
  (later telemetry shows it), a SetPhase is shown while its minimum time lasts;
- a ReleasePreemption from a vehicle that does not hold the signal is ignored;
- the max-pressure baseline also runs;
- end_time not a multiple of step_length: the last step is shortened, no error;
- an ambulance with no route to any hospital is skipped with a log message, the run goes on;
- a NetworkSnapshot is published every step (travel times for all 80 roads, the ambulance's
  road once it has departed, arrival at the hospital), and a final one with ended=True;
- thread confinement: SUMO is only touched from the simulator thread (the simulation
  records the ids of the threads that called SUMO).
"""

from __future__ import annotations

import dataclasses
import threading
from pathlib import Path

import pytest

from signalmind.model import (
    EventType,
    IssuedCommand,
    LogEntry,
    NetworkSnapshot,
    Preempt,
    ReleasePreemption,
    SetPhase,
    TrafficEvent,
)
from signalmind.runtime import CommandBus, EventBus
from signalmind.sim import AmbulanceSpec, SumoSimulation, load_scenario

pytestmark = pytest.mark.sumo

CITY = Path(__file__).resolve().parent.parent / "config" / "city.yaml"


DEFAULT_AMB = (AmbulanceSpec("amb_test", depart=20.0, origin_edge="left0A0", severity=3),)


def run(
    controller: str,
    end_time: float,
    commands: CommandBus | None = None,
    ambulances: tuple[AmbulanceSpec, ...] = DEFAULT_AMB,
    log: list[LogEntry] | None = None,
    network: list[NetworkSnapshot] | None = None,
) -> tuple[SumoSimulation, list[TrafficEvent]]:
    scenario = dataclasses.replace(load_scenario(CITY), end_time=end_time, ambulances=ambulances)
    events = EventBus()
    sim = SumoSimulation(
        scenario,
        commands or CommandBus(),
        events,
        controller=controller,
        on_log=None if log is None else log.append,
        on_network=None if network is None else network.append,
    )
    sim.start()
    received: list[TrafficEvent] = []
    while not events.is_closed:
        event = events.get(timeout=1.0)
        if event is not None:
            received.append(event)
    sim.join(timeout=120)
    assert not sim.is_alive()
    assert sim.error is None, repr(sim.error)
    return sim, received


def test_fixed_time_run_publishes_telemetry_and_dispatch() -> None:
    commands = CommandBus()
    commands.put(IssuedCommand(Preempt(4, "amb_test"), issued_by="test", signal_id="B1"))
    commands.put(IssuedCommand(ReleasePreemption("intruder"), issued_by="test", signal_id="B1"))
    commands.put(IssuedCommand(SetPhase(6, 300.0), issued_by="test", signal_id="C2"))
    sim, events = run("fixed", end_time=300.0, commands=commands)

    updates = [e for e in events if e.type is EventType.TRAFFIC_UPDATE]
    steps = 300 // 5
    assert len(updates) == 16 * steps
    for e in updates:
        assert e.telemetry is not None
        assert len(e.telemetry.mplight_obs) == 13
        assert 0 <= e.telemetry.current_phase < 8

    dispatches = [e for e in events if e.type is EventType.EMERGENCY_DISPATCH]
    assert len(dispatches) == 1
    assert dispatches[0].vehicle_id == "amb_test"
    assert dispatches[0].target_hospital in load_scenario(CITY).hospitals

    late = [e.telemetry for e in updates if e.sim_time >= 100.0]
    assert all(t.current_phase == 4 for t in late if t is not None and t.signal_id == "B1")
    assert all(t.current_phase == 6 for t in late if t is not None and t.signal_id == "C2")

    assert sim.sumo_thread_ids == {sim.ident}
    assert threading.get_ident() not in sim.sumo_thread_ids


def test_max_pressure_run() -> None:
    _, events = run("maxpressure", end_time=60.0)
    assert sum(e.type is EventType.TRAFFIC_UPDATE for e in events) == 16 * 12


def test_end_time_not_multiple_of_step_length() -> None:
    _, events = run("fixed", end_time=12.0)
    times = sorted({e.sim_time for e in events if e.type is EventType.TRAFFIC_UPDATE})
    assert times == [5.0, 10.0, 12.0]


def test_unroutable_ambulance_is_skipped() -> None:
    log: list[LogEntry] = []
    stuck = AmbulanceSpec("amb_stuck", depart=5.0, origin_edge="A0left0", severity=2)
    _, events = run("fixed", end_time=30.0, ambulances=(stuck,), log=log)
    assert not any(e.type is EventType.EMERGENCY_DISPATCH for e in events)
    assert any("amb_stuck" in entry.message for entry in log)


def test_network_snapshots_track_the_ambulance() -> None:
    network: list[NetworkSnapshot] = []
    run("fixed", end_time=300.0, network=network)
    assert len(network) == 300 // 5 + 1
    assert network[-1].ended and not any(s.ended for s in network[:-1])
    assert all(len(s.edge_times) == 80 for s in network[:-1])
    seen = [s.vehicles["amb_test"] for s in network if "amb_test" in s.vehicles]
    assert seen and seen[0].edge_id.startswith("left0A0")
    assert seen[-1].arrived
