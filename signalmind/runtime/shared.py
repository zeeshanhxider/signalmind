"""Shared-memory helpers: a locked counter, atomic cooldowns, and the shared event log."""

from __future__ import annotations

import threading
from collections.abc import Hashable

from signalmind.model import EventLog, LogEntry


class LockedCounter:
    """An int counter that many threads may increment.

    Thread safety: the read-modify-write in ``increment`` happens under ``_lock``. Without the
    lock, two threads can read the same value and both write value + 1, losing an update; the
    GIL does not make ``+=`` atomic (see tests/test_concurrency.py and docs/THREAD_SAFETY.md).
    """

    def __init__(self) -> None:
        """Start at 0."""
        self._value = 0
        self._lock = threading.Lock()

    def increment(self, amount: int = 1) -> None:
        """Add amount (atomically).

        Requires: nothing.
        Effects:  value increases by amount.

        Args:
            amount: how much to add.
        """
        with self._lock:
            self._value += amount

    @property
    def value(self) -> int:
        """The current count."""
        with self._lock:
            return self._value


class CooldownTracker:
    """Remembers when each (trigger, target) last fired; decides whether it may fire again.

    Abstraction function: key -> the simulation time it last fired.
    Thread safety: ``try_acquire`` checks and records in one critical section, so of many
    simultaneous attempts for the same key at most one succeeds. Done as two steps ("is it
    allowed?" then "record it"), two threads could both pass the check (race proof 2).
    """

    def __init__(self) -> None:
        """Start with nothing fired."""
        self._last: dict[Hashable, float] = {}
        self._lock = threading.Lock()

    def try_acquire(self, key: Hashable, now: float, cooldown: float) -> bool:
        """Fire if the cooldown has passed, and record it, as one atomic step.

        Requires: cooldown >= 0.
        Effects:  if key never fired, or fired at least cooldown seconds before now, records
                  now as its last firing and returns True; otherwise changes nothing.

        Args:
            key: what the cooldown applies to (the dispatcher uses (trigger name, signal)).
            now: current simulation time.
            cooldown: minimum seconds between firings (0 = no cooldown).
        Returns:
            True if the caller may fire.
        """
        with self._lock:
            last = self._last.get(key)
            if last is not None and now - last < cooldown:
                return False
            self._last[key] = now
            return True


class SharedEventLog:
    """The system log: appended by every agent thread, read by the dashboard.

    Abstraction function: the sequence of entries appended so far, in append order.
    Thread safety: the list is only touched under ``_lock``; readers get immutable copies
    (``snapshot()`` returns an EventLog, ``tail()`` a tuple), never the list itself.
    """

    def __init__(self) -> None:
        """Start empty."""
        self._entries: list[LogEntry] = []
        self._lock = threading.Lock()

    def append(self, entry: LogEntry) -> None:
        """Add an entry at the end.

        Requires: entry is a LogEntry.
        Effects:  entry becomes the last entry.

        Args:
            entry: the entry.
        Raises:
            TypeError: if entry is not a LogEntry.
        """
        if not isinstance(entry, LogEntry):
            raise TypeError(f"SharedEventLog only stores LogEntry, got {entry!r}")
        with self._lock:
            self._entries.append(entry)

    def snapshot(self) -> EventLog:
        """Return an immutable copy of the whole log.

        Requires: nothing.
        Effects:  none.

        Returns:
            An EventLog with every entry so far.
        """
        with self._lock:
            return EventLog(tuple(self._entries))

    def tail(self, n: int) -> tuple[LogEntry, ...]:
        """Return the last n entries (oldest first).

        Requires: n >= 0.
        Effects:  none.

        Args:
            n: how many entries.
        Returns:
            Up to n entries.
        """
        with self._lock:
            return tuple(self._entries[-n:]) if n > 0 else ()

    def __len__(self) -> int:
        """Return the number of entries."""
        with self._lock:
            return len(self._entries)
