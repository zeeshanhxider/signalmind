"""Blackbox tests for TrafficEvent and its factory methods.

Partitions and boundaries:
- event type: TRAFFIC_UPDATE / EMERGENCY_DISPATCH / ROAD_INCIDENT, each built with its
  factory and checked for the fields it requires;
- TRAFFIC_UPDATE: telemetry present / missing; signal_id and sim_time consistent with the
  telemetry / inconsistent;
- EMERGENCY_DISPATCH: vehicle_id and origin_edge present / missing; target_hospital optional;
- ROAD_INCIDENT: origin_edge present / missing;
- severity: 0 and MAX_SEVERITY (boundaries) / -1 / MAX_SEVERITY + 1;
- sim_time: negative rejected;
- immutability: frozen.
"""

from __future__ import annotations

import dataclasses

import pytest

from signalmind.model import MAX_SEVERITY, EventType, TelemetryRecord, TrafficEvent


def telemetry(signal_id: str = "A0", sim_time: float = 10.0) -> TelemetryRecord:
    return TelemetryRecord(
        signal_id=signal_id,
        sim_time=sim_time,
        current_phase=0,
        pressure_by_direction=(1, 1, 1, 1),
        queue_by_direction=(1, 1, 1, 1),
        wait_by_direction=(0.0, 0.0, 0.0, 0.0),
        mplight_obs=(0.0,) + (1.0,) * 12,
    )


def test_traffic_update_factory_copies_signal_and_time() -> None:
    event = TrafficEvent.traffic_update(telemetry("C2", 55.0))
    assert event.type is EventType.TRAFFIC_UPDATE
    assert event.signal_id == "C2"
    assert event.sim_time == 55.0
    assert event.telemetry is not None and event.telemetry.signal_id == "C2"


def test_traffic_update_without_telemetry_rejected() -> None:
    with pytest.raises(ValueError, match="telemetry"):
        TrafficEvent(type=EventType.TRAFFIC_UPDATE, signal_id="A0", sim_time=1.0)


def test_traffic_update_inconsistent_with_telemetry_rejected() -> None:
    with pytest.raises(ValueError, match="signal_id"):
        TrafficEvent(
            type=EventType.TRAFFIC_UPDATE, signal_id="B0", sim_time=10.0, telemetry=telemetry()
        )
    with pytest.raises(ValueError, match="sim_time"):
        TrafficEvent(
            type=EventType.TRAFFIC_UPDATE, signal_id="A0", sim_time=11.0, telemetry=telemetry()
        )


def test_emergency_dispatch_factory() -> None:
    event = TrafficEvent.emergency_dispatch(
        vehicle_id="amb1", origin_edge="left0A0", severity=3, sim_time=60.0
    )
    assert event.type is EventType.EMERGENCY_DISPATCH
    assert event.vehicle_id == "amb1"
    assert event.target_hospital is None
    assert event.signal_id is None


@pytest.mark.parametrize("missing", ["vehicle_id", "origin_edge"])
def test_emergency_dispatch_requires_vehicle_and_edge(missing: str) -> None:
    kwargs = {"vehicle_id": "amb1", "origin_edge": "left0A0"}
    kwargs[missing] = ""
    with pytest.raises(ValueError, match=missing):
        TrafficEvent.emergency_dispatch(severity=2, sim_time=0.0, **kwargs)


def test_road_incident_requires_edge() -> None:
    event = TrafficEvent.road_incident(origin_edge="A1B1", severity=1, sim_time=5.0)
    assert event.type is EventType.ROAD_INCIDENT
    with pytest.raises(ValueError, match="origin_edge"):
        TrafficEvent(type=EventType.ROAD_INCIDENT, sim_time=5.0, severity=1)


@pytest.mark.parametrize("severity", [0, MAX_SEVERITY])
def test_severity_boundaries_accepted(severity: int) -> None:
    event = TrafficEvent.emergency_dispatch(
        vehicle_id="v", origin_edge="e", severity=severity, sim_time=0.0
    )
    assert event.severity == severity


@pytest.mark.parametrize("severity", [-1, MAX_SEVERITY + 1])
def test_severity_out_of_range_rejected(severity: int) -> None:
    with pytest.raises(ValueError, match="severity"):
        TrafficEvent.emergency_dispatch(
            vehicle_id="v", origin_edge="e", severity=severity, sim_time=0.0
        )


def test_negative_sim_time_rejected() -> None:
    with pytest.raises(ValueError, match="sim_time"):
        TrafficEvent.road_incident(origin_edge="e", severity=1, sim_time=-1.0)


def test_event_is_frozen() -> None:
    event = TrafficEvent.road_incident(origin_edge="e", severity=1, sim_time=0.0)
    with pytest.raises(dataclasses.FrozenInstanceError):
        event.severity = 4  # type: ignore[misc]
