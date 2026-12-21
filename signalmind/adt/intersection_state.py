"""IntersectionState: the controller's view of one traffic light (a mutable ADT)."""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum


class Mode(Enum):
    """Whether a signal is under normal control or held for an emergency vehicle."""

    NORMAL = "normal"
    PREEMPTED = "preempted"


@dataclass(frozen=True, slots=True)
class IntersectionSnapshot:
    """An immutable copy of an IntersectionState at one moment (safe to hand out)."""

    phase: int
    num_phases: int
    mode: Mode
    held_by: str | None
    since: float


class IntersectionState:
    """One traffic light as the controller believes it to be.

    Abstraction function:
        AF(phase, num_phases, mode, held_by, since) = a SUMO traffic light with num_phases
        green phases, showing green phase ``phase`` since simulation time ``since``, and, if
        mode is PREEMPTED, held on that phase for emergency vehicle ``held_by``.

    Rep invariant:
        num_phases >= 1; 0 <= phase < num_phases; mode is PREEMPTED if and only if held_by is
        not None (and held_by is then non-blank); since is finite and >= 0.

    Safety from rep exposure:
        all fields are private and immutable values (int, float, str, Enum); getters return
        them directly, and ``snapshot()`` returns a frozen copy.

    Not thread-safe by itself: CityGrid guards every IntersectionState with its lock.
    """

    def __init__(self, num_phases: int, phase: int = 0, since: float = 0.0) -> None:
        """Create a signal in NORMAL mode.

        Requires: nothing (arguments are checked).
        Effects:  creates a state showing ``phase`` since ``since``.

        Args:
            num_phases: number of green phases (>= 1).
            phase: initial phase (0 <= phase < num_phases).
            since: time the phase started (>= 0).
        Raises:
            ValueError: if an argument breaks the rep invariant.
        """
        if num_phases < 1:
            raise ValueError(f"num_phases must be >= 1, got {num_phases}")
        if not 0 <= phase < num_phases:
            raise ValueError(f"phase must be in [0, {num_phases}), got {phase}")
        if not math.isfinite(since) or since < 0:
            raise ValueError(f"since must be finite and >= 0, got {since}")
        self._num_phases = num_phases
        self._phase = phase
        self._mode = Mode.NORMAL
        self._held_by: str | None = None
        self._since = float(since)
        self._check_rep()

    def _check_rep(self) -> None:
        assert self._num_phases >= 1, "num_phases >= 1"
        assert 0 <= self._phase < self._num_phases, "0 <= phase < num_phases"
        assert (self._mode is Mode.PREEMPTED) == (self._held_by is not None), (
            "PREEMPTED iff held_by is not None"
        )
        assert self._held_by is None or self._held_by.strip() != "", "held_by non-blank"
        assert math.isfinite(self._since) and self._since >= 0, "since >= 0"

    # --- observers -----------------------------------------------------------------------

    @property
    def phase(self) -> int:
        """The green phase being shown."""
        self._check_rep()
        return self._phase

    @property
    def num_phases(self) -> int:
        """The number of green phases."""
        self._check_rep()
        return self._num_phases

    @property
    def mode(self) -> Mode:
        """NORMAL or PREEMPTED."""
        self._check_rep()
        return self._mode

    @property
    def held_by(self) -> str | None:
        """The emergency vehicle holding this signal, or None."""
        self._check_rep()
        return self._held_by

    @property
    def since(self) -> float:
        """Simulation time at which the current phase started."""
        self._check_rep()
        return self._since

    def snapshot(self) -> IntersectionSnapshot:
        """Return a frozen copy of the current state.

        Requires: nothing.
        Effects:  none.

        Returns:
            An IntersectionSnapshot equal to this state now; later changes do not affect it.
        """
        self._check_rep()
        snap = IntersectionSnapshot(
            self._phase, self._num_phases, self._mode, self._held_by, self._since
        )
        self._check_rep()
        return snap

    # --- mutators ------------------------------------------------------------------------

    def _move_to(self, phase: int, now: float) -> None:
        if not 0 <= phase < self._num_phases:
            raise ValueError(f"phase must be in [0, {self._num_phases}), got {phase}")
        if not math.isfinite(now) or now < self._since:
            raise ValueError(f"now must be finite and >= since ({self._since}), got {now}")
        if phase != self._phase:
            self._phase = phase
            self._since = float(now)

    def set_phase(self, phase: int, now: float) -> bool:
        """Switch to a phase under normal control.

        Requires: 0 <= phase < num_phases; now >= since.
        Effects:  if PREEMPTED, nothing changes and returns False. Otherwise the signal shows
                  ``phase`` (``since`` becomes now if the phase changed) and returns True.

        Args:
            phase: the green phase to show.
            now: current simulation time.
        Returns:
            True if the signal is under normal control (and now shows phase).
        Raises:
            ValueError: if phase or now violates the precondition.
        """
        self._check_rep()
        if self._mode is Mode.PREEMPTED:
            return False
        self._move_to(phase, now)
        self._check_rep()
        return True

    def preempt(self, phase: int, vehicle_id: str, now: float) -> bool:
        """Hold the signal on a phase for an emergency vehicle.

        Requires: 0 <= phase < num_phases; vehicle_id non-blank; now >= since.
        Effects:  if held by a different vehicle, nothing changes and returns False. Otherwise
                  the signal is PREEMPTED, held by vehicle_id, showing phase; returns True.

        Args:
            phase: the phase that serves the vehicle's approach.
            vehicle_id: the emergency vehicle.
            now: current simulation time.
        Returns:
            True if the signal is now held for vehicle_id on phase.
        Raises:
            ValueError: if an argument violates the precondition.
        """
        self._check_rep()
        if not vehicle_id.strip():
            raise ValueError("vehicle_id must be non-blank")
        if self._held_by is not None and self._held_by != vehicle_id:
            return False
        self._move_to(phase, now)
        self._mode = Mode.PREEMPTED
        self._held_by = vehicle_id
        self._check_rep()
        return True

    def release(self, vehicle_id: str, now: float) -> bool:
        """Release a hold.

        Requires: now >= since.
        Effects:  if held by vehicle_id, returns to NORMAL (same phase) and returns True;
                  otherwise nothing changes and returns False.

        Args:
            vehicle_id: the vehicle releasing its hold.
            now: current simulation time (checked, not stored: the phase does not change).
        Returns:
            True if a hold by vehicle_id was released.
        Raises:
            ValueError: if now < since.
        """
        self._check_rep()
        if not math.isfinite(now) or now < self._since:
            raise ValueError(f"now must be finite and >= since ({self._since}), got {now}")
        if self._held_by != vehicle_id:
            return False
        self._mode = Mode.NORMAL
        self._held_by = None
        self._check_rep()
        return True
