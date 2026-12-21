"""Blackbox tests for PressureAgent with a fake policy and a real CityGrid (no SUMO, no RESCO).

Partitions:
- free signal: the agent issues SetPhase(best phase, min_green) — the CommandBus receives it,
  the result says it acted, the log records the chosen phase and its Q-value;
- min_green: from the DSL argument / default when absent;
- held signal: skipped, nothing on the bus, result not acted, log says why;
- a signal with fewer phases than the model has actions: only valid phases are chosen;
- an event without telemetry (wrong event type): not acted, nothing on the bus.
"""

from __future__ import annotations

from collections.abc import Sequence

from signalmind.adt import CityGrid
from signalmind.agents import AgentContext, PressureAgent
from signalmind.dsl import DEFAULT_MIN_GREEN, AgentCall, AgentName, Arg
from signalmind.model import LogEntry, Preempt, SetPhase, TelemetryRecord, TrafficEvent
from signalmind.routing import Edge, RoadGraph
from signalmind.runtime import CommandBus


class FakePolicy:
    """Returns fixed Q-values; records the observations it was asked about."""

    def __init__(self, q: Sequence[float]) -> None:
        self.q = tuple(q)
        self.seen: list[tuple[float, ...]] = []

    def q_values(self, obs: Sequence[float]) -> tuple[float, ...]:
        self.seen.append(tuple(obs))
        return self.q


def setup(q: Sequence[float]) -> tuple[CityGrid, CommandBus, PressureAgent, list[LogEntry]]:
    graph = RoadGraph(
        nodes=frozenset({"A", "B"}),
        edges={"AB": Edge("AB", "A", "B", 100.0, 10.0)},
        signals={"A": 8, "B": 4},
    )
    bus = CommandBus()
    return CityGrid(graph, hospitals=(), commands=bus), bus, PressureAgent(FakePolicy(q)), []


def ctx(
    grid: CityGrid, log: list[LogEntry], signal: str = "A", args: tuple[Arg, ...] = ()
) -> AgentContext:
    record = TelemetryRecord(signal, 30.0, 0, (5, 5, 5, 5), (1, 1, 1, 1), (0, 0, 0, 0), (0.0,) * 13)
    return AgentContext(
        event=TrafficEvent.traffic_update(record),
        call=AgentCall(AgentName.PRESSURE_AGENT, args),
        grid=grid,
        log=log.append,
    )


Q = (0.1, 0.5, 0.2, 0.0, 0.3, 0.9, 0.4, 0.2)  # best overall: 5; best of the first 4: 1


def test_free_signal_gets_set_phase_with_dsl_min_green() -> None:
    grid, bus, agent, log = setup(Q)
    result = agent.run(ctx(grid, log, args=(Arg("min_green", 15.0),)))
    assert result.acted and result.agent == "pressure_agent"
    (issued,) = bus.drain()
    assert issued.command == SetPhase(5, 15.0)
    assert issued.signal_id == "A" and issued.issued_by == "pressure_agent"
    assert "phase 5" in log[-1].message and "0.90" in log[-1].message


def test_default_min_green() -> None:
    grid, bus, agent, log = setup(Q)
    agent.run(ctx(grid, log))
    assert bus.drain()[0].command == SetPhase(5, DEFAULT_MIN_GREEN)


def test_held_signal_is_skipped() -> None:
    grid, bus, agent, log = setup(Q)
    grid.apply_command("A", Preempt(2, "amb1"), "emv_agent")
    bus.drain()
    result = agent.run(ctx(grid, log))
    assert not result.acted
    assert bus.drain() == ()
    assert "held" in log[-1].message
    assert grid.state("A").phase == 2


def test_only_valid_phases_for_a_smaller_signal() -> None:
    grid, bus, agent, log = setup(Q)
    agent.run(ctx(grid, log, signal="B"))
    assert bus.drain()[0].command == SetPhase(1, DEFAULT_MIN_GREEN)


def test_event_without_telemetry_is_ignored() -> None:
    grid, bus, agent, log = setup(Q)
    event = TrafficEvent.emergency_dispatch(
        vehicle_id="v", origin_edge="AB", severity=2, sim_time=0.0
    )
    context = AgentContext(
        event=event, call=AgentCall(AgentName.PRESSURE_AGENT), grid=grid, log=log.append
    )
    assert not agent.run(context).acted
    assert bus.drain() == ()


def test_zero_min_green_is_respected() -> None:
    grid, bus, agent, log = setup(Q)
    agent.run(ctx(grid, log, args=(Arg("min_green", 0.0),)))
    assert bus.drain()[0].command == SetPhase(5, 0.0)
