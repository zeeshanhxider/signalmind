"""Blackbox tests for TelemetryRecord (and the Direction order it relies on).

Partitions and boundaries:
- defensive copying: list arguments become tuples; mutating the caller's list afterwards
  does not change the record;
- immutability: assigning any field raises FrozenInstanceError; no ``__dict__`` (slots);
- signal_id: non-empty / empty;
- sim_time: 0 (boundary) / positive / negative / NaN;
- current_phase: 0 (boundary) / positive / -1;
- per-direction tuples: exactly 4 entries (one per Direction) / 3 / 5; a string is rejected
  even though it is a sequence;
- queue and wait: 0 (boundary) / positive / negative; pressure: negative allowed;
- int tuples: bool and float entries rejected;
- mplight_obs: non-empty / empty / non-finite entry;
- total_pressure: sum including negatives; per-direction accessors use the Direction order;
- numpy inputs (what RESCO returns): ndarrays and numpy scalars are accepted and stored as
  plain Python ints/floats; numpy bools are rejected.
"""

from __future__ import annotations

import dataclasses
import math
from typing import Any

import pytest

from signalmind.model import Direction, TelemetryRecord


def make(**overrides: Any) -> TelemetryRecord:
    fields: dict[str, Any] = {
        "signal_id": "B1",
        "sim_time": 120.0,
        "current_phase": 2,
        "pressure_by_direction": [3, -1, 0, 4],
        "queue_by_direction": [5, 0, 2, 7],
        "wait_by_direction": [12.5, 0.0, 3.0, 40.0],
        "mplight_obs": [2.0] + [1.0] * 12,
    }
    fields.update(overrides)
    return TelemetryRecord(**fields)


def test_list_arguments_are_copied_into_tuples() -> None:
    pressures = [3, -1, 0, 4]
    obs = [2.0] + [1.0] * 12
    record = make(pressure_by_direction=pressures, mplight_obs=obs)
    pressures[0] = 999
    obs.append(5.0)
    assert record.pressure_by_direction == (3, -1, 0, 4)
    assert isinstance(record.queue_by_direction, tuple)
    assert isinstance(record.wait_by_direction, tuple)
    assert len(record.mplight_obs) == 13


def test_fields_are_frozen_and_slotted() -> None:
    record = make()
    with pytest.raises(dataclasses.FrozenInstanceError):
        record.current_phase = 3  # type: ignore[misc]
    assert not hasattr(record, "__dict__")


def test_equal_values_make_equal_hashable_records() -> None:
    assert make() == make()
    assert hash(make()) == hash(make())


@pytest.mark.parametrize("sim_time", [0.0, 3600.0])
def test_valid_sim_time_boundaries(sim_time: float) -> None:
    assert make(sim_time=sim_time).sim_time == sim_time


@pytest.mark.parametrize("sim_time", [-0.5, math.nan, math.inf])
def test_invalid_sim_time_rejected(sim_time: float) -> None:
    with pytest.raises(ValueError, match="sim_time"):
        make(sim_time=sim_time)


def test_empty_signal_id_rejected() -> None:
    with pytest.raises(ValueError, match="signal_id"):
        make(signal_id="")


def test_phase_zero_ok_negative_rejected() -> None:
    assert make(current_phase=0).current_phase == 0
    with pytest.raises(ValueError, match="current_phase"):
        make(current_phase=-1)


@pytest.mark.parametrize("field", ["pressure_by_direction", "queue_by_direction"])
@pytest.mark.parametrize("length", [3, 5])
def test_direction_tuples_need_exactly_four_entries(field: str, length: int) -> None:
    with pytest.raises(ValueError, match=field):
        make(**{field: [0] * length})


def test_wait_tuple_needs_exactly_four_entries() -> None:
    with pytest.raises(ValueError, match="wait_by_direction"):
        make(wait_by_direction=[0.0] * 3)


def test_string_is_not_accepted_as_a_sequence() -> None:
    with pytest.raises(TypeError, match="queue_by_direction"):
        make(queue_by_direction="1234")


def test_negative_queue_or_wait_rejected_but_negative_pressure_allowed() -> None:
    with pytest.raises(ValueError, match="queue_by_direction"):
        make(queue_by_direction=[0, -1, 0, 0])
    with pytest.raises(ValueError, match="wait_by_direction"):
        make(wait_by_direction=[0.0, -0.1, 0.0, 0.0])
    assert make(pressure_by_direction=[-5, -5, -5, -5]).total_pressure() == -20


@pytest.mark.parametrize("bad", [[1, 2, True, 4], [1, 2, 3.5, 4]])
def test_int_tuples_reject_bool_and_float(bad: list[Any]) -> None:
    with pytest.raises(TypeError, match="pressure_by_direction"):
        make(pressure_by_direction=bad)


def test_mplight_obs_must_be_non_empty_and_finite() -> None:
    with pytest.raises(ValueError, match="mplight_obs"):
        make(mplight_obs=[])
    with pytest.raises(ValueError, match="mplight_obs"):
        make(mplight_obs=[1.0, math.nan])


def test_total_pressure_and_direction_accessors() -> None:
    record = make()
    assert record.total_pressure() == 6
    assert [d.name for d in Direction] == ["NORTH", "EAST", "SOUTH", "WEST"]
    assert record.queue(Direction.NORTH) == 5
    assert record.queue(Direction.WEST) == 7
    assert record.wait(Direction.SOUTH) == 3.0
    assert record.pressure(Direction.EAST) == -1


def test_numpy_inputs_from_resco_are_accepted_as_python_values() -> None:
    import numpy as np

    obs = np.asarray([2] + [1] * 12)  # what RESCO's mplight state function returns (int64)
    record = make(
        sim_time=np.float64(5.0),
        current_phase=np.int64(2),
        pressure_by_direction=np.asarray([3, -1, 0, 4]),
        queue_by_direction=[np.int64(5), np.int64(0), np.int64(2), np.int64(7)],
        wait_by_direction=np.asarray([1.5, 0.0, 3.0, 4.0], dtype=np.float32),
        mplight_obs=obs,
    )
    obs[0] = 99
    assert record.mplight_obs[0] == 2.0
    assert all(type(v) is float for v in record.mplight_obs)
    assert all(type(v) is int for v in record.pressure_by_direction)
    assert type(record.current_phase) is int
    assert record.total_pressure() == 6


def test_numpy_bool_entries_rejected() -> None:
    import numpy as np

    with pytest.raises(TypeError, match="queue_by_direction"):
        make(queue_by_direction=np.asarray([True, False, True, False]))
