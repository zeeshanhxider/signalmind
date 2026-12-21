"""Turn RESCO's per-signal observation objects into our immutable TelemetryRecord."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from signalmind.model import Direction, TelemetryRecord

# RESCO keys inbound lanes by where traffic comes FROM ("N" = from the north).
_FROM = {Direction.NORTH: "N", Direction.EAST: "E", Direction.SOUTH: "S", Direction.WEST: "W"}
# RESCO names movements by travel direction: traffic from the north travels south ("S-*").
_TRAVEL = {Direction.NORTH: "S", Direction.EAST: "W", Direction.SOUTH: "N", Direction.WEST: "E"}


def build_telemetry(
    signal: Any, obs: Any, sim_time: float, directions: Mapping[str, int]
) -> TelemetryRecord:
    """Build one signal's TelemetryRecord from RESCO's Signal and its MPLight observation.

    Requires: signal has RESCO Signal's ``signal_id``, ``current_phase``,
              ``inbounds_fr_direction`` and an observed ``observation`` (lanes with
              ``queued`` and ``vehicles`` whose items have ``wait``); obs is the signal's
              output of RESCO's ``mplight`` state function (current phase, then one
              pressure per movement, indexed by ``directions``).
    Effects:  none (reads the objects).

    Args:
        signal: RESCO ``Signal`` (called from the simulator thread only).
        obs: the MPLight observation (list or numpy array).
        sim_time: simulation time in seconds.
        directions: movement name (e.g. "S-W") -> index into the pressure part of obs.
    Returns:
        A TelemetryRecord whose per-direction tuples follow Direction order and whose
        mplight_obs is obs unchanged.
    """
    values = [float(v) for v in obs]
    queues: list[int] = []
    waits: list[float] = []
    pressures: list[int] = []
    for d in Direction:
        lanes = signal.inbounds_fr_direction.get(_FROM[d], [])
        lane_objs = [signal.observation.get_lane(lane_id) for lane_id in lanes]
        queues.append(sum(int(lane.queued) for lane in lane_objs))
        waits.append(sum(float(v.wait) for lane in lane_objs for v in lane.vehicles.values()))
        prefix = _TRAVEL[d] + "-"
        pressures.append(
            sum(int(values[1 + i]) for move, i in directions.items() if move.startswith(prefix))
        )
    return TelemetryRecord(
        signal_id=str(signal.signal_id),
        sim_time=sim_time,
        current_phase=int(signal.current_phase),
        pressure_by_direction=tuple(pressures),
        queue_by_direction=tuple(queues),
        wait_by_direction=tuple(waits),
        mplight_obs=tuple(values),
    )
