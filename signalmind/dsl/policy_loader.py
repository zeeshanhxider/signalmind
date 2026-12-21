"""load_policy: source text -> (Program or None, errors). Never raises on a bad policy."""

from __future__ import annotations

from collections.abc import Collection, Iterator
from dataclasses import dataclass
from os import PathLike
from pathlib import Path
from typing import Any

from antlr4 import CommonTokenStream, InputStream
from antlr4.error.ErrorListener import ErrorListener

from signalmind.dsl.ast import (
    NEAREST_HOSPITAL,
    AgentName,
    And,
    Compare,
    Condition,
    Expr,
    Not,
    Or,
    PressureExpr,
    Program,
    QueueExpr,
    SeverityExpr,
    Trigger,
    WaitExpr,
)
from signalmind.dsl.ast_builder import AstBuilder
from signalmind.dsl.generated.TriggerPolicyLexer import TriggerPolicyLexer
from signalmind.dsl.generated.TriggerPolicyParser import TriggerPolicyParser
from signalmind.model import EventType

#: Which events each agent may run on (it needs that event's data).
AGENT_EVENTS: dict[AgentName, frozenset[EventType]] = {
    AgentName.PRESSURE_AGENT: frozenset({EventType.TRAFFIC_UPDATE}),
    AgentName.EMV_AGENT: frozenset({EventType.EMERGENCY_DISPATCH}),
}
#: The arguments each agent accepts, with their value type.
AGENT_ARGS: dict[AgentName, dict[str, type]] = {
    AgentName.PRESSURE_AGENT: {"min_green": float},
    AgentName.EMV_AGENT: {"target": str},
}
_TELEMETRY_EVENTS = frozenset({EventType.TRAFFIC_UPDATE})
_SEVERITY_EVENTS = frozenset({EventType.EMERGENCY_DISPATCH, EventType.ROAD_INCIDENT})


@dataclass(frozen=True, slots=True)
class PolicyError:
    """One problem in a policy, with its position (1-based line, 0-based column)."""

    line: int
    column: int
    message: str

    def __str__(self) -> str:
        """Format as ``line L:C: message``."""
        return f"line {self.line}:{self.column}: {self.message}"


@dataclass(frozen=True, slots=True)
class LoadResult:
    """The outcome of loading a policy: a program, or the errors that prevented it.

    Rep invariant: exactly one of (program is not None) and (errors is non-empty) holds.
    """

    program: Program | None
    errors: tuple[PolicyError, ...] = ()

    def __post_init__(self) -> None:
        """Check the rep invariant."""
        if (self.program is None) == (not self.errors):
            raise ValueError("a LoadResult has either a program or errors, not both or neither")

    @property
    def ok(self) -> bool:
        """True if the policy loaded without errors."""
        return self.program is not None


class CollectingErrorListener(ErrorListener):  # type: ignore[misc]  # untyped ANTLR base
    """Collects ANTLR lexer/parser errors instead of printing them to stderr."""

    def __init__(self) -> None:
        """Start with no errors."""
        super().__init__()
        self.errors: list[PolicyError] = []

    def syntaxError(  # noqa: N802 (ANTLR's method name)
        self,
        recognizer: Any,
        offendingSymbol: Any,
        line: int,
        column: int,
        msg: str,
        e: Any,  # noqa: N803
    ) -> None:
        """Record one syntax error."""
        self.errors.append(PolicyError(line, column, msg))


def load_policy(
    source: str,
    *,
    signals: Collection[str] | None = None,
    hospitals: Collection[str] | None = None,
) -> LoadResult:
    """Parse and check a trigger policy.

    Requires: nothing (any text is accepted).
    Effects:  none. Never raises for a bad policy: every syntax error, or if there are
              none every semantic error, is returned in the result instead.

    Semantic checks: trigger names are unique; an agent runs only on the events it supports
    (pressure_agent on traffic_update, emv_agent on emergency_dispatch); agent arguments
    are known, not repeated and of the right type (min_green a number >= 0, target a name);
    ``queue``/``wait``/``pressure`` appear only in traffic_update conditions and
    ``severity`` only in emergency_dispatch/road_incident ones; ``at <signal>`` names a
    known signal (if signals is given) and is not used on emergency_dispatch; an emv_agent
    target is nearest_hospital or a known hospital (if hospitals is given). Negative
    cooldowns cannot be written (the grammar has no minus sign) and are syntax errors. A
    condition nested too deeply for the recursive parser is reported as an error too.

    Args:
        source: the policy text.
        signals: known signal ids, for checking ``at`` clauses (None: not checked).
        hospitals: known hospital junctions, for checking emv_agent targets (None: not
            checked).
    Returns:
        LoadResult(program, ()) if the policy is valid, else LoadResult(None, errors).
    """
    listener = CollectingErrorListener()
    lexer = TriggerPolicyLexer(InputStream(source))
    lexer.removeErrorListeners()
    lexer.addErrorListener(listener)
    parser = TriggerPolicyParser(CommonTokenStream(lexer))
    parser.removeErrorListeners()
    parser.addErrorListener(listener)
    try:
        tree = parser.program()
        if listener.errors:
            return LoadResult(None, tuple(listener.errors))
        program = AstBuilder().visitProgram(tree)
        problems = tuple(_check(program, signals, hospitals))
    except RecursionError:  # the parser, builder and checks recurse on nested conditions
        return LoadResult(None, (PolicyError(1, 0, "condition nested too deeply"),))
    if problems:
        return LoadResult(None, problems)
    return LoadResult(program)


