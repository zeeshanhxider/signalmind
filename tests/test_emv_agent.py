"""Blackbox tests for EmvAgent, driven by a FakeSimulation thread (no SUMO).

The road network: the ambulance enters on edge sA, then goes A -> B -> h (hospital), or
A -> C -> h. A, B, C are signals; phase 1 serves the straight movements used here.
The fake simulation moves the vehicle one edge per step along its current route, follows
Reroute commands from the CommandBus, and publishes a NetworkSnapshot to the grid each step.

Partitions:
- normal trip: Preempt is issued for each signal ahead, in order, and each one is released
  after the ambulance has passed it; nothing is held at the end; the result reports arrival,
  trip time and re-routes;
- congestion: when B's road becomes slow, a Reroute via C is issued and C is pre-empted;
- a re-route after the next signal was already pre-empted: the hold is moved to the phase
  that serves the new turn (otherwise the ambulance would wait at red behind its own hold);
- interrupt (stop set mid-trip): every pre-emption is released anyway (try/finally);
- the simulation ends before arrival: holds released, result not arrived;
- an event without a vehicle: not acted.
"""

from __future__ import annotations

import threading

from signalmind.adt import CityGrid
from signalmind.agents import AgentContext, EmvAgent
from signalmind.dsl import AgentCall, AgentName
from signalmind.model import (
    IssuedCommand,
    LogEntry,
    NetworkSnapshot,
    Preempt,
    ReleasePreemption,
    Reroute,
    TrafficEvent,
    VehicleStatus,
)
from signalmind.routing import Edge, RoadGraph
from signalmind.runtime import CommandBus

EDGES = {
    "sA": Edge("sA", "s", "A", 100.0, 10.0),
    "AB": Edge("AB", "A", "B", 100.0, 10.0),
    "AC": Edge("AC", "A", "C", 150.0, 10.0),
    "Bh": Edge("Bh", "B", "h", 100.0, 10.0),
    "Ch": Edge("Ch", "C", "h", 100.0, 10.0),
}
MOVES = {
    "A": (frozenset(), frozenset({("sA", "AB"), ("sA", "AC")})),
    "B": (frozenset(), frozenset({("AB", "Bh")})),
    "C": (frozenset(), frozenset({("AC", "Ch")})),
}


def make_grid(
    bus: CommandBus, moves: dict[str, tuple[frozenset[tuple[str, str]], ...]] = MOVES
) -> CityGrid:
    graph = RoadGraph(
        nodes=frozenset("sABCh"),
        edges=EDGES,
        signals={"A": 2, "B": 2, "C": 2},
        movements=moves,
    )
    return CityGrid(graph, hospitals={"h"}, commands=bus)


class FakeSimulation(threading.Thread):
    """Moves vehicle 'amb' one edge per step; logs every command it receives."""

    def __init__(
        self,
        grid: CityGrid,
        bus: CommandBus,
        slow_from_step: int | None = None,
        steps: int = 20,
        stop_after: int | None = None,
        stay_first: int = 0,
    ) -> None:
        super().__init__(daemon=True)
        self.grid, self.bus = grid, bus
        self.route = ["sA", "AB", "Bh"]
        self.slow_from_step = slow_from_step
        self.steps = steps
        self.stop_after = stop_after
        self.stay_first = stay_first  # extra steps spent on the first edge (slow approach)
        self.received: list[IssuedCommand] = []
        self.go = threading.Event()

    def run(self) -> None:
        position, t = 0, 0.0
        for step in range(self.steps):
            self.go.wait(timeout=0.2)  # let the agent react between steps
            self.go.clear()
            for issued in self.bus.drain():
                self.received.append(issued)
                if isinstance(issued.command, Reroute):
                    self.route = self.route[:position] + list(issued.command.edges)
            t += 5.0
            if step > self.stay_first:
                position = min(position + 1, len(self.route))
            arrived = position >= len(self.route)
            edge = self.route[min(position, len(self.route) - 1)]
            slow = self.slow_from_step is not None and step >= self.slow_from_step
            times = {"AB": 500.0 if slow else 10.0}
            ended = self.stop_after is not None and step >= self.stop_after
            self.grid.update_network(NetworkSnapshot(
                sim_time=t, edge_times=times,
                vehicles={"amb": VehicleStatus("amb", edge, arrived)}, ended=ended,
            ))  # fmt: skip
            if arrived or ended:
                return


