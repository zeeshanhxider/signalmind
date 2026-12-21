"""Message-passing channels between threads.

``EventBus`` carries ``TrafficEvent`` values from the simulator thread to the dispatcher.
``CommandBus`` carries ``IssuedCommand`` envelopes from agents (via CityGrid) to the
simulator thread, the only thread that talks to SUMO. Both wrap ``queue.Queue``, which
does its own locking, and carry only immutable values, so producers and consumers need no
further synchronisation.
"""

from __future__ import annotations

import queue
import threading

from signalmind.model import IssuedCommand, TrafficEvent

_CLOSE = object()  # sentinel put on the EventBus queue by close()


class EventBus:
    """A thread-safe FIFO of TrafficEvent from the simulator to the dispatcher, closable.

    Abstraction function: the events published but not yet taken, oldest first, plus
    whether the producer has finished (closed).
    Rep invariant: the queue holds TrafficEvent objects and, once closing, exactly one
    close sentinel after them; no event is accepted after close().
    Thread safety: any thread may call any method. ``_lock`` makes "is it closing? then put"
    one atomic step, so no event can slip in after the sentinel.
    """

    def __init__(self) -> None:
        """Create an empty, open bus."""
        self._queue: queue.Queue[object] = queue.Queue()
        self._lock = threading.Lock()
        self._closing = False
        self._closed = False

    def put(self, event: TrafficEvent) -> None:
        """Publish an event.

        Requires: event is a TrafficEvent; close() has not been called.
        Effects:  event becomes the newest pending event.

        Args:
            event: the event.
        Raises:
            TypeError: if event is not a TrafficEvent.
            RuntimeError: if the bus is closed.
        """
        if not isinstance(event, TrafficEvent):
            raise TypeError(f"EventBus only carries TrafficEvent, got {event!r}")
        with self._lock:
            if self._closing:
                raise RuntimeError("EventBus is closed")
            self._queue.put(event)

    def close(self) -> None:
        """Mark the end of the stream; events already published are still delivered.

        Requires: nothing (closing twice is harmless).
        Effects:  no further events are accepted; after the pending events, get() reports
                  the bus closed.
        """
        with self._lock:
            if not self._closing:
                self._closing = True
                self._queue.put(_CLOSE)

    def get(self, timeout: float | None = None) -> TrafficEvent | None:
        """Take the oldest pending event, waiting up to timeout seconds.

        Requires: timeout is None (wait forever) or >= 0. One consumer thread.
        Effects:  removes the returned event. When the close sentinel is reached, is_closed
                  becomes True.

        Args:
            timeout: maximum seconds to wait.
        Returns:
            The oldest event, or None on timeout or once the bus is closed.
        """
        if self._closed:
            return None
        try:
            item = self._queue.get(timeout=timeout)
        except queue.Empty:
            return None
        if item is _CLOSE:
            self._closed = True
            return None
        assert isinstance(item, TrafficEvent)
        return item

    @property
    def is_closed(self) -> bool:
        """True once the consumer has taken every event published before close()."""
        return self._closed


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
