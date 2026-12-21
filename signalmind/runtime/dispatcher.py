"""TriggerDispatcher: events in, agents out (the bridge between message passing and agents)."""

from __future__ import annotations

import functools
import logging
import threading
from collections.abc import Callable, Mapping
from concurrent.futures import Future, ThreadPoolExecutor

from signalmind.adt import CityGrid
from signalmind.agents import Agent, AgentContext, AgentResult
from signalmind.dsl import AgentName
from signalmind.engine import EngineRef
from signalmind.model import EventType, LogEntry, TrafficEvent
from signalmind.runtime.buses import EventBus
from signalmind.runtime.shared import CooldownTracker, LockedCounter, SharedEventLog

logger = logging.getLogger(__name__)


class TriggerDispatcher(threading.Thread):
    """Takes events from the EventBus, matches them, and runs agents on a thread pool.

    For each event: a TRAFFIC_UPDATE first updates the grid's telemetry; then the current
    engine (read once from the EngineRef, so a hot reload applies from the next event) gives
    the fired triggers; for each one the cooldown is checked and recorded atomically (key =
    trigger name and the event's signal or vehicle), and the trigger's agent is submitted to
    a ThreadPoolExecutor with an AgentContext.

    Shutdown: when the EventBus is closed (the simulation ended) or ``stop`` is set, the loop
    ends, ``stop`` is set so running agents finish, and ``executor.shutdown(wait=True)`` waits
    for them. An agent that raises is logged; it never stops the dispatcher.

    Shared state it touches: the grid (thread-safe), the engine reference (locked), the
    cooldown tracker (locked), the counters (locked), the log (locked). Its own fields are
    used only by its own thread.
    """

    def __init__(
        self,
        events: EventBus,
        grid: CityGrid,
        engine: EngineRef,
        agents: Mapping[AgentName, Agent],
        log: SharedEventLog,
        *,
        max_workers: int = 8,
        stop: threading.Event | None = None,
        on_event: Callable[[TrafficEvent], None] | None = None,
    ) -> None:
        """Prepare the dispatcher; ``start()`` runs it.

        Requires: agents has an entry for every agent the policy can call.
        Effects:  none until started.

        Args:
            events: where events come from.
            grid: the shared CityGrid.
            engine: the swappable trigger engine.
            agents: agent instance per DSL agent name.
            log: the shared log.
            max_workers: size of the agent thread pool.
            stop: set to stop dispatching (also set on shutdown, for running agents).
            on_event: observer called with every event on this thread (e.g. statistics).
        """
        super().__init__(name="trigger-dispatcher", daemon=True)
        self._events = events
        self._grid = grid
        self._engine = engine
        self._agents = dict(agents)
        self._log = log
        self._max_workers = max_workers
        self.stop_event = stop or threading.Event()
        self._on_event = on_event
        self._cooldowns = CooldownTracker()
        #: Events taken from the bus.
        self.events_seen = LockedCounter()
        #: Agent runs submitted.
        self.agents_started = LockedCounter()
        #: Agent runs that finished.
        self.agents_finished = LockedCounter()
        #: Firings suppressed by a cooldown.
        self.skipped_by_cooldown = LockedCounter()

    def run(self) -> None:
        """Dispatch until the EventBus is closed or stop is set, then wait for agents.

        Requires: called by ``start()``.
        Effects:  see the class docstring.
        """
        with ThreadPoolExecutor(self._max_workers, thread_name_prefix="agent") as pool:
            try:
                while not self.stop_event.is_set():
                    event = self._events.get(timeout=0.1)
                    if event is None:
                        if self._events.is_closed:
                            break
                        continue
                    self.events_seen.increment()
                    self._dispatch(event, pool)
            finally:
                self.stop_event.set()
                pool.shutdown(wait=True)

    def _dispatch(self, event: TrafficEvent, pool: ThreadPoolExecutor) -> None:
        if self._on_event is not None:
            self._on_event(event)
        if event.type is EventType.TRAFFIC_UPDATE and event.telemetry is not None:
            self._grid.update_telemetry(event.telemetry)
        for trigger in self._engine.get().match(event):
            agent = self._agents.get(trigger.call.agent)
            if agent is None:
                self._log.append(LogEntry(event.sim_time, "dispatcher",
                                          f"no agent for {trigger.call.agent.value}"))  # fmt: skip
                continue
            target = event.signal_id or event.vehicle_id or "-"
            if not self._cooldowns.try_acquire((trigger.name, target), event.sim_time,
                                               float(trigger.cooldown)):  # fmt: skip
                self.skipped_by_cooldown.increment()
                continue
            ctx = AgentContext(event, trigger.call, self._grid, self._log.append, self.stop_event)
            self.agents_started.increment()
            future = pool.submit(agent.run, ctx)
            future.add_done_callback(
                functools.partial(self._done, event=event, trigger=trigger.name)
            )

    def _done(self, future: Future[AgentResult], *, event: TrafficEvent, trigger: str) -> None:
        self.agents_finished.increment()
        error = future.exception()
        if error is not None:
            logger.error("agent for trigger %s failed: %r", trigger, error)
            self._log.append(LogEntry(event.sim_time, "dispatcher",
                                      f"trigger {trigger!r}: agent failed: {error!r}"))  # fmt: skip
