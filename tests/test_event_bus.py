"""Blackbox tests for EventBus (simulator thread -> dispatcher).

Partitions: FIFO order; get on an empty open bus times out with None; after close(),
events put before the close are still delivered, then get returns None and is_closed
becomes True; put after close raises; a non-TrafficEvent is rejected.
"""

from __future__ import annotations

import pytest

from signalmind.model import TrafficEvent
from signalmind.runtime import EventBus


def ev(t: float) -> TrafficEvent:
    return TrafficEvent.road_incident(origin_edge="A0B0", severity=1, sim_time=t)


def test_fifo_and_timeout() -> None:
    bus = EventBus()
    bus.put(ev(1.0))
    bus.put(ev(2.0))
    first, second = bus.get(timeout=0.1), bus.get(timeout=0.1)
    assert first is not None and second is not None
    assert (first.sim_time, second.sim_time) == (1.0, 2.0)
    assert bus.get(timeout=0.01) is None
    assert not bus.is_closed


def test_close_delivers_pending_then_reports_closed() -> None:
    bus = EventBus()
    bus.put(ev(1.0))
    bus.close()
    got = bus.get(timeout=0.1)
    assert got is not None and got.sim_time == 1.0
    assert not bus.is_closed
    assert bus.get(timeout=0.1) is None
    assert bus.is_closed
    with pytest.raises(RuntimeError, match="closed"):
        bus.put(ev(3.0))


def test_rejects_non_events() -> None:
    with pytest.raises(TypeError):
        EventBus().put("event")  # type: ignore[arg-type]
