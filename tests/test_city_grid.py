"""Whitebox tests for CityGrid (the shared repository) and the CommandBus it feeds.

Partitions (based on the rep and the code paths of apply_command):
- construction: hospitals ⊆ graph nodes / a hospital that is not a node;
- no rep exposure: snapshots, the states mapping and the telemetry mapping cannot change
  the grid (frozen values, read-only mappings, copies);
- apply_command, by command type and hold status:
  SetPhase on a free signal → True, state changed, command on the bus;
  SetPhase on a held signal → False, unchanged, nothing on the bus;
  Preempt by a new vehicle → True; by another vehicle while held → False;
  ReleasePreemption by the holder → True; by another vehicle → False;
  phase out of range → ValueError and nothing on the bus;
  non-signal command → ValueError; unknown node → KeyError; blank agent → ValueError with
  the state unchanged and nothing queued;
- send: Reroute/Alert go on the bus with no signal; a signal command is rejected;
- telemetry: stored per signal; unknown signal → KeyError; an older record does not replace
  a newer one; the grid clock is the latest telemetry time and is used as ``since``;
- held_by(vehicle): every signal held by that vehicle.
CommandBus: FIFO; drain empties it; get with timeout on an empty bus returns None;
a non-IssuedCommand is rejected.
"""

from __future__ import annotations

import dataclasses

import pytest

from signalmind.adt import CityGrid, Mode
from signalmind.model import (
    Alert,
    IssuedCommand,
    Preempt,
    ReleasePreemption,
    Reroute,
    SetPhase,
    TelemetryRecord,
)
from signalmind.routing import Edge, RoadGraph
from signalmind.runtime import CommandBus


def graph() -> RoadGraph:
    edges = {
        "hA": Edge("hA", "h", "A", 100.0, 10.0),
        "AB": Edge("AB", "A", "B", 100.0, 10.0),
        "BA": Edge("BA", "B", "A", 100.0, 10.0),
    }
    return RoadGraph(nodes=frozenset({"h", "A", "B"}), edges=edges, signals={"A": 8, "B": 4})


def telemetry(signal_id: str, t: float) -> TelemetryRecord:
    return TelemetryRecord(signal_id, t, 0, (1, 1, 1, 1), (1, 1, 1, 1), (0, 0, 0, 0), (0.0,))


@pytest.fixture
def bus() -> CommandBus:
    return CommandBus()


@pytest.fixture
def grid(bus: CommandBus) -> CityGrid:
    return CityGrid(graph(), hospitals={"h"}, commands=bus)


def test_hospitals_must_be_nodes(bus: CommandBus) -> None:
    with pytest.raises(ValueError, match="hospital"):
        CityGrid(graph(), hospitals={"nowhere"}, commands=bus)


def test_snapshots_cannot_change_the_grid(grid: CityGrid) -> None:
    snap = grid.state("A")
    with pytest.raises(dataclasses.FrozenInstanceError):
        snap.phase = 3  # type: ignore[misc]
    states = grid.states()
    with pytest.raises(TypeError):
        states["A"] = snap  # type: ignore[index]
    grid.update_telemetry(telemetry("A", 5.0))
    tele = grid.latest_telemetry()
    with pytest.raises(TypeError):
        tele["B"] = telemetry("B", 5.0)  # type: ignore[index]
    grid.apply_command("A", SetPhase(2, 10.0), "pressure_agent")
    assert states["A"].phase == 0  # the earlier mapping is a copy, not a live view
    assert grid.state("A").phase == 2


def test_accepted_set_phase_goes_on_the_bus(grid: CityGrid, bus: CommandBus) -> None:
    grid.update_telemetry(telemetry("A", 12.0))
    assert grid.apply_command("A", SetPhase(3, 10.0), "pressure_agent") is True
    assert grid.state("A").phase == 3
    assert grid.state("A").since == 12.0
    assert bus.drain() == (
        IssuedCommand(SetPhase(3, 10.0), issued_by="pressure_agent", signal_id="A"),
    )


