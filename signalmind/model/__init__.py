"""Immutable value types.

Telemetry records, traffic events, the command hierarchy, logs and routes. Every type is
a ``@dataclass(frozen=True, slots=True)`` that copies sequence arguments into tuples and
checks its rep invariant in ``__post_init__``, so values can be shared between threads
without locks.
"""

from signalmind.model.commands import (
    Alert,
    Command,
    IssuedCommand,
    Preempt,
    ReleasePreemption,
    Reroute,
    SetPhase,
    describe_command,
    targets_signal,
)
from signalmind.model.direction import Direction
from signalmind.model.events import MAX_SEVERITY, EventType, TrafficEvent
from signalmind.model.log import EventLog, LogEntry
from signalmind.model.route import Route
from signalmind.model.telemetry import TelemetryRecord

__all__ = [
    "MAX_SEVERITY",
    "Alert",
    "Command",
    "Direction",
    "EventLog",
    "EventType",
    "IssuedCommand",
    "LogEntry",
    "Preempt",
    "ReleasePreemption",
    "Reroute",
    "Route",
    "SetPhase",
    "TelemetryRecord",
    "TrafficEvent",
    "describe_command",
    "targets_signal",
]
