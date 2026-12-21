"""Concurrency: EventBus, CommandBus, TriggerDispatcher and SharedEventLog.

``TriggerDispatcher`` lives in ``signalmind.runtime.dispatcher`` and is re-exported here
lazily, because it depends on the agents (which depend on CityGrid, which depends on the
buses in this package).
"""

from typing import Any

from signalmind.runtime.buses import CommandBus, EventBus
from signalmind.runtime.shared import CooldownTracker, LockedCounter, SharedEventLog

__all__ = [
    "CommandBus",
    "CooldownTracker",
    "EventBus",
    "LockedCounter",
    "SharedEventLog",
    "TriggerDispatcher",
]


def __getattr__(name: str) -> Any:
    """Import TriggerDispatcher on first use (avoids an import cycle)."""
    if name == "TriggerDispatcher":
        from signalmind.runtime.dispatcher import TriggerDispatcher

        return TriggerDispatcher
    raise AttributeError(name)
