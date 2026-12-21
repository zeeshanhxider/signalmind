"""The trigger-policy AST: immutable values built from the parse tree by AstBuilder.

Parentheses do not appear in the AST: the tree structure already encodes grouping.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import TypeAlias

from signalmind.model import Direction, EventType

#: The min_green pressure_agent uses when the policy gives none (seconds).
DEFAULT_MIN_GREEN = 10.0
#: The emv_agent target meaning "the nearest hospital by current travel time".
NEAREST_HOSPITAL = "nearest_hospital"


class CompOp(Enum):
    """A comparison operator; ``value`` is its DSL spelling."""

    GT = ">"
    GE = ">="
    LT = "<"
    LE = "<="
    EQ = "=="
    NEQ = "!="

    def apply(self, left: float, right: float) -> bool:
        """Evaluate ``left <op> right``.

        Requires: nothing.
        Effects:  none.

        Args:
            left: left operand.
            right: right operand.
        Returns:
            The truth value of the comparison.
        """
        match self:
            case CompOp.GT:
                return left > right
            case CompOp.GE:
                return left >= right
            case CompOp.LT:
                return left < right
            case CompOp.LE:
                return left <= right
            case CompOp.EQ:
                return left == right
            case CompOp.NEQ:
                return left != right


class AgentName(Enum):
    """The agents a trigger can wake; ``value`` is the DSL name."""

    PRESSURE_AGENT = "pressure_agent"
    EMV_AGENT = "emv_agent"


@dataclass(frozen=True, slots=True)
class QueueExpr:
    """``queue(DIRECTION)``: halted vehicles on one approach."""

    direction: Direction


@dataclass(frozen=True, slots=True)
class WaitExpr:
    """``wait(DIRECTION)``: accumulated waiting time on one approach (s)."""

    direction: Direction


@dataclass(frozen=True, slots=True)
class PressureExpr:
    """``pressure``: the intersection's total pressure."""


@dataclass(frozen=True, slots=True)
class SeverityExpr:
    """``severity``: the event's severity (emergency and incident events)."""


@dataclass(frozen=True, slots=True)
class NumberExpr:
    """A numeric literal."""

    value: float


Expr: TypeAlias = QueueExpr | WaitExpr | PressureExpr | SeverityExpr | NumberExpr


@dataclass(frozen=True, slots=True)
class Compare:
    """``left op right``."""

    left: Expr
    op: CompOp
    right: Expr


@dataclass(frozen=True, slots=True)
class And:
    """``left and right``."""

    left: Condition
    right: Condition


@dataclass(frozen=True, slots=True)
class Or:
    """``left or right``."""

    left: Condition
    right: Condition


@dataclass(frozen=True, slots=True)
class Not:
    """``not operand``."""

    operand: Condition


Condition: TypeAlias = Compare | And | Or | Not


@dataclass(frozen=True, slots=True)
class Arg:
    """One ``name: value`` argument of an agent call (value is a number or a name/string)."""

    name: str
    value: float | str


@dataclass(frozen=True, slots=True)
class AgentCall:
    """``agent(arg, ...)``: which agent to wake and with which arguments."""

    agent: AgentName
    args: tuple[Arg, ...] = ()

    def arg(self, name: str, default: float | str | None = None) -> float | str | None:
        """Return an argument's value.

        Requires: nothing.
        Effects:  none.

        Args:
            name: argument name.
            default: value to return if the argument is absent.
        Returns:
            The first argument called name, or default.
        """
        return next((a.value for a in self.args if a.name == name), default)


@dataclass(frozen=True, slots=True)
class Trigger:
    """One ``trigger "name" on event [at scope] [when condition] [cooldown n] run call;``.

    Attributes:
        name: the trigger's name (unique within a program).
        event: the event type it listens to.
        scope: a signal id, or None for ``at any`` / no ``at`` clause.
        condition: the ``when`` condition, or None (always fires).
        cooldown: minimum seconds of simulation time between two firings (0 = none).
        call: the agent to wake.
        line: source line of the ``trigger`` keyword (for error messages).
        column: source column of the ``trigger`` keyword.
    """

    name: str
    event: EventType
    scope: str | None
    condition: Condition | None
    cooldown: int
    call: AgentCall
    line: int = 0
    column: int = 0


@dataclass(frozen=True, slots=True)
class Program:
    """A whole policy file: its triggers in source order."""

    triggers: tuple[Trigger, ...] = ()
