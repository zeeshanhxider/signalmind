"""Blackbox tests for build_telemetry (RESCO Signal + mplight observation -> TelemetryRecord).

Uses stub objects with the attributes of RESCO's Signal/Observation/Lane/Vehicle, so no
SUMO is started.

Partitions:
- approaches: RESCO keys inbound lanes by where traffic comes from ("N", "E", "S", "W");
  these map to Direction.NORTH..WEST; an approach with no lanes gives 0;
- queue per approach = sum of the approach lanes' ``queued``; wait = sum of the waits of
  the vehicles on those lanes;
- pressure per approach = sum of the observation entries of the movements that enter from
  that approach (traffic from the north travels south: movements "S-*");
- mplight_obs is the observation unchanged; current_phase is the signal's current phase;
  numpy observations are accepted.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from signalmind.model import Direction
from signalmind.sim import build_telemetry

DIRECTIONS = {
    "S-W": 0, "S-S": 1, "S-E": 2, "W-N": 3, "W-W": 4, "W-S": 5,
    "N-E": 6, "N-N": 7, "N-W": 8, "E-S": 9, "E-E": 10, "E-N": 11,
}  # fmt: skip


@dataclass
class Veh:
    wait: float


@dataclass
class Lane:
    queued: int
    vehicles: dict[str, Veh] = field(default_factory=dict)


@dataclass
class Obs:
    lanes: dict[str, Lane]

    def get_lane(self, lane_id: str) -> Lane:
        return self.lanes[lane_id]


@dataclass
class Sig:
    signal_id: str
    current_phase: int
    inbounds_fr_direction: dict[str, list[str]]
    observation: Obs


def signal() -> Sig:
    lanes = {
        "n0": Lane(2, {"v1": Veh(3.0), "v2": Veh(4.0)}),
        "n1": Lane(1, {"v3": Veh(1.5)}),
        "e0": Lane(0),
        "s0": Lane(5, {"v4": Veh(10.0)}),
    }
    return Sig("B1", 3, {"N": ["n0", "n1"], "E": ["e0"], "S": ["s0"]}, Obs(lanes))


def test_builds_record_from_resco_objects() -> None:
    obs = np.asarray([3] + list(range(12)))  # movement i has pressure i
    record = build_telemetry(signal(), obs, sim_time=25.0, directions=DIRECTIONS)
    assert record.signal_id == "B1"
    assert record.sim_time == 25.0
    assert record.current_phase == 3
    assert record.queue(Direction.NORTH) == 3
    assert record.queue(Direction.SOUTH) == 5
    assert record.queue(Direction.WEST) == 0  # no lanes from the west
    assert record.wait(Direction.NORTH) == 8.5
    # from N: S-W, S-S, S-E = 0+1+2; from E: W-* = 3+4+5; from S: N-* = 6+7+8; from W: E-* = 9+10+11
    assert record.pressure_by_direction == (3, 12, 21, 30)
    assert record.mplight_obs == tuple(float(x) for x in obs)
