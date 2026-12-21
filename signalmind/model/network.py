"""Per-step network state for the EmvAgent: where emergency vehicles are, how slow roads are."""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType

from signalmind.model import _checks


@dataclass(frozen=True, slots=True)
class VehicleStatus:
    """Where one tracked vehicle is.

    Rep invariant: vehicle_id and edge_id are non-blank (edge_id may be an internal junction
    edge such as ``":B1_3"`` while the vehicle crosses a junction).
    """

    vehicle_id: str
    edge_id: str
    arrived: bool = False

    def __post_init__(self) -> None:
        """Check the rep invariant."""
        _checks.text("vehicle_id", self.vehicle_id)
        _checks.text("edge_id", self.edge_id)


@dataclass(frozen=True, slots=True)
class NetworkSnapshot:
    """The simulator's view of the road network after one control step.

    Rep invariant: sim_time is finite and >= 0; every travel time is finite and >= 0;
    vehicles maps each id to a VehicleStatus with that id. The mappings are read-only copies.

    Attributes:
        sim_time: simulation time in seconds.
        edge_times: SUMO edge id -> current travel time (s).
        vehicles: tracked (emergency) vehicle id -> where it is.
        ended: True for the last snapshot of a run (the simulation has stopped).
    """

    sim_time: float
    edge_times: Mapping[str, float] = field(default_factory=dict)
    vehicles: Mapping[str, VehicleStatus] = field(default_factory=dict)
    ended: bool = False

    def __post_init__(self) -> None:
        """Copy the mappings into read-only views and check the rep invariant."""
        object.__setattr__(self, "sim_time", _checks.finite_non_negative("sim_time", self.sim_time))
        times = {str(k): float(v) for k, v in self.edge_times.items()}
        for edge, t in times.items():
            if not math.isfinite(t) or t < 0:
                raise ValueError(f"travel time of {edge} must be finite and >= 0, got {t}")
        vehicles = dict(self.vehicles)
        for vid, status in vehicles.items():
            if status.vehicle_id != vid:
                raise ValueError(f"vehicle {vid!r} stored with status for {status.vehicle_id!r}")
        object.__setattr__(self, "edge_times", MappingProxyType(times))
        object.__setattr__(self, "vehicles", MappingProxyType(vehicles))
