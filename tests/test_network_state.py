"""Blackbox tests for the EMV infrastructure: green movements, network snapshots, waiting.

Partitions:
- RoadGraph.phase_for on grid4x4: a straight movement has a green phase whose state is green
  at that link; a movement that does not exist → None; a non-signal junction → None;
  every signal has one movement set per green phase;
- NetworkSnapshot: mappings are copied and read-only; a vehicle status is frozen;
- CityGrid.update_network / network_snapshot / wait_for_network: a waiter is woken by a newer
  snapshot; returns None on timeout; an ended network wakes waiters with the last snapshot;
  an older snapshot does not replace a newer one.
"""

from __future__ import annotations

import threading
import time
from pathlib import Path

import pytest

from signalmind.adt import CityGrid
from signalmind.model import NetworkSnapshot, VehicleStatus
from signalmind.routing import Edge, RoadGraph
from signalmind.runtime import CommandBus

GRID = (
    Path(__file__).resolve().parent.parent
    / "vendor/resco/resco_benchmark/environments/grid4x4/grid4x4.net.xml"
)


def test_phase_for_on_grid4x4() -> None:
    graph = RoadGraph.from_net_xml(GRID)
    for signal, n in graph.signals.items():
        assert len(graph.movements[signal]) == n
    phase = graph.phase_for("B1", "A1B1", "B1C1")  # straight through B1, eastbound
    assert phase is not None
    assert ("A1B1", "B1C1") in graph.movements["B1"][phase]
    assert graph.phase_for("B1", "A1B1", "C2D2") is None
    assert graph.phase_for("top3", "D3top3", "top3D3") is None


def snapshot(
    t: float, edge: str = "AB", arrived: bool = False, ended: bool = False
) -> NetworkSnapshot:
    return NetworkSnapshot(
        sim_time=t,
        edge_times={"AB": 10.0},
        vehicles={"amb": VehicleStatus("amb", edge, arrived)},
        ended=ended,
    )


def test_snapshot_is_read_only() -> None:
    times = {"AB": 1.0}
    snap = NetworkSnapshot(sim_time=1.0, edge_times=times, vehicles={})
    times["AB"] = 99.0
    assert snap.edge_times["AB"] == 1.0
    with pytest.raises(TypeError):
        snap.edge_times["AB"] = 5.0  # type: ignore[index]


@pytest.fixture
def grid() -> CityGrid:
    graph = RoadGraph(
        nodes=frozenset({"A", "B"}), edges={"AB": Edge("AB", "A", "B", 100.0, 10.0)}, signals={}
    )
    return CityGrid(graph, hospitals=(), commands=CommandBus())


def test_wait_for_network_wakes_on_update(grid: CityGrid) -> None:
    got: list[NetworkSnapshot | None] = []
    waiter = threading.Thread(target=lambda: got.append(grid.wait_for_network(-1.0, timeout=5.0)))
    waiter.start()
    time.sleep(0.05)
    grid.update_network(snapshot(5.0))
    waiter.join(timeout=5.0)
    assert got and got[0] is not None and got[0].sim_time == 5.0


def test_wait_for_network_timeout_and_ordering(grid: CityGrid) -> None:
    assert grid.wait_for_network(-1.0, timeout=0.01) is None
    grid.update_network(snapshot(10.0))
    grid.update_network(snapshot(5.0))  # older: ignored
    current = grid.network_snapshot()
    assert current is not None and current.sim_time == 10.0
    assert grid.wait_for_network(10.0, timeout=0.01) is None


def test_ended_network_wakes_waiters(grid: CityGrid) -> None:
    grid.update_network(snapshot(10.0))
    grid.update_network(snapshot(10.0, ended=True))
    snap = grid.wait_for_network(10.0, timeout=1.0)
    assert snap is not None and snap.ended
