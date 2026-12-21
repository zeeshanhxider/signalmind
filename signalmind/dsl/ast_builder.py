"""AstBuilder: turns an ANTLR parse tree (without syntax errors) into the immutable AST."""

from __future__ import annotations

from typing import Any

from signalmind.dsl.ast import (
    AgentCall,
    AgentName,
    And,
    Arg,
    Compare,
    CompOp,
    Condition,
    Expr,
    Not,
    NumberExpr,
    Or,
    PressureExpr,
    Program,
    QueueExpr,
    SeverityExpr,
    Trigger,
    WaitExpr,
)
from signalmind.dsl.generated.TriggerPolicyVisitor import TriggerPolicyVisitor
from signalmind.model import Direction, EventType


def _unquote(text: str) -> str:
    return text[1:-1]


class AstBuilder(TriggerPolicyVisitor):  # type: ignore[misc]  # generated base is untyped
    """A visitor with one method per grammar rule/label, each returning an AST value.

    Requires the parse tree to have no syntax errors (load_policy checks that first);
    on such a tree every method below is total.
    """

    def visitProgram(self, ctx: Any) -> Program:
        """program : trigger* EOF."""
        return Program(tuple(self.visitTrigger(t) for t in ctx.trigger()))

    def visitTrigger(self, ctx: Any) -> Trigger:
        """trigger : TRIGGER STRING ON eventType scope? (WHEN condition)? (COOLDOWN INT)? RUN ..."""
        scope = ctx.scope()
        condition = ctx.condition()
        cooldown = ctx.INT()
        return Trigger(
            name=_unquote(ctx.STRING().getText()),
            event=EventType(ctx.eventType().getText()),
            scope=None if scope is None or scope.ANY() is not None else scope.ID().getText(),
            condition=None if condition is None else self.condition(condition),
            cooldown=0 if cooldown is None else int(cooldown.getText()),
            call=self.visitAgentCall(ctx.agentCall()),
            line=ctx.start.line,
            column=ctx.start.column,
        )

    def condition(self, ctx: Any) -> Condition:
        """Visit any condition alternative."""
        result: Condition = self.visit(ctx)
        return result

    def visitNotCond(self, ctx: Any) -> Not:
        """NOT condition."""
        return Not(self.condition(ctx.condition()))

    def visitAndCond(self, ctx: Any) -> And:
        """condition AND condition."""
        return And(self.condition(ctx.condition(0)), self.condition(ctx.condition(1)))

    def visitOrCond(self, ctx: Any) -> Or:
        """condition OR condition."""
        return Or(self.condition(ctx.condition(0)), self.condition(ctx.condition(1)))

    def visitParenCond(self, ctx: Any) -> Condition:
        """LPAREN condition RPAREN: grouping only."""
        return self.condition(ctx.condition())

    def visitCompareCond(self, ctx: Any) -> Compare:
        """expr compOp expr."""
        return Compare(
            self.expr(ctx.expr(0)), CompOp(ctx.compOp().getText()), self.expr(ctx.expr(1))
        )

    def expr(self, ctx: Any) -> Expr:
        """Visit any expr alternative."""
        result: Expr = self.visit(ctx)
        return result

    def visitQueueExpr(self, ctx: Any) -> QueueExpr:
        """QUEUE LPAREN DIRECTION RPAREN."""
        return QueueExpr(Direction[ctx.DIRECTION().getText()])

    def visitWaitExpr(self, ctx: Any) -> WaitExpr:
        """WAIT LPAREN DIRECTION RPAREN."""
        return WaitExpr(Direction[ctx.DIRECTION().getText()])

    def visitPressureExpr(self, ctx: Any) -> PressureExpr:
        """PRESSURE."""
        return PressureExpr()

    def visitSeverityExpr(self, ctx: Any) -> SeverityExpr:
        """SEVERITY."""
        return SeverityExpr()

    def visitNumExpr(self, ctx: Any) -> NumberExpr:
        """number (INT or DECIMAL)."""
        return NumberExpr(float(ctx.number().getText()))

    def visitAgentCall(self, ctx: Any) -> AgentCall:
        """agentName LPAREN (arg (COMMA arg)*)? RPAREN."""
        return AgentCall(
            AgentName(ctx.agentName().getText()), tuple(self.visitArg(a) for a in ctx.arg())
        )

    def visitArg(self, ctx: Any) -> Arg:
        """ID COLON value: a number becomes a float, an ID or STRING a str."""
        value = ctx.value()
        if value.number() is not None:
            return Arg(ctx.ID().getText(), float(value.getText()))
        if value.STRING() is not None:
            return Arg(ctx.ID().getText(), _unquote(value.getText()))
        return Arg(ctx.ID().getText(), value.getText())
