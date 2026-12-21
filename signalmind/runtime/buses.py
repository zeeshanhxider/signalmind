"""Message-passing channels between threads.

``CommandBus`` carries ``IssuedCommand`` envelopes from agents (via CityGrid) to the
simulator thread, the only thread that talks to SUMO. It wraps ``queue.Queue``, which
does its own locking, so producers and the consumer need no further synchronisation.
"""

from __future__ import annotations

import queue

from signalmind.model import IssuedCommand


class CommandBus:
    """A thread-safe FIFO of IssuedCommand: many producers, one consumer (the simulator).

    Abstraction function: the sequence of commands issued but not yet taken by the
    simulator, oldest first.
    Rep invariant: the queue holds only IssuedCommand objects (checked in ``put``).
    Thread safety: every method may be called from any thread (``queue.Queue`` locks).
    """

    def __init__(self) -> None:
        """Create an empty bus."""
        self._queue: queue.Queue[IssuedCommand] = queue.Queue()

    def put(self, issued: IssuedCommand) -> None:
        """Append a command for the simulator.

        Requires: issued is an IssuedCommand.
        Effects:  issued becomes the newest pending command.

        Args:
            issued: the command envelope.
        Raises:
            TypeError: if issued is not an IssuedCommand.
        """
        if not isinstance(issued, IssuedCommand):
            raise TypeError(f"CommandBus only carries IssuedCommand, got {issued!r}")
        self._queue.put(issued)

    def get(self, timeout: float | None = None) -> IssuedCommand | None:
        """Take the oldest pending command, waiting up to timeout seconds.

        Requires: timeout is None (wait forever) or >= 0.
        Effects:  removes the returned command from the bus.

        Args:
            timeout: maximum seconds to wait.
        Returns:
            The oldest command, or None if none arrived in time.
        """
        try:
            return self._queue.get(timeout=timeout)
        except queue.Empty:
            return None

    def drain(self) -> tuple[IssuedCommand, ...]:
        """Take every pending command without waiting.

        Requires: nothing.
        Effects:  removes the returned commands from the bus.

        Returns:
            The pending commands, oldest first (possibly empty).
        """
        taken: list[IssuedCommand] = []
        while True:
            try:
                taken.append(self._queue.get_nowait())
            except queue.Empty:
                return tuple(taken)
