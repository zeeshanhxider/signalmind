"""Blackbox tests for IntersectionState (mutable ADT).

Partitions and boundaries (n = number of phases):
- construction: n = 1 (boundary) / n = 0; initial phase 0 / n-1 / n; since negative;
- set_phase: phase -1 / 0 / n-1 / n; same phase keeps ``since``; new phase moves ``since``;
  time going backwards rejected; while PREEMPTED → returns False, state unchanged;
- preempt: from NORMAL → PREEMPTED held by the vehicle, phase set; by the same vehicle
  again → phase updated; by another vehicle while held → False, unchanged;
- release: by the holding vehicle → NORMAL; by the wrong vehicle → False, still held;
  when not held → False;
- snapshot: a frozen copy; later changes to the state do not change it.
"""

from __future__ import annotations

import dataclasses

import pytest

from signalmind.adt import IntersectionState, Mode


def test_construction_boundaries() -> None:
    assert IntersectionState(num_phases=1).phase == 0
    assert IntersectionState(num_phases=8, phase=7).phase == 7
    with pytest.raises(ValueError, match="num_phases"):
        IntersectionState(num_phases=0)
    with pytest.raises(ValueError, match="phase"):
        IntersectionState(num_phases=8, phase=8)
    with pytest.raises(ValueError, match="since"):
        IntersectionState(num_phases=8, since=-1.0)


@pytest.mark.parametrize("phase", [0, 7])
def test_set_phase_valid_boundaries(phase: int) -> None:
    state = IntersectionState(num_phases=8, phase=3)
    assert state.set_phase(phase, now=10.0) is True
    assert state.phase == phase
    assert state.since == 10.0


@pytest.mark.parametrize("phase", [-1, 8])
def test_set_phase_out_of_range_rejected(phase: int) -> None:
    state = IntersectionState(num_phases=8)
    with pytest.raises(ValueError, match="phase"):
        state.set_phase(phase, now=1.0)
    assert state.phase == 0


def test_same_phase_keeps_since_and_time_cannot_go_back() -> None:
    state = IntersectionState(num_phases=8, phase=2, since=5.0)
    assert state.set_phase(2, now=20.0) is True
    assert state.since == 5.0
    with pytest.raises(ValueError, match="now"):
        state.set_phase(3, now=4.0)


def test_hold_then_release() -> None:
    state = IntersectionState(num_phases=8)
    assert state.preempt(4, "amb1", now=30.0) is True
    assert (state.mode, state.held_by, state.phase) == (Mode.PREEMPTED, "amb1", 4)
    assert state.set_phase(1, now=31.0) is False
    assert state.phase == 4
    assert state.preempt(5, "amb1", now=32.0) is True
    assert state.phase == 5
    assert state.release("amb1", now=40.0) is True
    assert (state.mode, state.held_by) == (Mode.NORMAL, None)
    assert state.set_phase(1, now=41.0) is True


def test_release_or_preempt_by_wrong_vehicle() -> None:
    state = IntersectionState(num_phases=8)
    assert state.release("amb1", now=1.0) is False
    state.preempt(4, "amb1", now=2.0)
    assert state.release("amb2", now=3.0) is False
    assert state.preempt(6, "amb2", now=3.0) is False
    assert (state.held_by, state.phase) == ("amb1", 4)


def test_snapshot_is_frozen_copy() -> None:
    state = IntersectionState(num_phases=8)
    snap = state.snapshot()
    state.preempt(3, "amb1", now=1.0)
    assert (snap.phase, snap.mode, snap.held_by) == (0, Mode.NORMAL, None)
    with pytest.raises(dataclasses.FrozenInstanceError):
        snap.phase = 2  # type: ignore[misc]
