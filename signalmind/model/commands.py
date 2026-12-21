"""The command hierarchy: what agents ask the simulator to do.

``Command`` is a closed union of five frozen dataclasses. Code that handles commands
dispatches on them with ``match`` and ends with ``assert_never``, so mypy reports any
command type a handler forgets (see ``describe_command``).

A command says *what* to do. ``IssuedCommand`` adds *where* (the signal, for signal
commands) and *who* asked: that envelope is what travels on the CommandBus.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TypeAlias, assert_never

from signalmind.model import _checks


@dataclass(frozen=True, slots=True)
class SetPhase:
    """Switch a signal to a green phase and keep it at least ``min_seconds``.

    Rep invariant: phase_index >= 0; min_seconds is finite and >= 0.
    """

    phase_index: int
    min_seconds: float

    def __post_init__(self) -> None:
        """Check the rep invariant; raise ValueError/TypeError naming the bad field."""
        object.__setattr__(
            self, "phase_index", _checks.non_negative_int("phase_index", self.phase_index)
        )
        object.__setattr__(
            self, "min_seconds", _checks.finite_non_negative("min_seconds", self.min_seconds)
        )


@dataclass(frozen=True, slots=True)
class Preempt:
    """Hold a signal on ``phase_index`` for emergency vehicle ``vehicle_id``.

    Rep invariant: phase_index >= 0; vehicle_id is non-blank.
    """

    phase_index: int
    vehicle_id: str

    def __post_init__(self) -> None:
        """Check the rep invariant; raise ValueError/TypeError naming the bad field."""
        object.__setattr__(
            self, "phase_index", _checks.non_negative_int("phase_index", self.phase_index)
        )
        _checks.text("vehicle_id", self.vehicle_id)


@dataclass(frozen=True, slots=True)
class ReleasePreemption:
    """Release a signal held for emergency vehicle ``vehicle_id``.

    Rep invariant: vehicle_id is non-blank.
    """

    vehicle_id: str

    def __post_init__(self) -> None:
        """Check the rep invariant; raise ValueError naming the bad field."""
        _checks.text("vehicle_id", self.vehicle_id)


@dataclass(frozen=True, slots=True)
class Reroute:
    """Give vehicle ``vehicle_id`` a new route: the SUMO edges it must follow.

    Rep invariant: vehicle_id is non-blank; edges is a non-empty tuple of non-blank names.
    """

    vehicle_id: str
    edges: tuple[str, ...]

    def __post_init__(self) -> None:
        """Copy edges into a tuple and check the rep invariant."""
        _checks.text("vehicle_id", self.vehicle_id)
        object.__setattr__(self, "edges", _checks.text_tuple("edges", self.edges))


@dataclass(frozen=True, slots=True)
class Alert:
    """A message for the operator's dashboard.

    Rep invariant: message is non-blank and has no surrounding whitespace.
    """

    message: str

    def __post_init__(self) -> None:
        """Strip the message and check it is not blank."""
        object.__setattr__(self, "message", _checks.text("message", self.message).strip())


#: Every command an agent can issue.
Command: TypeAlias = SetPhase | Preempt | ReleasePreemption | Reroute | Alert


def targets_signal(command: Command) -> bool:
    """Tell whether a command acts on one traffic signal.

    Requires: command is a Command.
    Effects:  none.

    Args:
        command: the command.
    Returns:
        True for SetPhase, Preempt and ReleasePreemption; False for Reroute and Alert.
    """
    return isinstance(command, SetPhase | Preempt | ReleasePreemption)


def describe_command(command: Command) -> str:
    """Describe a command in one line for logs and the dashboard.

    Requires: command is a Command.
    Effects:  none.

    Args:
        command: the command.
    Returns:
        A human-readable one-line description that starts with the command's type name.
    """
    match command:
        case SetPhase(phase_index=phase, min_seconds=seconds):
            return f"SetPhase: green phase {phase} for at least {seconds:g} s"
        case Preempt(phase_index=phase, vehicle_id=vehicle):
            return f"Preempt: hold phase {phase} for {vehicle}"
        case ReleasePreemption(vehicle_id=vehicle):
            return f"ReleasePreemption: release hold for {vehicle}"
        case Reroute(vehicle_id=vehicle, edges=edges):
            return f"Reroute: {vehicle} via {' -> '.join(edges)}"
        case Alert(message=message):
            return f"Alert: {message}"
        case _:
            assert_never(command)


@dataclass(frozen=True, slots=True)
class IssuedCommand:
    """A command together with who issued it and, for signal commands, which signal.

    This envelope is what goes on the CommandBus to the simulator thread.

    Rep invariant: command is one of the five Command types; issued_by is non-blank;
    signal_id is a non-blank string if and only if ``targets_signal(command)``, otherwise None.

    Attributes:
        command: what to do.
        issued_by: the agent (or component) that issued it, for the log.
        signal_id: the traffic light it applies to (signal commands only).
    """

    command: Command
    issued_by: str
    signal_id: str | None = None

    def __post_init__(self) -> None:
        """Check the rep invariant; raise TypeError/ValueError naming the bad field."""
        if not isinstance(self.command, SetPhase | Preempt | ReleasePreemption | Reroute | Alert):
            raise TypeError(f"command must be a Command, got {self.command!r}")
        _checks.text("issued_by", self.issued_by)
        if targets_signal(self.command):
            _checks.text("signal_id", self.signal_id)
        elif self.signal_id is not None:
            raise ValueError(
                f"signal_id must be None for {type(self.command).__name__}, got {self.signal_id!r}"
            )
