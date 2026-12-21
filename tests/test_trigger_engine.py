"""Blackbox tests for TriggerEngine (pure matching) and EngineRef (hot reload).

Partitions:
- event type: a trigger fires only on its own event type;
- scope: ``at any`` matches every signal; ``at B1`` matches B1 only;
- threshold boundary: pressure exactly at the threshold with ``>`` (no match) and ``>=``
  (match); just above;
- condition operators and precedence: not / and / or evaluated as parsed; queue(d) and
  wait(d) read the right approach; severity reads the event;
- no condition: always matches;
- several matches: every matching trigger is returned, in source order;
- purity: matching the same event twice gives the same result; the engine has no state;
- EngineRef: a valid reload swaps the engine; a broken reload keeps the old engine and
  returns the errors; swaps are visible to later get() calls.
"""

from __future__ import annotations

from pathlib import Path

from signalmind.dsl import load_policy
from signalmind.engine import EngineRef, TriggerEngine
from signalmind.model import TelemetryRecord, TrafficEvent


def engine(source: str) -> TriggerEngine:
    result = load_policy(source)
    assert result.program is not None, result.errors
    return TriggerEngine(result.program)


def update(
    signal_id: str = "B1",
    pressures: tuple[int, int, int, int] = (3, 3, 3, 3),
    queues: tuple[int, int, int, int] = (0, 0, 0, 0),
    waits: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0),
) -> TrafficEvent:
    record = TelemetryRecord(signal_id, 10.0, 0, pressures, queues, waits, (0.0,) * 13)
    return TrafficEvent.traffic_update(record)


def dispatch(severity: int) -> TrafficEvent:
    return TrafficEvent.emergency_dispatch(
        vehicle_id="amb1", origin_edge="left0A0", severity=severity, sim_time=5.0
    )


def names(eng: TriggerEngine, event: TrafficEvent) -> list[str]:
    return [t.name for t in eng.match(event)]


def test_event_type_filter() -> None:
    eng = engine(
        'trigger "c" on traffic_update run pressure_agent();\n'
        'trigger "a" on emergency_dispatch run emv_agent();'
    )
    assert names(eng, update()) == ["c"]
    assert names(eng, dispatch(1)) == ["a"]


def test_scope() -> None:
    eng = engine(
        'trigger "any" on traffic_update at any run pressure_agent();\n'
        'trigger "b1" on traffic_update at B1 run pressure_agent();'
    )
    assert names(eng, update("B1")) == ["any", "b1"]
    assert names(eng, update("C2")) == ["any"]


def test_threshold_boundary_gt_vs_ge() -> None:
    eng = engine(
        'trigger "gt" on traffic_update when pressure > 12 run pressure_agent();\n'
        'trigger "ge" on traffic_update when pressure >= 12 run pressure_agent();'
    )
    assert names(eng, update(pressures=(3, 3, 3, 3))) == ["ge"]  # total 12
    assert names(eng, update(pressures=(3, 3, 3, 4))) == ["gt", "ge"]  # total 13
    assert names(eng, update(pressures=(3, 3, 3, 2))) == []  # total 11


def test_precedence_and_direction_expressions() -> None:
    eng = engine(
        'trigger "t" on traffic_update '
        "when not queue(NORTH) > 5 and wait(EAST) >= 30 or pressure < 0 "
        "run pressure_agent();"
    )
    # (not q>5 and w>=30) or p<0
    assert names(eng, update(queues=(1, 0, 0, 0), waits=(0, 30, 0, 0))) == ["t"]
    assert names(eng, update(queues=(9, 0, 0, 0), waits=(0, 30, 0, 0))) == []
    assert names(eng, update(queues=(9, 0, 0, 0), pressures=(-1, 0, 0, 0))) == ["t"]


def test_severity_and_no_condition() -> None:
    eng = engine(
        'trigger "serious" on emergency_dispatch when severity >= 2 run emv_agent();\n'
        'trigger "always" on emergency_dispatch run emv_agent();'
    )
    assert names(eng, dispatch(2)) == ["serious", "always"]
    assert names(eng, dispatch(1)) == ["always"]


def test_matching_is_pure() -> None:
    eng = engine('trigger "t" on traffic_update when pressure > 1 run pressure_agent();')
    event = update()
    assert eng.match(event) == eng.match(event)
    assert isinstance(eng.match(event), tuple)


def test_engine_ref_hot_reload(tmp_path: Path) -> None:
    good = tmp_path / "good.tp"
    good.write_text('trigger "one" on traffic_update run pressure_agent();')
    ref = EngineRef(engine('trigger "zero" on traffic_update run pressure_agent();'))
    assert names(ref.get(), update()) == ["zero"]

    assert ref.reload(good).ok
    assert names(ref.get(), update()) == ["one"]

    bad = tmp_path / "bad.tp"
    bad.write_text('trigger "two" on traffic_update run')
    result = ref.reload(bad)
    assert not result.ok and result.errors
    assert names(ref.get(), update()) == ["one"]  # old engine kept