def run_agent(sim: FakeSimulation, stop: threading.Event | None = None):  # type: ignore[no-untyped-def]
    log: list[LogEntry] = []
    event = TrafficEvent.emergency_dispatch(
        vehicle_id="amb", origin_edge="sA", severity=3, sim_time=0.0, target_hospital="h"
    )
    ctx = AgentContext(
        event=event, call=AgentCall(AgentName.EMV_AGENT), grid=sim.grid, log=log.append,
        stop=stop or threading.Event(),
    )  # fmt: skip
    agent = EmvAgent(step_timeout=2.0, on_step=sim.go.set)
    sim.start()
    result = agent.run(ctx)
    sim.join(timeout=5.0)
    sim.received.extend(sim.bus.drain())
    return result, log


def kinds(sim: FakeSimulation) -> list[tuple[str, str | None]]:
    return [(type(c.command).__name__, c.signal_id) for c in sim.received]


def test_normal_trip_preempts_in_order_and_releases_behind() -> None:
    bus = CommandBus()
    sim = FakeSimulation(make_grid(bus), bus)
    result, log = run_agent(sim)
    seq = [k for k in kinds(sim) if k[0] != "Reroute"]
    assert seq == [
        ("Preempt", "A"), ("ReleasePreemption", "A"),
        ("Preempt", "B"), ("ReleasePreemption", "B"),
    ]  # fmt: skip
    preempts = [c.command for c in sim.received if isinstance(c.command, Preempt)]
    assert all(p.phase_index == 1 and p.vehicle_id == "amb" for p in preempts)
    assert sim.grid.held_by("amb") == frozenset()
    assert result.acted and "arrived" in result.message
    assert "trip" in log[-1].message


def test_congestion_triggers_reroute_via_c() -> None:
    bus = CommandBus()
    sim = FakeSimulation(make_grid(bus), bus, slow_from_step=0)
    result, _ = run_agent(sim)
    reroutes = [c.command for c in sim.received if isinstance(c.command, Reroute)]
    assert any(r.edges == ("sA", "AC", "Ch") for r in reroutes)
    assert ("Preempt", "C") in kinds(sim)
    assert ("Preempt", "B") not in kinds(sim)
    assert sim.grid.held_by("amb") == frozenset()
    assert result.acted


def test_interrupt_releases_everything() -> None:
    bus = CommandBus()
    sim = FakeSimulation(make_grid(bus), bus, steps=50)
    stop = threading.Event()
    original = sim.grid.apply_command

    def apply_and_stop(node, command, agent):  # type: ignore[no-untyped-def]
        ok = original(node, command, agent)
        if isinstance(command, Preempt):
            stop.set()  # interrupt right after the first pre-emption
        return ok

    sim.grid.apply_command = apply_and_stop  # type: ignore[method-assign]
    result, _ = run_agent(sim, stop=stop)
    assert sim.grid.held_by("amb") == frozenset()
    assert ("ReleasePreemption", "A") in kinds(sim)
    assert not result.acted or "stopped" in result.message


def test_simulation_end_before_arrival() -> None:
    bus = CommandBus()
    sim = FakeSimulation(make_grid(bus), bus, stop_after=1)
    result, _ = run_agent(sim)
    assert sim.grid.held_by("amb") == frozenset()
    assert "arrived" not in result.message


def test_event_without_vehicle() -> None:
    bus = CommandBus()
    grid = make_grid(bus)
    event = TrafficEvent.road_incident(origin_edge="AB", severity=1, sim_time=0.0)
    ctx = AgentContext(event=event, call=AgentCall(AgentName.EMV_AGENT), grid=grid, log=[].append)
    assert not EmvAgent().run(ctx).acted
    assert bus.drain() == ()


def test_release_command_type_used() -> None:
    assert ReleasePreemption("amb").vehicle_id == "amb"


def test_reroute_after_preempt_moves_the_hold_to_the_new_turn() -> None:
    # At A, phase 1 serves sA->AB and phase 0 serves sA->AC.
    moves = dict(MOVES)
    moves["A"] = (frozenset({("sA", "AC")}), frozenset({("sA", "AB")}))
    bus = CommandBus()
    sim = FakeSimulation(make_grid(bus, moves), bus, slow_from_step=1, stay_first=2)
    run_agent(sim)
    phases_at_a = [
        c.command.phase_index for c in sim.received
        if isinstance(c.command, Preempt) and c.signal_id == "A"
    ]  # fmt: skip
    assert phases_at_a == [1, 0]
    assert sim.grid.held_by("amb") == frozenset()
