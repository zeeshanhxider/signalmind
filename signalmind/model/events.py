"""TrafficEvent: what the simulator publishes on the event bus."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from signalmind.model import _checks
from signalmind.model.telemetry import TelemetryRecord

#: Highest emergency/incident severity (0 = none, 5 = most serious).
MAX_SEVERITY = 5


class EventType(Enum):
    """The kinds of event a trigger policy can react to (``on traffic_update`` etc.)."""

    TRAFFIC_UPDATE = "traffic_update"
    EMERGENCY_DISPATCH = "emergency_dispatch"
    ROAD_INCIDENT = "road_incident"


@dataclass(frozen=True, slots=True)
class TrafficEvent:
    """An immutable event published by the simulator thread.

    Use the factory class methods; each event type needs different fields.

    Rep invariant:
        sim_time is finite and >= 0; 0 <= severity <= MAX_SEVERITY; every optional string
        is None or non-blank; and, by type:
        TRAFFIC_UPDATE has telemetry, with signal_id == telemetry.signal_id and
        sim_time == telemetry.sim_time;
        EMERGENCY_DISPATCH has vehicle_id and origin_edge and no telemetry;
        ROAD_INCIDENT has origin_edge (the affected road) and no telemetry.

    Attributes:
        type: which kind of event this is.
        sim_time: simulation time in seconds.
        signal_id: the intersection concerned, if any.
        telemetry: the intersection's measurements (TRAFFIC_UPDATE only).
        severity: 0..MAX_SEVERITY (EMERGENCY_DISPATCH, ROAD_INCIDENT).
        vehicle_id: the emergency vehicle (EMERGENCY_DISPATCH).
        origin_edge: the SUMO edge where the vehicle entered or the incident is.
        target_hospital: destination junction, if fixed at dispatch time.
    """

    type: EventType
    sim_time: float
    signal_id: str | None = None
    telemetry: TelemetryRecord | None = None
    severity: int = 0
    vehicle_id: str | None = None
    origin_edge: str | None = None
    target_hospital: str | None = None

    def __post_init__(self) -> None:
        """Check the rep invariant.

        Requires: nothing.
        Effects:  none beyond normalising sim_time to a float.

        Raises:
            ValueError: if the fields break the rep invariant for this event type.
            TypeError: if a field has the wrong type.
        """
        if not isinstance(self.type, EventType):
            raise TypeError(f"type must be an EventType, got {self.type!r}")
        object.__setattr__(self, "sim_time", _checks.finite_non_negative("sim_time", self.sim_time))
        object.__setattr__(self, "severity", _checks.non_negative_int("severity", self.severity))
        if self.severity > MAX_SEVERITY:
            raise ValueError(f"severity must be <= {MAX_SEVERITY}, got {self.severity}")
        for name in ("signal_id", "vehicle_id", "origin_edge", "target_hospital"):
            _checks.optional_text(name, getattr(self, name))

        if self.type is EventType.TRAFFIC_UPDATE:
            if self.telemetry is None:
                raise ValueError("a TRAFFIC_UPDATE event needs telemetry")
            if self.signal_id != self.telemetry.signal_id:
                raise ValueError("signal_id must match telemetry.signal_id")
            if self.sim_time != self.telemetry.sim_time:
                raise ValueError("sim_time must match telemetry.sim_time")
            return
        if self.telemetry is not None:
            raise ValueError(f"a {self.type.name} event carries no telemetry")
        if self.type is EventType.EMERGENCY_DISPATCH and self.vehicle_id is None:
            raise ValueError("an EMERGENCY_DISPATCH event needs vehicle_id")
        if self.origin_edge is None:
            raise ValueError(f"a {self.type.name} event needs origin_edge")

    @classmethod
    def traffic_update(cls, telemetry: TelemetryRecord) -> TrafficEvent:
        """Make the event that reports one intersection's latest telemetry.

        Requires: telemetry is a valid TelemetryRecord.
        Effects:  none.

        Args:
            telemetry: the measurements to publish.
        Returns:
            A TRAFFIC_UPDATE event with the telemetry's signal_id and sim_time.
        """
        return cls(
            type=EventType.TRAFFIC_UPDATE,
            sim_time=telemetry.sim_time,
            signal_id=telemetry.signal_id,
            telemetry=telemetry,
        )

    @classmethod
    def emergency_dispatch(
        cls,
        *,
        vehicle_id: str,
        origin_edge: str,
        severity: int,
        sim_time: float,
        target_hospital: str | None = None,
    ) -> TrafficEvent:
        """Make the event that reports an emergency vehicle entering the network.

        Requires: arguments satisfy the rep invariant.
        Effects:  none.

        Args:
            vehicle_id: SUMO id of the emergency vehicle.
            origin_edge: edge where it entered.
            severity: 0..MAX_SEVERITY.
            sim_time: simulation time in seconds.
            target_hospital: destination junction, or None to let the agent choose.
        Returns:
            An EMERGENCY_DISPATCH event.
        Raises:
            ValueError: if an argument breaks the rep invariant.
        """
        return cls(
            type=EventType.EMERGENCY_DISPATCH,
            sim_time=sim_time,
            severity=severity,
            vehicle_id=vehicle_id,
            origin_edge=origin_edge,
            target_hospital=target_hospital,
        )

    @classmethod
    def road_incident(
        cls, *, origin_edge: str, severity: int, sim_time: float, signal_id: str | None = None
    ) -> TrafficEvent:
        """Make the event that reports an incident on a road.

        Requires: arguments satisfy the rep invariant.
        Effects:  none.

        Args:
            origin_edge: the affected SUMO edge.
            severity: 0..MAX_SEVERITY.
            sim_time: simulation time in seconds.
            signal_id: the nearest intersection, if known.
        Returns:
            A ROAD_INCIDENT event.
        Raises:
            ValueError: if an argument breaks the rep invariant.
        """
        return cls(
            type=EventType.ROAD_INCIDENT,
            sim_time=sim_time,
            severity=severity,
            origin_edge=origin_edge,
            signal_id=signal_id,
        )
