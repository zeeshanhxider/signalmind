"""TriggerEngine: which triggers does an event fire? Plus EngineRef for hot reload."""

from __future__ import annotations

import threading
from collections.abc import Collection
from os import PathLike

from signalmind.dsl import (
    And,
    Compare,
    Condition,
    Expr,
    LoadResult,
    Not,
    NumberExpr,
    Or,
    PressureExpr,
    Program,
    QueueExpr,
    SeverityExpr,
    Trigger,
    WaitExpr,
    load_policy_file,
)
from signalmind.model import TrafficEvent


class TriggerEngine:
    """Matches events against a loaded policy. Immutable and stateless.

    The engine holds only the (immutable) Program, so ``match`` is a pure function of the
    event: any number of threads may call it at once without a lock. Cooldowns are state,
    so they live in the dispatcher, not here.
    """

    def __init__(self, program: Program) -> None:
        """Create an engine for a program.

        Requires: program came from load_policy without errors.
        Effects:  none.

        Args:
            program: the triggers to match.
        """
        self._program = program

    @property
    def program(self) -> Program:
        """The (immutable) program this engine matches."""
        return self._program

    def match(self, event: TrafficEvent) -> tuple[Trigger, ...]:
        """Return the triggers the event fires, in source order.

        Requires: event is a valid TrafficEvent.
        Effects:  none.

        A trigger fires when its event type equals event.type, its scope is None (any) or
        equals event.signal_id, and its condition is None or evaluates to True on the event.

        Args:
            event: the event.
        Returns:
            The matching triggers (possibly empty), in the order they appear in the policy.
        """
        return tuple(
            t
            for t in self._program.triggers
            if t.event is event.type
            and (t.scope is None or t.scope == event.signal_id)
            and (t.condition is None or evaluate(t.condition, event))
        )


def evaluate(condition: Condition, event: TrafficEvent) -> bool:
    """Evaluate a condition on an event (recursively over the condition tree).

    Requires: condition passed load_policy's checks for event.type (so telemetry
              expressions only appear for TRAFFIC_UPDATE events, which carry telemetry).
    Effects:  none.

    Args:
        condition: the condition.
        event: the event supplying the values.
    Returns:
        The condition's truth value. A telemetry expression on an event without telemetry
        makes its comparison False.
    """
    match condition:
        case Compare(left=left, op=op, right=right):
            a, b = _value(left, event), _value(right, event)
            return a is not None and b is not None and op.apply(a, b)
        case And(left=left, right=right):
            return evaluate(left, event) and evaluate(right, event)
        case Or(left=left, right=right):
            return evaluate(left, event) or evaluate(right, event)
        case Not(operand=operand):
            return not evaluate(operand, event)


def _value(expr: Expr, event: TrafficEvent) -> float | None:
    tele = event.telemetry
    match expr:
        case NumberExpr(value=value):
            return value
        case SeverityExpr():
            return float(event.severity)
        case PressureExpr():
            return None if tele is None else float(tele.total_pressure())
        case QueueExpr(direction=d):
            return None if tele is None else float(tele.queue(d))
        case WaitExpr(direction=d):
            return None if tele is None else tele.wait(d)


class EngineRef:
    """A thread-safe, swappable reference to the current TriggerEngine (hot reload).

    Rep invariant: ``_engine`` is always a TriggerEngine built from a policy without errors.
    Thread safety: ``_lock`` guards the reference; readers get the engine object and then
    use it without the lock, which is safe because engines are immutable. A reload parses
    outside the lock and swaps only on success, so a broken policy never replaces a working
    one.
    """

    def __init__(self, engine: TriggerEngine) -> None:
        """Start with an engine.

        Requires: engine is a TriggerEngine.
        Effects:  none.

        Args:
            engine: the initial engine.
        """
        self._engine = engine
        self._lock = threading.Lock()

    def get(self) -> TriggerEngine:
        """Return the current engine.

        Requires: nothing.
        Effects:  none.

        Returns:
            The engine in use now.
        """
        with self._lock:
            return self._engine

    def reload(
        self,
        path: str | PathLike[str],
        *,
        signals: Collection[str] | None = None,
        hospitals: Collection[str] | None = None,
    ) -> LoadResult:
        """Load a policy file and, if it is valid, make it the current engine.

        Requires: path is a readable file.
        Effects:  if the policy loads without errors, later get() calls return an engine for
                  it; otherwise the current engine is kept.

        Args:
            path: the policy file.
            signals: known signals (see load_policy).
            hospitals: known hospitals (see load_policy).
        Returns:
            The load result (check ``ok`` / ``errors``).
        Raises:
            OSError: if the file cannot be read.
        """
        result = load_policy_file(path, signals=signals, hospitals=hospitals)
        if result.program is not None:
            new = TriggerEngine(result.program)
            with self._lock:
                self._engine = new
        return result
