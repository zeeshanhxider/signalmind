# Generated from grammar/TriggerPolicy.g4 by ANTLR 4.13.2
from antlr4 import *
if "." in __name__:
    from .TriggerPolicyParser import TriggerPolicyParser
else:
    from TriggerPolicyParser import TriggerPolicyParser

# This class defines a complete generic visitor for a parse tree produced by TriggerPolicyParser.

class TriggerPolicyVisitor(ParseTreeVisitor):

    # Visit a parse tree produced by TriggerPolicyParser#program.
    def visitProgram(self, ctx:TriggerPolicyParser.ProgramContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by TriggerPolicyParser#trigger.
    def visitTrigger(self, ctx:TriggerPolicyParser.TriggerContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by TriggerPolicyParser#eventType.
    def visitEventType(self, ctx:TriggerPolicyParser.EventTypeContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by TriggerPolicyParser#scope.
    def visitScope(self, ctx:TriggerPolicyParser.ScopeContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by TriggerPolicyParser#compareCond.
    def visitCompareCond(self, ctx:TriggerPolicyParser.CompareCondContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by TriggerPolicyParser#orCond.
    def visitOrCond(self, ctx:TriggerPolicyParser.OrCondContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by TriggerPolicyParser#andCond.
    def visitAndCond(self, ctx:TriggerPolicyParser.AndCondContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by TriggerPolicyParser#parenCond.
    def visitParenCond(self, ctx:TriggerPolicyParser.ParenCondContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by TriggerPolicyParser#notCond.
    def visitNotCond(self, ctx:TriggerPolicyParser.NotCondContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by TriggerPolicyParser#queueExpr.
    def visitQueueExpr(self, ctx:TriggerPolicyParser.QueueExprContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by TriggerPolicyParser#waitExpr.
    def visitWaitExpr(self, ctx:TriggerPolicyParser.WaitExprContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by TriggerPolicyParser#pressureExpr.
    def visitPressureExpr(self, ctx:TriggerPolicyParser.PressureExprContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by TriggerPolicyParser#severityExpr.
    def visitSeverityExpr(self, ctx:TriggerPolicyParser.SeverityExprContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by TriggerPolicyParser#numExpr.
    def visitNumExpr(self, ctx:TriggerPolicyParser.NumExprContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by TriggerPolicyParser#number.
    def visitNumber(self, ctx:TriggerPolicyParser.NumberContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by TriggerPolicyParser#compOp.
    def visitCompOp(self, ctx:TriggerPolicyParser.CompOpContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by TriggerPolicyParser#agentCall.
    def visitAgentCall(self, ctx:TriggerPolicyParser.AgentCallContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by TriggerPolicyParser#agentName.
    def visitAgentName(self, ctx:TriggerPolicyParser.AgentNameContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by TriggerPolicyParser#arg.
    def visitArg(self, ctx:TriggerPolicyParser.ArgContext):
        return self.visitChildren(ctx)


    # Visit a parse tree produced by TriggerPolicyParser#value.
    def visitValue(self, ctx:TriggerPolicyParser.ValueContext):
        return self.visitChildren(ctx)



del TriggerPolicyParser