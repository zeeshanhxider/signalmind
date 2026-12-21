"""Blackbox tests for TriggerDispatcher with fake agents (no SUMO, no RESCO).

Partitions:
- a TRAFFIC_UPDATE updates the grid's telemetry, then matching triggers run their agent with
  the event and the trigger's call;
- cooldown: a trigger with cooldown 10 fires once per signal within 10 s of simulation time,
  separately for each signal; again after the cooldown;
- several triggers matching one event all run;
- an agent that raises does not stop the dispatcher; the error is logged;
- shutdown: closing the EventBus ends the dispatcher, which waits for running agents;
- hot reload: swapping the EngineRef changes which agent runs for later events;
- counters: events seen, agents started, firings skipped by cooldown.
"""

from __future__ import annotations

import threading
from pathlib import Path

from signalmind.adt import CityGrid
from signalmind.agents import AgentContext, AgentResult
from signalmind.dsl import AgentName, load_policy
from signalmind.engine import EngineRef, TriggerEngine
from signalmind.model import TelemetryRecord, TrafficEvent
from signalmind.routing import Edge, RoadGraph
from signalmind.runtime import CommandBus, EventBus, SharedEventLog, TriggerDispatcher


class Recorder:
    """A fake agent that records each run."""

    def __init__(self, name: str, fail: bool = False) -> None:
        self.name = name
        self.fail = fail
        self.calls: list[AgentContext] = []
        self.lock = threading.Lock()

    def run(self, ctx: AgentContext) -> AgentResult:
        with self.lock:
            self.calls.append(ctx)
        if self.fail:
            raise RuntimeError("boom")
        return AgentResult(self.name, True, "ok")


def grid() -> CityGrid:
    graph = RoadGraph(
        nodes=frozenset({"A", "B"}),
        edges={"AB": Edge("AB", "A", "B", 1.0, 1.0)},
        signals={"A": 8, "B": 8},
    )
    return CityGrid(graph, hospitals=(), commands=CommandBus())


def update(signal: str, t: float, pressure: int = 20) -> TrafficEvent:
    record = TelemetryRecord(signal, t, 0, (pressure, 0, 0, 0), (0,) * 4, (0.0,) * 4, (0.0,) * 13)
    return TrafficEvent.traffic_update(record)


def engine(source: str) -> TriggerEngine:
    result = load_policy(source)
    assert result.program is not None, result.errors
    return TriggerEngine(result.program)


def run(
    events: list[TrafficEvent],
    source: str,
    agents: dict[AgentName, Recorder],
    ref: EngineRef | None = None,
) -> tuple[TriggerDispatcher, CityGrid, SharedEventLog]:
    bus, g, log = EventBus(), grid(), SharedEventLog()
    ref = ref or EngineRef(engine(source))
    dispatcher = TriggerDispatcher(bus, g, ref, agents, log, max_workers=4)  # type: ignore[arg-type]
    dispatcher.start()
    for e in events:
        bus.put(e)
    bus.close()
    dispatcher.join(timeout=10)
    assert not dispatcher.is_alive()
    return dispatcher, g, log


POLICY = 'trigger "c" on traffic_update when pressure > 12 cooldown 10 run pressure_agent();'


def test_updates_telemetry_and_runs_agent() -> None:
    agent = Recorder("pressure_agent")
    dispatcher, g, _ = run([update("A", 5.0)], POLICY, {AgentName.PRESSURE_AGENT: agent})
    assert g.telemetry("A") is not None
    (ctx,) = agent.calls
    assert ctx.event.signal_id == "A" and ctx.call.agent is AgentName.PRESSURE_AGENT
    assert ctx.grid is g
    assert dispatcher.events_seen.value == 1 and dispatcher.agents_started.value == 1


def test_cooldown_per_trigger_and_signal() -> None:
    agent = Recorder("pressure_agent")
    events = [update("A", 5.0), update("A", 10.0), update("B", 10.0), update("A", 15.0)]
    dispatcher, _, _ = run(events, POLICY, {AgentName.PRESSURE_AGENT: agent})
    fired = sorted((c.event.signal_id, c.event.sim_time) for c in agent.calls)
    assert fired == [("A", 5.0), ("A", 15.0), ("B", 10.0)]
    assert dispatcher.skipped_by_cooldown.value == 1


def test_several_matches_and_failing_agent() -> None:
    good, bad = Recorder("pressure_agent"), Recorder("emv_agent", fail=True)
    source = (
        'trigger "one" on traffic_update run pressure_agent();\n'
        'trigger "two" on traffic_update when pressure > 1 run pressure_agent();\n'
        'trigger "amb" on emergency_dispatch run emv_agent();'
    )
    dispatch = TrafficEvent.emergency_dispatch(
        vehicle_id="v", origin_edge="AB", severity=1, sim_time=1.0
    )
    _, _, log = run([update("A", 1.0), dispatch, update("A", 2.0)], source,
                    {AgentName.PRESSURE_AGENT: good, AgentName.EMV_AGENT: bad})  # fmt: skip
    assert len(good.calls) == 4  # two triggers x two updates: the failure stopped nothing
    assert any("boom" in e.message for e in log.snapshot())


def test_hot_reload_changes_later_matches(tmp_path: Path) -> None:
    agent = Recorder("pressure_agent")
    ref = EngineRef(
        engine('trigger "x" on traffic_update when pressure > 100 run pressure_agent();')
    )
    bus, g, log = EventBus(), grid(), SharedEventLog()
    dispatcher = TriggerDispatcher(bus, g, ref, {AgentName.PRESSURE_AGENT: agent}, log)  # type: ignore[dict-item]
    dispatcher.start()
    bus.put(update("A", 1.0))
    policy = tmp_path / "p.tp"
    policy.write_text('trigger "y" on traffic_update run pressure_agent();')
    while dispatcher.events_seen.value < 1:
        threading.Event().wait(0.01)
    assert ref.reload(policy).ok
    bus.put(update("A", 2.0))
    bus.close()
    dispatcher.join(timeout=10)
    assert [c.event.sim_time for c in agent.calls] == [2.0]
