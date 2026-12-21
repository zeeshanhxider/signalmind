"""Scenario configuration: which network, demand, hospitals and ambulances to simulate."""

from __future__ import annotations

import math
from dataclasses import dataclass
from os import PathLike
from pathlib import Path
from typing import Any

import yaml

from signalmind.model import MAX_SEVERITY
from signalmind.routing import RoadGraph


def _text(name: str, value: Any) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string, got {value!r}")
    return value


@dataclass(frozen=True, slots=True)
class AmbulanceSpec:
    """An emergency vehicle to insert into the simulation.

    Rep invariant: vehicle_id and origin_edge are non-blank; depart is finite and >= 0;
    0 <= severity <= MAX_SEVERITY; hospital is None (nearest) or non-blank.

    Attributes:
        vehicle_id: SUMO vehicle id.
        depart: insertion time in seconds.
        origin_edge: edge where it enters.
        severity: 0..MAX_SEVERITY, passed on in the emergency_dispatch event.
        hospital: destination junction, or None for the nearest hospital.
    """

    vehicle_id: str
    depart: float
    origin_edge: str
    severity: int
    hospital: str | None = None

    def __post_init__(self) -> None:
        """Check the rep invariant; raise ValueError naming the bad field."""
        _text("vehicle_id", self.vehicle_id)
        _text("origin_edge", self.origin_edge)
        if not math.isfinite(self.depart) or self.depart < 0:
            raise ValueError(f"depart must be finite and >= 0, got {self.depart}")
        if isinstance(self.severity, bool) or not 0 <= self.severity <= MAX_SEVERITY:
            raise ValueError(f"severity must be in 0..{MAX_SEVERITY}, got {self.severity}")
        if self.hospital is not None:
            _text("hospital", self.hospital)


@dataclass(frozen=True, slots=True)
class ScenarioConfig:
    """Everything SumoSimulation needs to start a run.

    Rep invariant: network and routes are existing files; end_time is finite and > 0;
    step_length is an int >= 1; hospitals is a non-empty tuple of non-blank junction ids;
    ambulances have distinct vehicle ids.

    Attributes:
        network: SUMO ``.net.xml``.
        routes: SUMO ``.rou.xml`` (background traffic).
        end_time: simulated seconds to run.
        step_length: seconds per control step.
        seed: SUMO random seed (the same seed gives the same traffic).
        use_libsumo: run SUMO in-process (libsumo) instead of over a socket (traci).
        hospitals: hospital junctions.
        ambulances: emergency vehicles to insert.
    """

    network: Path
    routes: Path
    end_time: float
    step_length: int
    seed: int
    use_libsumo: bool
    hospitals: tuple[str, ...]
    ambulances: tuple[AmbulanceSpec, ...] = ()

    def __post_init__(self) -> None:
        """Normalise the collections to tuples and check the rep invariant."""
        for name in ("network", "routes"):
            path = Path(getattr(self, name))
            if not path.is_file():
                raise ValueError(f"{name} file not found: {path}")
            object.__setattr__(self, name, path)
        if not math.isfinite(self.end_time) or self.end_time <= 0:
            raise ValueError(f"end_time must be finite and > 0, got {self.end_time}")
        if isinstance(self.step_length, bool) or not isinstance(self.step_length, int):
            raise ValueError(f"step_length must be an int, got {self.step_length!r}")
        if self.step_length < 1:
            raise ValueError(f"step_length must be >= 1, got {self.step_length}")
        hospitals = tuple(self.hospitals)
        if not hospitals:
            raise ValueError("hospitals must not be empty")
        for h in hospitals:
            _text("hospital", h)
        object.__setattr__(self, "hospitals", hospitals)
        ambulances = tuple(self.ambulances)
        ids = [a.vehicle_id for a in ambulances]
        if len(set(ids)) != len(ids):
            raise ValueError(f"duplicate ambulance vehicle ids: {ids}")
        object.__setattr__(self, "ambulances", ambulances)

    def validate_against(self, graph: RoadGraph) -> None:
        """Check that the scenario fits a road network.

        Requires: nothing.
        Effects:  none.

        Args:
            graph: the network the scenario will run on.
        Raises:
            ValueError: if a hospital is not a junction with a road into it, an ambulance's
                origin_edge is not a road, or an ambulance's hospital is not in hospitals.
        """
        for h in self.hospitals:
            if h not in graph.nodes or not any(e.to_node == h for e in graph.edges.values()):
                raise ValueError(f"hospital {h!r} is not a junction with a road into it")
        for amb in self.ambulances:
            if amb.origin_edge not in graph.edges:
                raise ValueError(f"{amb.vehicle_id}: origin_edge {amb.origin_edge!r} not found")
            if amb.hospital is not None and amb.hospital not in self.hospitals:
                raise ValueError(f"{amb.vehicle_id}: hospital {amb.hospital!r} not in hospitals")


def load_scenario(path: str | PathLike[str]) -> ScenarioConfig:
    """Load a scenario YAML file (see config/city.yaml).

    Requires: path is a readable YAML file with keys network, routes, end_time,
              step_length, seed, use_libsumo, hospitals and optionally ambulances.
    Effects:  reads the file. Relative network/routes paths are resolved against the YAML
              file's folder.

    Args:
        path: the YAML file.
    Returns:
        The validated scenario.
    Raises:
        OSError: if the file cannot be read.
        ValueError: if a key is missing or a value is invalid.
    """
    source = Path(path)
    data = yaml.safe_load(source.read_text())
    if not isinstance(data, dict):
        raise ValueError(f"{source}: expected a mapping at the top level")
    try:
        base = source.parent
        ambulances = tuple(
            AmbulanceSpec(
                vehicle_id=a["id"],
                depart=float(a["depart"]),
                origin_edge=a["origin_edge"],
                severity=a["severity"],
                hospital=a.get("hospital"),
            )
            for a in data.get("ambulances") or ()
        )
        return ScenarioConfig(
            network=(base / data["network"]).resolve(),
            routes=(base / data["routes"]).resolve(),
            end_time=float(data["end_time"]),
            step_length=data["step_length"],
            seed=int(data["seed"]),
            use_libsumo=bool(data["use_libsumo"]),
            hospitals=tuple(data["hospitals"] or ()),
            ambulances=ambulances,
        )
    except KeyError as missing:
        raise ValueError(f"{source}: missing key {missing}") from None
