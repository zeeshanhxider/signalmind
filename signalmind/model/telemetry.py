"""TelemetryRecord: one intersection's measurements at one control step."""

from __future__ import annotations

from dataclasses import dataclass

from signalmind.model import _checks
from signalmind.model.direction import Direction

_N = len(Direction)


@dataclass(frozen=True, slots=True)
class TelemetryRecord:
    """An immutable snapshot of one signalised intersection at one simulation time.

    Built by the simulator thread each control step and shared, unchanged, with the
    dispatcher and agents. Because it is frozen and every sequence is copied into a tuple,
    no reader can change what another reader sees.

    Rep invariant:
        signal_id is non-blank; sim_time is finite and >= 0; current_phase >= 0;
        pressure_by_direction, queue_by_direction and wait_by_direction each have exactly
        one entry per Direction (NORTH, EAST, SOUTH, WEST); queues and waits are >= 0
        (pressure may be negative: more queued downstream than upstream); mplight_obs is
        non-empty and finite.

    Attributes:
        signal_id: SUMO traffic-light id, e.g. ``"B1"``.
        sim_time: simulation time in seconds.
        current_phase: index of the green phase being shown.
        pressure_by_direction: incoming minus outgoing queued vehicles per approach.
        queue_by_direction: halted vehicles per approach.
        wait_by_direction: accumulated waiting time (s) per approach.
        mplight_obs: the exact observation vector the trained MPLight model expects
            (current phase followed by the pressure of each of the 12 movements).
    """

    signal_id: str
    sim_time: float
    current_phase: int
    pressure_by_direction: tuple[int, ...]
    queue_by_direction: tuple[int, ...]
    wait_by_direction: tuple[float, ...]
    mplight_obs: tuple[float, ...]

    def __post_init__(self) -> None:
        """Copy every sequence argument into a tuple and check the rep invariant.

        Requires: nothing (any argument is checked).
        Effects:  replaces list arguments with tuple copies, so later changes to the
                  caller's lists cannot reach this record.

        Raises:
            ValueError: if a value breaks the rep invariant.
            TypeError: if a value has the wrong type (e.g. a string given as a sequence,
                a bool or float in an int tuple).
        """
        _checks.text("signal_id", self.signal_id)
        setattr_ = object.__setattr__
        setattr_(self, "sim_time", _checks.finite_non_negative("sim_time", self.sim_time))
        setattr_(
            self, "current_phase", _checks.non_negative_int("current_phase", self.current_phase)
        )
        setattr_(
            self,
            "pressure_by_direction",
            _checks.int_tuple("pressure_by_direction", self.pressure_by_direction, length=_N),
        )
        setattr_(
            self,
            "queue_by_direction",
            _checks.int_tuple(
                "queue_by_direction", self.queue_by_direction, length=_N, non_negative=True
            ),
        )
        setattr_(
            self,
            "wait_by_direction",
            _checks.float_tuple(
                "wait_by_direction", self.wait_by_direction, length=_N, non_negative=True
            ),
        )
        setattr_(
            self,
            "mplight_obs",
            _checks.float_tuple("mplight_obs", self.mplight_obs, non_empty=True),
        )

    def total_pressure(self) -> int:
        """Return the intersection's total pressure.

        Requires: nothing.
        Effects:  none.

        Returns:
            The sum of pressure_by_direction (may be negative).
        """
        return sum(self.pressure_by_direction)

    def pressure(self, direction: Direction) -> int:
        """Return the pressure on one approach.

        Requires: direction is a Direction.
        Effects:  none.

        Args:
            direction: the approach.
        Returns:
            pressure_by_direction for that approach.
        """
        return self.pressure_by_direction[direction.value]

    def queue(self, direction: Direction) -> int:
        """Return the number of halted vehicles on one approach.

        Requires: direction is a Direction.
        Effects:  none.

        Args:
            direction: the approach.
        Returns:
            queue_by_direction for that approach.
        """
        return self.queue_by_direction[direction.value]

    def wait(self, direction: Direction) -> float:
        """Return the accumulated waiting time on one approach.

        Requires: direction is a Direction.
        Effects:  none.

        Args:
            direction: the approach.
        Returns:
            wait_by_direction for that approach, in seconds.
        """
        return self.wait_by_direction[direction.value]
