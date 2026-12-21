"""Blackbox tests for the baseline controllers (signals no agent is driving).

Partitions:
- FixedTimeController: time in phase below / at the green time (boundary) / above; the
  last phase wraps to 0; an unknown signal raises KeyError;
- MaxPressureController: a unique best phase; a tie that includes the current phase keeps
  it; a tie without the current phase picks the lowest index; an observation of the wrong
  length raises ValueError. Phase pressure = sum of the observation entries of the phase's
  two movements (observation = current phase, then one pressure per movement).
"""

from __future__ import annotations

import pytest

from signalmind.model import TelemetryRecord
from signalmind.sim import FixedTimeController, MaxPressureController

DIRECTIONS = {"S-S": 0, "N-N": 1, "W-W": 2, "E-E": 3}
PAIRS = [["S-S", "N-N"], ["W-W", "E-E"], ["S-S", "W-W"]]


def tele(phase: int, movement_pressures: list[float], signal_id: str = "A0") -> TelemetryRecord:
    return TelemetryRecord(
        signal_id=signal_id,
        sim_time=0.0,
        current_phase=phase,
        pressure_by_direction=(0, 0, 0, 0),
        queue_by_direction=(0, 0, 0, 0),
        wait_by_direction=(0.0, 0.0, 0.0, 0.0),
        mplight_obs=[float(phase), *movement_pressures],
    )


def test_fixed_time_holds_then_advances_and_wraps() -> None:
    fixed = FixedTimeController({"A0": 3}, green_seconds=10.0)
    assert fixed.choose(tele(1, [0, 0, 0, 0]), time_in_phase=9.0) == 1
    assert fixed.choose(tele(1, [0, 0, 0, 0]), time_in_phase=10.0) == 2
    assert fixed.choose(tele(2, [0, 0, 0, 0]), time_in_phase=12.0) == 0
    with pytest.raises(KeyError):
        fixed.choose(tele(0, [0, 0, 0, 0], signal_id="Z9"), time_in_phase=0.0)


def test_max_pressure_picks_the_best_phase() -> None:
    mp = MaxPressureController(PAIRS, DIRECTIONS)
    # pair scores: [S-S+N-N, W-W+E-E, S-S+W-W] = [3+1, 5+4, 3+5] = [4, 9, 8]
    assert mp.choose(tele(0, [3, 1, 5, 4]), time_in_phase=0.0) == 1


def test_max_pressure_ties() -> None:
    mp = MaxPressureController(PAIRS, DIRECTIONS)
    # scores [2, 2, 2]: current phase 2 is among the best -> keep it
    assert mp.choose(tele(2, [1, 1, 1, 1]), time_in_phase=0.0) == 2
    # scores [1, 4, 4]: current 0 is not best -> lowest best index
    assert mp.choose(tele(0, [0, 1, 3, 1]), time_in_phase=0.0) == 1


def test_max_pressure_rejects_wrong_observation_length() -> None:
    mp = MaxPressureController(PAIRS, DIRECTIONS)
    with pytest.raises(ValueError, match="mplight_obs"):
        mp.choose(tele(0, [1, 2]), time_in_phase=0.0)
