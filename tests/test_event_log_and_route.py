"""Blackbox tests for LogEntry, EventLog and Route.

Partitions and boundaries:
- LogEntry: valid / negative sim_time / empty source / blank message;
- EventLog: empty log; ``with_entry`` returns a new log and leaves the old one unchanged;
  entries given as a list are copied into a tuple; ``for_signal`` filters; iteration order
  is insertion order;
- Route: single node (start == target: no edges, 0 s) / several nodes;
  edges count must be nodes - 1; repeated node rejected (routes are simple paths);
  negative or non-finite seconds rejected; empty names rejected; list arguments copied.
"""

from __future__ import annotations

import math

import pytest

from signalmind.model import EventLog, LogEntry, Route


def entry(t: float = 1.0, signal_id: str | None = "A0", msg: str = "set phase 2") -> LogEntry:
    return LogEntry(sim_time=t, source="pressure_agent", message=msg, signal_id=signal_id)


def test_log_entry_validation() -> None:
    assert entry().source == "pressure_agent"
    with pytest.raises(ValueError, match="sim_time"):
        entry(t=-1.0)
    with pytest.raises(ValueError, match="source"):
        LogEntry(sim_time=0.0, source="", message="x")
    with pytest.raises(ValueError, match="message"):
        entry(msg="  ")


def test_with_entry_returns_new_log_and_keeps_old() -> None:
    empty = EventLog()
    one = empty.with_entry(entry(1.0))
    two = one.with_entry(entry(2.0, signal_id="B0"))
    assert len(empty) == 0
    assert len(one) == 1
    assert [e.sim_time for e in two] == [1.0, 2.0]


def test_entries_list_is_copied_and_filtered() -> None:
    items = [entry(1.0, "A0"), entry(2.0, "B0"), entry(3.0, None)]
    log = EventLog(entries=items)  # type: ignore[arg-type]
    items.clear()
    assert isinstance(log.entries, tuple) and len(log) == 3
    assert [e.sim_time for e in log.for_signal("A0")] == [1.0]


def test_single_node_route() -> None:
    route = Route(nodes=("A0",), edges=(), seconds=0.0)
    assert route.start == route.target == "A0"
    assert route.hops == 0


def test_multi_node_route_and_copying() -> None:
    nodes = ["A0", "B0", "B1"]
    route = Route(nodes=nodes, edges=["A0B0", "B0B1"], seconds=42.5)  # type: ignore[arg-type]
    nodes.append("C1")
    assert route.nodes == ("A0", "B0", "B1")
    assert (route.start, route.target, route.hops) == ("A0", "B1", 2)


def test_route_shape_rules() -> None:
    with pytest.raises(ValueError, match="nodes"):
        Route(nodes=(), edges=(), seconds=0.0)
    with pytest.raises(ValueError, match="edges"):
        Route(nodes=("A0", "B0"), edges=(), seconds=1.0)
    with pytest.raises(ValueError, match="repeat"):
        Route(nodes=("A0", "B0", "A0"), edges=("A0B0", "B0A0"), seconds=1.0)
    with pytest.raises(ValueError, match="nodes"):
        Route(nodes=("A0", ""), edges=("A0B0",), seconds=1.0)


@pytest.mark.parametrize("seconds", [-0.1, math.inf, math.nan])
def test_route_seconds_must_be_finite_non_negative(seconds: float) -> None:
    with pytest.raises(ValueError, match="seconds"):
        Route(nodes=("A0", "B0"), edges=("A0B0",), seconds=seconds)