def load_policy_file(
    path: str | PathLike[str],
    *,
    signals: Collection[str] | None = None,
    hospitals: Collection[str] | None = None,
) -> LoadResult:
    """Read a ``.tp`` file and load it with load_policy.

    Requires: path is a readable UTF-8 text file.
    Effects:  reads the file.

    Args:
        path: the policy file.
        signals: see load_policy.
        hospitals: see load_policy.
    Returns:
        See load_policy.
    Raises:
        OSError: if the file cannot be read.
    """
    return load_policy(Path(path).read_text(encoding="utf-8"), signals=signals, hospitals=hospitals)


# --- semantic checks ---------------------------------------------------------------------


def _check(
    program: Program, signals: Collection[str] | None, hospitals: Collection[str] | None
) -> Iterator[PolicyError]:
    seen: set[str] = set()
    for t in program.triggers:

        def err(message: str, t: Trigger = t) -> PolicyError:
            return PolicyError(t.line, t.column, f'trigger "{t.name}": {message}')

        if t.name in seen:
            yield err("duplicate trigger name")
        seen.add(t.name)

        if t.scope is not None:
            if t.event is EventType.EMERGENCY_DISPATCH:
                yield err("'at <signal>' is not allowed on emergency_dispatch (use 'at any')")
            elif signals is not None and t.scope not in signals:
                yield err(f"unknown signal {t.scope!r} in 'at'")

        agent = t.call.agent
        if t.event not in AGENT_EVENTS[agent]:
            allowed = ", ".join(sorted(e.value for e in AGENT_EVENTS[agent]))
            yield err(f"{agent.value} cannot run on {t.event.value} (only on {allowed})")

        names: set[str] = set()
        for arg in t.call.args:
            expected = AGENT_ARGS[agent].get(arg.name)
            if arg.name in names:
                yield err(f"duplicate argument {arg.name!r}")
            names.add(arg.name)
            if expected is None:
                known = ", ".join(sorted(AGENT_ARGS[agent])) or "none"
                yield err(f"unknown argument {arg.name!r} for {agent.value} (known: {known})")
            elif expected is float and not isinstance(arg.value, float):
                yield err(f"{arg.name} must be a number, got {arg.value!r}")
            elif expected is float and isinstance(arg.value, float) and arg.value < 0:
                yield err(f"{arg.name} must be >= 0, got {arg.value:g}")
            elif expected is str and not isinstance(arg.value, str):
                yield err(f"{arg.name} must be a name, got {arg.value!r}")
            elif (
                arg.name == "target"
                and hospitals is not None
                and arg.value != NEAREST_HOSPITAL
                and arg.value not in hospitals
            ):
                yield err(f"unknown hospital {arg.value!r} (use {NEAREST_HOSPITAL} or one of "
                          f"{', '.join(sorted(hospitals))})")  # fmt: skip

        if t.condition is not None:
            for expr in _exprs(t.condition):
                if isinstance(expr, QueueExpr | WaitExpr | PressureExpr):
                    if t.event not in _TELEMETRY_EVENTS:
                        word = {QueueExpr: "queue", WaitExpr: "wait", PressureExpr: "pressure"}[
                            type(expr)
                        ]
                        yield err(f"{word} is only available in traffic_update conditions")
                elif isinstance(expr, SeverityExpr) and t.event not in _SEVERITY_EVENTS:
                    yield err("severity is only available in emergency_dispatch and "
                              "road_incident conditions")  # fmt: skip


def _exprs(condition: Condition) -> Iterator[Expr]:
    match condition:
        case Compare(left=left, right=right):
            yield left
            yield right
        case And(left=left, right=right) | Or(left=left, right=right):
            yield from _exprs(left)
            yield from _exprs(right)
        case Not(operand=operand):
            yield from _exprs(operand)
