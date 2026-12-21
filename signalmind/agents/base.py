"""The Agent protocol: one call = wake up, do one job, return."""

from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Protocol

from signalmind.adt import CityGrid
from signalmind.dsl import AgentCall
from signalmind.model import LogEntry, TrafficEvent


@dataclass(frozen=True, slots=True)
class AgentContext:
    """Everything an agent run may use. Created by the dispatcher for one firing.

    Attributes:
        event: the event that fired the trigger.
        call: the trigger's agent call (agent name and DSL arguments).
        grid: the shared CityGrid (thread-safe); agents act only through it.
        log: where to write log entries (thread-safe, e.g. SharedEventLog.append).
        stop: set when the system is shutting down; long-running agents must check it.
    """

    event: TrafficEvent
    call: AgentCall
    grid: CityGrid
    log: Callable[[LogEntry], None]
    stop: threading.Event = field(default_factory=threading.Event)


@dataclass(frozen=True, slots=True)
class AgentResult:
    """What one agent run did.

    Attributes:
        agent: the agent's name.
        acted: True if it changed something (issued an accepted command).
        message: a one-line summary for the log/dashboard.
    """

    agent: str
    acted: bool
    message: str


class Agent(Protocol):
    """An agent woken by a trigger. ``run`` may be called from any worker thread."""

    @property
    def name(self) -> str:
        """The agent's DSL name, e.g. ``"pressure_agent"``."""
        ...

    def run(self, ctx: AgentContext) -> AgentResult:
        """Wake up, do one job, return.

        Requires: ctx.event is an event this agent supports.
        Effects:  may issue commands through ctx.grid and write to ctx.log.

        Args:
            ctx: the firing's context.
        Returns:
            What the run did.
        """
        ...