def test_held_signal_rejects_set_phase_and_bus_stays_empty(grid: CityGrid, bus: CommandBus) -> None:
    assert grid.apply_command("A", Preempt(4, "amb1"), "emv_agent") is True
    bus.drain()
    assert grid.apply_command("A", SetPhase(1, 10.0), "pressure_agent") is False
    assert grid.state("A").phase == 4
    assert bus.drain() == ()


def test_preempt_and_release_rules(grid: CityGrid, bus: CommandBus) -> None:
    assert grid.apply_command("A", Preempt(4, "amb1"), "emv_agent") is True
    assert grid.apply_command("A", Preempt(5, "amb2"), "emv_agent") is False
    assert grid.apply_command("A", ReleasePreemption("amb2"), "emv_agent") is False
    assert grid.is_held("A") and grid.state("A").held_by == "amb1"
    assert grid.apply_command("A", ReleasePreemption("amb1"), "emv_agent") is True
    assert grid.state("A").mode is Mode.NORMAL
    kinds = [type(c.command).__name__ for c in bus.drain()]
    assert kinds == ["Preempt", "ReleasePreemption"]


def test_invalid_commands_raise_and_enqueue_nothing(grid: CityGrid, bus: CommandBus) -> None:
    with pytest.raises(ValueError, match="phase"):
        grid.apply_command("B", SetPhase(4, 10.0), "pressure_agent")  # B has 4 phases: 0..3
    with pytest.raises(ValueError, match="signal command"):
        grid.apply_command("A", Alert("hi"), "x")
    with pytest.raises(KeyError):
        grid.apply_command("h", SetPhase(0, 1.0), "x")  # a node, but not a signal
    assert bus.drain() == ()


def test_send_vehicle_and_alert_commands(grid: CityGrid, bus: CommandBus) -> None:
    grid.send(Reroute("amb1", ("hA", "AB")), "emv_agent")
    grid.send(Alert("ambulance arrived"), "emv_agent")
    with pytest.raises(ValueError, match="apply_command"):
        grid.send(SetPhase(1, 1.0), "x")  # type: ignore[arg-type]
    issued = bus.drain()
    assert [c.signal_id for c in issued] == [None, None]
    assert [type(c.command).__name__ for c in issued] == ["Reroute", "Alert"]


def test_telemetry_storage_and_clock(grid: CityGrid) -> None:
    assert grid.telemetry("A") is None
    grid.update_telemetry(telemetry("A", 10.0))
    grid.update_telemetry(telemetry("B", 15.0))
    grid.update_telemetry(telemetry("A", 12.0))
    assert grid.telemetry("A") == telemetry("A", 12.0)
    assert grid.now == 15.0
    with pytest.raises(KeyError):
        grid.update_telemetry(telemetry("h", 20.0))


def test_held_by_vehicle(grid: CityGrid) -> None:
    grid.apply_command("A", Preempt(1, "amb1"), "emv_agent")
    grid.apply_command("B", Preempt(2, "amb1"), "emv_agent")
    assert grid.held_by("amb1") == frozenset({"A", "B"})
    assert grid.held_by("amb2") == frozenset()


def test_command_bus_fifo_drain_and_timeout(bus: CommandBus) -> None:
    first = IssuedCommand(Alert("1"), issued_by="x")
    second = IssuedCommand(Alert("2"), issued_by="x")
    bus.put(first)
    bus.put(second)
    assert bus.get(timeout=0.1) == first
    assert bus.drain() == (second,)
    assert bus.get(timeout=0.01) is None
    with pytest.raises(TypeError):
        bus.put(Alert("raw"))  # type: ignore[arg-type]


def test_blank_agent_changes_nothing(grid: CityGrid, bus: CommandBus) -> None:
    with pytest.raises(ValueError, match="issued_by"):
        grid.apply_command("A", Preempt(4, "amb1"), "")
    assert grid.state("A").mode is Mode.NORMAL
    assert grid.state("A").phase == 0
    assert bus.drain() == ()


def test_older_telemetry_does_not_replace_newer(grid: CityGrid) -> None:
    grid.update_telemetry(telemetry("A", 12.0))
    grid.update_telemetry(telemetry("A", 10.0))
    assert grid.telemetry("A") == telemetry("A", 12.0)
    assert grid.now == 12.0
