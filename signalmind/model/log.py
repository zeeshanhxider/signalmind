"""LogEntry and EventLog: an immutable record of what agents did."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass

from signalmind.model import _checks


@dataclass(frozen=True, slots=True)
class LogEntry:
    """One line of the agent log.

    Rep invariant: sim_time is finite and >= 0; source and message are non-blank;
    signal_id is None or non-blank.

    Attributes:
        sim_time: simulation time in seconds.
        source: the agent or component that wrote it, e.g. ``"pressure_agent"``.
        message: what happened.
        signal_id: the intersection concerned, if any.
    """

    sim_time: float
    source: str
    message: str
    signal_id: str | None = None

    def __post_init__(self) -> None:
        """Check the rep invariant; raise ValueError/TypeError naming the bad field."""
        object.__setattr__(self, "sim_time", _checks.finite_non_negative("sim_time", self.sim_time))
        _checks.text("source", self.source)
        _checks.text("message", self.message)
        _checks.optional_text("signal_id", self.signal_id)


@dataclass(frozen=True, slots=True)
class EventLog:
    """An immutable, ordered log. "Adding" an entry returns a new log.

    Rep invariant: entries is a tuple of LogEntry, in the order they were added.
    """

    entries: tuple[LogEntry, ...] = ()

    def __post_init__(self) -> None:
        """Copy entries into a tuple and check each is a LogEntry."""
        items = tuple(self.entries)
        for item in items:
            if not isinstance(item, LogEntry):
                raise TypeError(f"entries must be LogEntry objects, got {item!r}")
        object.__setattr__(self, "entries", items)

    def with_entry(self, entry: LogEntry) -> EventLog:
        """Return a new log with one more entry at the end.

        Requires: entry is a LogEntry.
        Effects:  none: this log is unchanged.

        Args:
            entry: the entry to append.
        Returns:
            A new EventLog whose entries are this log's entries followed by entry.
        """
        return EventLog(self.entries + (entry,))

    def for_signal(self, signal_id: str) -> tuple[LogEntry, ...]:
        """Return the entries about one intersection, in order.

        Requires: nothing.
        Effects:  none.

        Args:
            signal_id: the intersection.
        Returns:
            The entries whose signal_id equals signal_id.
        """
        return tuple(e for e in self.entries if e.signal_id == signal_id)

    def __len__(self) -> int:
        """Return the number of entries."""
        return len(self.entries)

    def __iter__(self) -> Iterator[LogEntry]:
        """Iterate over the entries in order."""
        return iter(self.entries)
