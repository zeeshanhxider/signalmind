# Generated from grammar/TriggerPolicy.g4 by ANTLR 4.13.2
# encoding: utf-8
from antlr4 import *
from io import StringIO
import sys
if sys.version_info[1] > 5:
	from typing import TextIO
else:
	from typing.io import TextIO

def serializedATN():
    return [
        4,1,37,123,2,0,7,0,2,1,7,1,2,2,7,2,2,3,7,3,2,4,7,4,2,5,7,5,2,6,7,
        6,2,7,7,7,2,8,7,8,2,9,7,9,2,10,7,10,2,11,7,11,1,0,5,0,26,8,0,10,
        0,12,0,29,9,0,1,0,1,0,1,1,1,1,1,1,1,1,1,1,3,1,38,8,1,1,1,1,1,3,1,
        42,8,1,1,1,1,1,3,1,46,8,1,1,1,1,1,1,1,1,1,1,2,1,2,1,3,1,3,1,3,1,
        4,1,4,1,4,1,4,1,4,1,4,1,4,1,4,1,4,1,4,1,4,3,4,68,8,4,1,4,1,4,1,4,
        1,4,1,4,1,4,5,4,76,8,4,10,4,12,4,79,9,4,1,5,1,5,1,5,1,5,1,5,1,5,
        1,5,1,5,1,5,1,5,1,5,3,5,92,8,5,1,6,1,6,1,7,1,7,1,8,1,8,1,8,1,8,1,
        8,5,8,103,8,8,10,8,12,8,106,9,8,3,8,108,8,8,1,8,1,8,1,9,1,9,1,10,
        1,10,1,10,1,10,1,11,1,11,1,11,3,11,121,8,11,1,11,0,1,8,12,0,2,4,
        6,8,10,12,14,16,18,20,22,0,5,1,0,11,13,2,0,4,4,35,35,1,0,32,33,1,
        0,21,26,1,0,18,19,126,0,27,1,0,0,0,2,32,1,0,0,0,4,51,1,0,0,0,6,53,
        1,0,0,0,8,67,1,0,0,0,10,91,1,0,0,0,12,93,1,0,0,0,14,95,1,0,0,0,16,
        97,1,0,0,0,18,111,1,0,0,0,20,113,1,0,0,0,22,120,1,0,0,0,24,26,3,
        2,1,0,25,24,1,0,0,0,26,29,1,0,0,0,27,25,1,0,0,0,27,28,1,0,0,0,28,
        30,1,0,0,0,29,27,1,0,0,0,30,31,5,0,0,1,31,1,1,0,0,0,32,33,5,1,0,
        0,33,34,5,34,0,0,34,35,5,2,0,0,35,37,3,4,2,0,36,38,3,6,3,0,37,36,
        1,0,0,0,37,38,1,0,0,0,38,41,1,0,0,0,39,40,5,5,0,0,40,42,3,8,4,0,
        41,39,1,0,0,0,41,42,1,0,0,0,42,45,1,0,0,0,43,44,5,6,0,0,44,46,5,
        33,0,0,45,43,1,0,0,0,45,46,1,0,0,0,46,47,1,0,0,0,47,48,5,7,0,0,48,
        49,3,16,8,0,49,50,5,30,0,0,50,3,1,0,0,0,51,52,7,0,0,0,52,5,1,0,0,
        0,53,54,5,3,0,0,54,55,7,1,0,0,55,7,1,0,0,0,56,57,6,4,-1,0,57,58,
        5,10,0,0,58,68,3,8,4,5,59,60,5,27,0,0,60,61,3,8,4,0,61,62,5,28,0,
        0,62,68,1,0,0,0,63,64,3,10,5,0,64,65,3,14,7,0,65,66,3,10,5,0,66,
        68,1,0,0,0,67,56,1,0,0,0,67,59,1,0,0,0,67,63,1,0,0,0,68,77,1,0,0,
        0,69,70,10,4,0,0,70,71,5,8,0,0,71,76,3,8,4,5,72,73,10,3,0,0,73,74,
        5,9,0,0,74,76,3,8,4,4,75,69,1,0,0,0,75,72,1,0,0,0,76,79,1,0,0,0,
        77,75,1,0,0,0,77,78,1,0,0,0,78,9,1,0,0,0,79,77,1,0,0,0,80,81,5,14,
        0,0,81,82,5,27,0,0,82,83,5,20,0,0,83,92,5,28,0,0,84,85,5,15,0,0,
        85,86,5,27,0,0,86,87,5,20,0,0,87,92,5,28,0,0,88,92,5,16,0,0,89,92,
        5,17,0,0,90,92,3,12,6,0,91,80,1,0,0,0,91,84,1,0,0,0,91,88,1,0,0,
        0,91,89,1,0,0,0,91,90,1,0,0,0,92,11,1,0,0,0,93,94,7,2,0,0,94,13,
        1,0,0,0,95,96,7,3,0,0,96,15,1,0,0,0,97,98,3,18,9,0,98,107,5,27,0,
        0,99,104,3,20,10,0,100,101,5,29,0,0,101,103,3,20,10,0,102,100,1,
        0,0,0,103,106,1,0,0,0,104,102,1,0,0,0,104,105,1,0,0,0,105,108,1,
        0,0,0,106,104,1,0,0,0,107,99,1,0,0,0,107,108,1,0,0,0,108,109,1,0,
        0,0,109,110,5,28,0,0,110,17,1,0,0,0,111,112,7,4,0,0,112,19,1,0,0,
        0,113,114,5,35,0,0,114,115,5,31,0,0,115,116,3,22,11,0,116,21,1,0,
        0,0,117,121,3,12,6,0,118,121,5,35,0,0,119,121,5,34,0,0,120,117,1,
        0,0,0,120,118,1,0,0,0,120,119,1,0,0,0,121,23,1,0,0,0,11,27,37,41,
        45,67,75,77,91,104,107,120
    ]

class TriggerPolicyParser ( Parser ):

    grammarFileName = "TriggerPolicy.g4"

    atn = ATNDeserializer().deserialize(serializedATN())

    decisionsToDFA = [ DFA(ds, i) for i, ds in enumerate(atn.decisionToState) ]

    sharedContextCache = PredictionContextCache()

    literalNames = [ "<INVALID>", "'trigger'", "'on'", "'at'", "'any'", 
                     "'when'", "'cooldown'", "'run'", "'and'", "'or'", "'not'", 
                     "'traffic_update'", "'emergency_dispatch'", "'road_incident'", 
                     "'queue'", "'wait'", "'pressure'", "'severity'", "'pressure_agent'", 
                     "'emv_agent'", "<INVALID>", "'>='", "'<='", "'=='", 
                     "'!='", "'>'", "'<'", "'('", "')'", "','", "';'", "':'" ]

    symbolicNames = [ "<INVALID>", "TRIGGER", "ON", "AT", "ANY", "WHEN", 
                      "COOLDOWN", "RUN", "AND", "OR", "NOT", "TRAFFIC_UPDATE", 
                      "EMERGENCY_DISPATCH", "ROAD_INCIDENT", "QUEUE", "WAIT", 
                      "PRESSURE", "SEVERITY", "PRESSURE_AGENT", "EMV_AGENT", 
                      "DIRECTION", "GE", "LE", "EQ", "NEQ", "GT", "LT", 
                      "LPAREN", "RPAREN", "COMMA", "SEMI", "COLON", "DECIMAL", 
                      "INT", "STRING", "ID", "LINE_COMMENT", "WS" ]

    RULE_program = 0
    RULE_trigger = 1
    RULE_eventType = 2
    RULE_scope = 3
    RULE_condition = 4
    RULE_expr = 5
    RULE_number = 6
    RULE_compOp = 7
    RULE_agentCall = 8
    RULE_agentName = 9
    RULE_arg = 10
    RULE_value = 11

    ruleNames =  [ "program", "trigger", "eventType", "scope", "condition", 
                   "expr", "number", "compOp", "agentCall", "agentName", 
                   "arg", "value" ]

    EOF = Token.EOF
    TRIGGER=1
    ON=2
    AT=3
    ANY=4
    WHEN=5
    COOLDOWN=6
    RUN=7
    AND=8
    OR=9
    NOT=10
    TRAFFIC_UPDATE=11
    EMERGENCY_DISPATCH=12
    ROAD_INCIDENT=13
    QUEUE=14
    WAIT=15
    PRESSURE=16
    SEVERITY=17
    PRESSURE_AGENT=18
    EMV_AGENT=19
    DIRECTION=20
    GE=21
    LE=22
    EQ=23
    NEQ=24
    GT=25
    LT=26
    LPAREN=27
    RPAREN=28
    COMMA=29
    SEMI=30
    COLON=31
    DECIMAL=32
    INT=33
    STRING=34
    ID=35
    LINE_COMMENT=36
    WS=37

    def __init__(self, input:TokenStream, output:TextIO = sys.stdout):
        super().__init__(input, output)
        self.checkVersion("4.13.2")
        self._interp = ParserATNSimulator(self, self.atn, self.decisionsToDFA, self.sharedContextCache)
        self._predicates = None




    class ProgramContext(ParserRuleContext):
        __slots__ = 'parser'

        def __init__(self, parser, parent:ParserRuleContext=None, invokingState:int=-1):
            super().__init__(parent, invokingState)
            self.parser = parser

        def EOF(self):
            return self.getToken(TriggerPolicyParser.EOF, 0)

        def trigger(self, i:int=None):
            if i is None:
                return self.getTypedRuleContexts(TriggerPolicyParser.TriggerContext)
            else:
                return self.getTypedRuleContext(TriggerPolicyParser.TriggerContext,i)


        def getRuleIndex(self):
            return TriggerPolicyParser.RULE_program

        def accept(self, visitor:ParseTreeVisitor):
            if hasattr( visitor, "visitProgram" ):
                return visitor.visitProgram(self)
            else:
                return visitor.visitChildren(self)




    def program(self):

        localctx = TriggerPolicyParser.ProgramContext(self, self._ctx, self.state)
        self.enterRule(localctx, 0, self.RULE_program)
        self._la = 0 # Token type
        try:
            self.enterOuterAlt(localctx, 1)
            self.state = 27
            self._errHandler.sync(self)
            _la = self._input.LA(1)
            while _la==1:
                self.state = 24
                self.trigger()
                self.state = 29
                self._errHandler.sync(self)
                _la = self._input.LA(1)

            self.state = 30
            self.match(TriggerPolicyParser.EOF)
        except RecognitionException as re:
            localctx.exception = re
            self._errHandler.reportError(self, re)
            self._errHandler.recover(self, re)
        finally:
            self.exitRule()
        return localctx


    class TriggerContext(ParserRuleContext):
        __slots__ = 'parser'

        def __init__(self, parser, parent:ParserRuleContext=None, invokingState:int=-1):
            super().__init__(parent, invokingState)
            self.parser = parser

        def TRIGGER(self):
            return self.getToken(TriggerPolicyParser.TRIGGER, 0)

        def STRING(self):
            return self.getToken(TriggerPolicyParser.STRING, 0)

        def ON(self):
            return self.getToken(TriggerPolicyParser.ON, 0)

        def eventType(self):
            return self.getTypedRuleContext(TriggerPolicyParser.EventTypeContext,0)


        def RUN(self):
            return self.getToken(TriggerPolicyParser.RUN, 0)

        def agentCall(self):
            return self.getTypedRuleContext(TriggerPolicyParser.AgentCallContext,0)


        def SEMI(self):
            return self.getToken(TriggerPolicyParser.SEMI, 0)

        def scope(self):
            return self.getTypedRuleContext(TriggerPolicyParser.ScopeContext,0)


        def WHEN(self):
            return self.getToken(TriggerPolicyParser.WHEN, 0)

        def condition(self):
            return self.getTypedRuleContext(TriggerPolicyParser.ConditionContext,0)


        def COOLDOWN(self):
            return self.getToken(TriggerPolicyParser.COOLDOWN, 0)

        def INT(self):
            return self.getToken(TriggerPolicyParser.INT, 0)

        def getRuleIndex(self):
            return TriggerPolicyParser.RULE_trigger

        def accept(self, visitor:ParseTreeVisitor):
            if hasattr( visitor, "visitTrigger" ):
                return visitor.visitTrigger(self)
            else:
                return visitor.visitChildren(self)




    def trigger(self):

        localctx = TriggerPolicyParser.TriggerContext(self, self._ctx, self.state)
        self.enterRule(localctx, 2, self.RULE_trigger)
        self._la = 0 # Token type
        try:
            self.enterOuterAlt(localctx, 1)
            self.state = 32
            self.match(TriggerPolicyParser.TRIGGER)
            self.state = 33
            self.match(TriggerPolicyParser.STRING)
            self.state = 34
            self.match(TriggerPolicyParser.ON)
            self.state = 35
            self.eventType()
            self.state = 37
            self._errHandler.sync(self)
            _la = self._input.LA(1)
            if _la==3:
                self.state = 36
                self.scope()


            self.state = 41
            self._errHandler.sync(self)
            _la = self._input.LA(1)
            if _la==5:
                self.state = 39
                self.match(TriggerPolicyParser.WHEN)
                self.state = 40
                self.condition(0)


            self.state = 45
            self._errHandler.sync(self)
            _la = self._input.LA(1)
            if _la==6:
                self.state = 43
                self.match(TriggerPolicyParser.COOLDOWN)
                self.state = 44
                self.match(TriggerPolicyParser.INT)


            self.state = 47
            self.match(TriggerPolicyParser.RUN)
            self.state = 48
            self.agentCall()
            self.state = 49
            self.match(TriggerPolicyParser.SEMI)
        except RecognitionException as re:
            localctx.exception = re
            self._errHandler.reportError(self, re)
            self._errHandler.recover(self, re)
        finally:
            self.exitRule()
        return localctx


    class EventTypeContext(ParserRuleContext):
        __slots__ = 'parser'

        def __init__(self, parser, parent:ParserRuleContext=None, invokingState:int=-1):
            super().__init__(parent, invokingState)
            self.parser = parser

        def TRAFFIC_UPDATE(self):
            return self.getToken(TriggerPolicyParser.TRAFFIC_UPDATE, 0)

        def EMERGENCY_DISPATCH(self):
            return self.getToken(TriggerPolicyParser.EMERGENCY_DISPATCH, 0)

        def ROAD_INCIDENT(self):
            return self.getToken(TriggerPolicyParser.ROAD_INCIDENT, 0)

        def getRuleIndex(self):
            return TriggerPolicyParser.RULE_eventType

        def accept(self, visitor:ParseTreeVisitor):
            if hasattr( visitor, "visitEventType" ):
                return visitor.visitEventType(self)
            else:
                return visitor.visitChildren(self)




    def eventType(self):

        localctx = TriggerPolicyParser.EventTypeContext(self, self._ctx, self.state)
        self.enterRule(localctx, 4, self.RULE_eventType)
        self._la = 0 # Token type
        try:
            self.enterOuterAlt(localctx, 1)
            self.state = 51
            _la = self._input.LA(1)
            if not((((_la) & ~0x3f) == 0 and ((1 << _la) & 14336) != 0)):
                self._errHandler.recoverInline(self)
            else:
                self._errHandler.reportMatch(self)
                self.consume()
        except RecognitionException as re:
            localctx.exception = re
            self._errHandler.reportError(self, re)
            self._errHandler.recover(self, re)
        finally:
            self.exitRule()
        return localctx


    class ScopeContext(ParserRuleContext):
        __slots__ = 'parser'

        def __init__(self, parser, parent:ParserRuleContext=None, invokingState:int=-1):
            super().__init__(parent, invokingState)
            self.parser = parser

        def AT(self):
            return self.getToken(TriggerPolicyParser.AT, 0)

        def ANY(self):
            return self.getToken(TriggerPolicyParser.ANY, 0)

        def ID(self):
            return self.getToken(TriggerPolicyParser.ID, 0)

        def getRuleIndex(self):
            return TriggerPolicyParser.RULE_scope

        def accept(self, visitor:ParseTreeVisitor):
            if hasattr( visitor, "visitScope" ):
                return visitor.visitScope(self)
            else:
                return visitor.visitChildren(self)




    def scope(self):

        localctx = TriggerPolicyParser.ScopeContext(self, self._ctx, self.state)
        self.enterRule(localctx, 6, self.RULE_scope)
        self._la = 0 # Token type
        try:
            self.enterOuterAlt(localctx, 1)
            self.state = 53
            self.match(TriggerPolicyParser.AT)
            self.state = 54
            _la = self._input.LA(1)
            if not(_la==4 or _la==35):
                self._errHandler.recoverInline(self)
            else:
                self._errHandler.reportMatch(self)
                self.consume()
        except RecognitionException as re:
            localctx.exception = re
            self._errHandler.reportError(self, re)
            self._errHandler.recover(self, re)
        finally:
            self.exitRule()
        return localctx


    class ConditionContext(ParserRuleContext):
        __slots__ = 'parser'

        def __init__(self, parser, parent:ParserRuleContext=None, invokingState:int=-1):
            super().__init__(parent, invokingState)
            self.parser = parser


        def getRuleIndex(self):
            return TriggerPolicyParser.RULE_condition

     
        def copyFrom(self, ctx:ParserRuleContext):
            super().copyFrom(ctx)


    class CompareCondContext(ConditionContext):

        def __init__(self, parser, ctx:ParserRuleContext): # actually a TriggerPolicyParser.ConditionContext
            super().__init__(parser)
            self.copyFrom(ctx)

        def expr(self, i:int=None):
            if i is None:
                return self.getTypedRuleContexts(TriggerPolicyParser.ExprContext)
            else:
                return self.getTypedRuleContext(TriggerPolicyParser.ExprContext,i)

        def compOp(self):
            return self.getTypedRuleContext(TriggerPolicyParser.CompOpContext,0)


        def accept(self, visitor:ParseTreeVisitor):
            if hasattr( visitor, "visitCompareCond" ):
                return visitor.visitCompareCond(self)
            else:
                return visitor.visitChildren(self)


    class OrCondContext(ConditionContext):

        def __init__(self, parser, ctx:ParserRuleContext): # actually a TriggerPolicyParser.ConditionContext
            super().__init__(parser)
            self.copyFrom(ctx)

        def condition(self, i:int=None):
            if i is None:
                return self.getTypedRuleContexts(TriggerPolicyParser.ConditionContext)
            else:
                return self.getTypedRuleContext(TriggerPolicyParser.ConditionContext,i)

        def OR(self):
            return self.getToken(TriggerPolicyParser.OR, 0)

        def accept(self, visitor:ParseTreeVisitor):
            if hasattr( visitor, "visitOrCond" ):
                return visitor.visitOrCond(self)
            else:
                return visitor.visitChildren(self)


    class AndCondContext(ConditionContext):

        def __init__(self, parser, ctx:ParserRuleContext): # actually a TriggerPolicyParser.ConditionContext
            super().__init__(parser)
            self.copyFrom(ctx)

        def condition(self, i:int=None):
            if i is None:
                return self.getTypedRuleContexts(TriggerPolicyParser.ConditionContext)
            else:
                return self.getTypedRuleContext(TriggerPolicyParser.ConditionContext,i)

        def AND(self):
            return self.getToken(TriggerPolicyParser.AND, 0)

        def accept(self, visitor:ParseTreeVisitor):
            if hasattr( visitor, "visitAndCond" ):
                return visitor.visitAndCond(self)
            else:
                return visitor.visitChildren(self)


    class ParenCondContext(ConditionContext):

        def __init__(self, parser, ctx:ParserRuleContext): # actually a TriggerPolicyParser.ConditionContext
            super().__init__(parser)
            self.copyFrom(ctx)

        def LPAREN(self):
            return self.getToken(TriggerPolicyParser.LPAREN, 0)
        def condition(self):
            return self.getTypedRuleContext(TriggerPolicyParser.ConditionContext,0)

        def RPAREN(self):
            return self.getToken(TriggerPolicyParser.RPAREN, 0)

        def accept(self, visitor:ParseTreeVisitor):
            if hasattr( visitor, "visitParenCond" ):
                return visitor.visitParenCond(self)
            else:
                return visitor.visitChildren(self)


    class NotCondContext(ConditionContext):

        def __init__(self, parser, ctx:ParserRuleContext): # actually a TriggerPolicyParser.ConditionContext
            super().__init__(parser)
            self.copyFrom(ctx)

        def NOT(self):
            return self.getToken(TriggerPolicyParser.NOT, 0)
        def condition(self):
            return self.getTypedRuleContext(TriggerPolicyParser.ConditionContext,0)


        def accept(self, visitor:ParseTreeVisitor):
            if hasattr( visitor, "visitNotCond" ):
                return visitor.visitNotCond(self)
            else:
                return visitor.visitChildren(self)



    def condition(self, _p:int=0):
        _parentctx = self._ctx
        _parentState = self.state
        localctx = TriggerPolicyParser.ConditionContext(self, self._ctx, _parentState)
        _prevctx = localctx
        _startState = 8
        self.enterRecursionRule(localctx, 8, self.RULE_condition, _p)
        try:
            self.enterOuterAlt(localctx, 1)
            self.state = 67
            self._errHandler.sync(self)
            token = self._input.LA(1)
            if token in [10]:
                localctx = TriggerPolicyParser.NotCondContext(self, localctx)
                self._ctx = localctx
                _prevctx = localctx

                self.state = 57
                self.match(TriggerPolicyParser.NOT)
                self.state = 58
                self.condition(5)
                pass
            elif token in [27]:
                localctx = TriggerPolicyParser.ParenCondContext(self, localctx)
                self._ctx = localctx
                _prevctx = localctx
                self.state = 59
                self.match(TriggerPolicyParser.LPAREN)
                self.state = 60
                self.condition(0)
                self.state = 61
                self.match(TriggerPolicyParser.RPAREN)
                pass
            elif token in [14, 15, 16, 17, 32, 33]:
                localctx = TriggerPolicyParser.CompareCondContext(self, localctx)
                self._ctx = localctx
                _prevctx = localctx
                self.state = 63
                self.expr()
                self.state = 64
                self.compOp()
                self.state = 65
                self.expr()
                pass
            else:
                raise NoViableAltException(self)

            self._ctx.stop = self._input.LT(-1)
            self.state = 77
            self._errHandler.sync(self)
            _alt = self._interp.adaptivePredict(self._input,6,self._ctx)
            while _alt!=2 and _alt!=ATN.INVALID_ALT_NUMBER:
                if _alt==1:
                    if self._parseListeners is not None:
                        self.triggerExitRuleEvent()
                    _prevctx = localctx
                    self.state = 75
                    self._errHandler.sync(self)
                    la_ = self._interp.adaptivePredict(self._input,5,self._ctx)
                    if la_ == 1:
                        localctx = TriggerPolicyParser.AndCondContext(self, TriggerPolicyParser.ConditionContext(self, _parentctx, _parentState))
                        self.pushNewRecursionContext(localctx, _startState, self.RULE_condition)
                        self.state = 69
                        if not self.precpred(self._ctx, 4):
                            from antlr4.error.Errors import FailedPredicateException
                            raise FailedPredicateException(self, "self.precpred(self._ctx, 4)")
                        self.state = 70
                        self.match(TriggerPolicyParser.AND)
                        self.state = 71
                        self.condition(5)
                        pass

                    elif la_ == 2:
                        localctx = TriggerPolicyParser.OrCondContext(self, TriggerPolicyParser.ConditionContext(self, _parentctx, _parentState))
                        self.pushNewRecursionContext(localctx, _startState, self.RULE_condition)
                        self.state = 72
                        if not self.precpred(self._ctx, 3):
                            from antlr4.error.Errors import FailedPredicateException
                            raise FailedPredicateException(self, "self.precpred(self._ctx, 3)")
                        self.state = 73
                        self.match(TriggerPolicyParser.OR)
                        self.state = 74
                        self.condition(4)
                        pass

             
                self.state = 79
                self._errHandler.sync(self)
                _alt = self._interp.adaptivePredict(self._input,6,self._ctx)

        except RecognitionException as re:
            localctx.exception = re
            self._errHandler.reportError(self, re)
            self._errHandler.recover(self, re)
        finally:
            self.unrollRecursionContexts(_parentctx)
        return localctx


    class ExprContext(ParserRuleContext):
        __slots__ = 'parser'

        def __init__(self, parser, parent:ParserRuleContext=None, invokingState:int=-1):
            super().__init__(parent, invokingState)
            self.parser = parser


        def getRuleIndex(self):
            return TriggerPolicyParser.RULE_expr

     
        def copyFrom(self, ctx:ParserRuleContext):
            super().copyFrom(ctx)



    class SeverityExprContext(ExprContext):

        def __init__(self, parser, ctx:ParserRuleContext): # actually a TriggerPolicyParser.ExprContext
            super().__init__(parser)
            self.copyFrom(ctx)

        def SEVERITY(self):
            return self.getToken(TriggerPolicyParser.SEVERITY, 0)

        def accept(self, visitor:ParseTreeVisitor):
            if hasattr( visitor, "visitSeverityExpr" ):
                return visitor.visitSeverityExpr(self)
            else:
                return visitor.visitChildren(self)


    class WaitExprContext(ExprContext):

        def __init__(self, parser, ctx:ParserRuleContext): # actually a TriggerPolicyParser.ExprContext
            super().__init__(parser)
            self.copyFrom(ctx)

        def WAIT(self):
            return self.getToken(TriggerPolicyParser.WAIT, 0)
        def LPAREN(self):
            return self.getToken(TriggerPolicyParser.LPAREN, 0)
        def DIRECTION(self):
            return self.getToken(TriggerPolicyParser.DIRECTION, 0)
        def RPAREN(self):
            return self.getToken(TriggerPolicyParser.RPAREN, 0)

        def accept(self, visitor:ParseTreeVisitor):
            if hasattr( visitor, "visitWaitExpr" ):
                return visitor.visitWaitExpr(self)
            else:
                return visitor.visitChildren(self)


    class PressureExprContext(ExprContext):

        def __init__(self, parser, ctx:ParserRuleContext): # actually a TriggerPolicyParser.ExprContext
            super().__init__(parser)
            self.copyFrom(ctx)

        def PRESSURE(self):
            return self.getToken(TriggerPolicyParser.PRESSURE, 0)

        def accept(self, visitor:ParseTreeVisitor):
            if hasattr( visitor, "visitPressureExpr" ):
                return visitor.visitPressureExpr(self)
            else:
                return visitor.visitChildren(self)


    class QueueExprContext(ExprContext):

        def __init__(self, parser, ctx:ParserRuleContext): # actually a TriggerPolicyParser.ExprContext
            super().__init__(parser)
            self.copyFrom(ctx)

        def QUEUE(self):
            return self.getToken(TriggerPolicyParser.QUEUE, 0)
        def LPAREN(self):
            return self.getToken(TriggerPolicyParser.LPAREN, 0)
        def DIRECTION(self):
            return self.getToken(TriggerPolicyParser.DIRECTION, 0)
        def RPAREN(self):
            return self.getToken(TriggerPolicyParser.RPAREN, 0)

        def accept(self, visitor:ParseTreeVisitor):
            if hasattr( visitor, "visitQueueExpr" ):
                return visitor.visitQueueExpr(self)
            else:
                return visitor.visitChildren(self)


    class NumExprContext(ExprContext):

        def __init__(self, parser, ctx:ParserRuleContext): # actually a TriggerPolicyParser.ExprContext
            super().__init__(parser)
            self.copyFrom(ctx)

        def number(self):
            return self.getTypedRuleContext(TriggerPolicyParser.NumberContext,0)


        def accept(self, visitor:ParseTreeVisitor):
            if hasattr( visitor, "visitNumExpr" ):
                return visitor.visitNumExpr(self)
            else:
                return visitor.visitChildren(self)



    def expr(self):

        localctx = TriggerPolicyParser.ExprContext(self, self._ctx, self.state)
        self.enterRule(localctx, 10, self.RULE_expr)
        try:
            self.state = 91
            self._errHandler.sync(self)
            token = self._input.LA(1)
            if token in [14]:
                localctx = TriggerPolicyParser.QueueExprContext(self, localctx)
                self.enterOuterAlt(localctx, 1)
                self.state = 80
                self.match(TriggerPolicyParser.QUEUE)
                self.state = 81
                self.match(TriggerPolicyParser.LPAREN)
                self.state = 82
                self.match(TriggerPolicyParser.DIRECTION)
                self.state = 83
                self.match(TriggerPolicyParser.RPAREN)
                pass
            elif token in [15]:
                localctx = TriggerPolicyParser.WaitExprContext(self, localctx)
                self.enterOuterAlt(localctx, 2)
                self.state = 84
                self.match(TriggerPolicyParser.WAIT)
                self.state = 85
                self.match(TriggerPolicyParser.LPAREN)
                self.state = 86
                self.match(TriggerPolicyParser.DIRECTION)
                self.state = 87
                self.match(TriggerPolicyParser.RPAREN)
                pass
            elif token in [16]:
                localctx = TriggerPolicyParser.PressureExprContext(self, localctx)
                self.enterOuterAlt(localctx, 3)
                self.state = 88
                self.match(TriggerPolicyParser.PRESSURE)
                pass
            elif token in [17]:
                localctx = TriggerPolicyParser.SeverityExprContext(self, localctx)
                self.enterOuterAlt(localctx, 4)
                self.state = 89
                self.match(TriggerPolicyParser.SEVERITY)
                pass
            elif token in [32, 33]:
                localctx = TriggerPolicyParser.NumExprContext(self, localctx)
                self.enterOuterAlt(localctx, 5)
                self.state = 90
                self.number()
                pass
            else:
                raise NoViableAltException(self)

        except RecognitionException as re:
            localctx.exception = re
            self._errHandler.reportError(self, re)
            self._errHandler.recover(self, re)
        finally:
            self.exitRule()
        return localctx


    class NumberContext(ParserRuleContext):
        __slots__ = 'parser'

        def __init__(self, parser, parent:ParserRuleContext=None, invokingState:int=-1):
            super().__init__(parent, invokingState)
            self.parser = parser

        def INT(self):
            return self.getToken(TriggerPolicyParser.INT, 0)

        def DECIMAL(self):
            return self.getToken(TriggerPolicyParser.DECIMAL, 0)

        def getRuleIndex(self):
            return TriggerPolicyParser.RULE_number

        def accept(self, visitor:ParseTreeVisitor):
            if hasattr( visitor, "visitNumber" ):
                return visitor.visitNumber(self)
            else:
                return visitor.visitChildren(self)




    def number(self):

        localctx = TriggerPolicyParser.NumberContext(self, self._ctx, self.state)
        self.enterRule(localctx, 12, self.RULE_number)
        self._la = 0 # Token type
        try:
            self.enterOuterAlt(localctx, 1)
            self.state = 93
            _la = self._input.LA(1)
            if not(_la==32 or _la==33):
                self._errHandler.recoverInline(self)
            else:
                self._errHandler.reportMatch(self)
                self.consume()
        except RecognitionException as re:
            localctx.exception = re
            self._errHandler.reportError(self, re)
            self._errHandler.recover(self, re)
        finally:
            self.exitRule()
        return localctx


    class CompOpContext(ParserRuleContext):
        __slots__ = 'parser'

        def __init__(self, parser, parent:ParserRuleContext=None, invokingState:int=-1):
            super().__init__(parent, invokingState)
            self.parser = parser

        def GT(self):
            return self.getToken(TriggerPolicyParser.GT, 0)

        def GE(self):
            return self.getToken(TriggerPolicyParser.GE, 0)

        def LT(self):
            return self.getToken(TriggerPolicyParser.LT, 0)

        def LE(self):
            return self.getToken(TriggerPolicyParser.LE, 0)

        def EQ(self):
            return self.getToken(TriggerPolicyParser.EQ, 0)

        def NEQ(self):
            return self.getToken(TriggerPolicyParser.NEQ, 0)

        def getRuleIndex(self):
            return TriggerPolicyParser.RULE_compOp

        def accept(self, visitor:ParseTreeVisitor):
            if hasattr( visitor, "visitCompOp" ):
                return visitor.visitCompOp(self)
            else:
                return visitor.visitChildren(self)




    def compOp(self):

        localctx = TriggerPolicyParser.CompOpContext(self, self._ctx, self.state)
        self.enterRule(localctx, 14, self.RULE_compOp)
        self._la = 0 # Token type
        try:
            self.enterOuterAlt(localctx, 1)
            self.state = 95
            _la = self._input.LA(1)
            if not((((_la) & ~0x3f) == 0 and ((1 << _la) & 132120576) != 0)):
                self._errHandler.recoverInline(self)
            else:
                self._errHandler.reportMatch(self)
                self.consume()
        except RecognitionException as re:
            localctx.exception = re
            self._errHandler.reportError(self, re)
            self._errHandler.recover(self, re)
        finally:
            self.exitRule()
        return localctx


    class AgentCallContext(ParserRuleContext):
        __slots__ = 'parser'

        def __init__(self, parser, parent:ParserRuleContext=None, invokingState:int=-1):
            super().__init__(parent, invokingState)
            self.parser = parser

        def agentName(self):
            return self.getTypedRuleContext(TriggerPolicyParser.AgentNameContext,0)


        def LPAREN(self):
            return self.getToken(TriggerPolicyParser.LPAREN, 0)

        def RPAREN(self):
            return self.getToken(TriggerPolicyParser.RPAREN, 0)

        def arg(self, i:int=None):
            if i is None:
                return self.getTypedRuleContexts(TriggerPolicyParser.ArgContext)
            else:
                return self.getTypedRuleContext(TriggerPolicyParser.ArgContext,i)


        def COMMA(self, i:int=None):
            if i is None:
                return self.getTokens(TriggerPolicyParser.COMMA)
            else:
                return self.getToken(TriggerPolicyParser.COMMA, i)

        def getRuleIndex(self):
            return TriggerPolicyParser.RULE_agentCall

        def accept(self, visitor:ParseTreeVisitor):
            if hasattr( visitor, "visitAgentCall" ):
                return visitor.visitAgentCall(self)
            else:
                return visitor.visitChildren(self)




    def agentCall(self):

        localctx = TriggerPolicyParser.AgentCallContext(self, self._ctx, self.state)
        self.enterRule(localctx, 16, self.RULE_agentCall)
        self._la = 0 # Token type
        try:
            self.enterOuterAlt(localctx, 1)
            self.state = 97
            self.agentName()
            self.state = 98
            self.match(TriggerPolicyParser.LPAREN)
            self.state = 107
            self._errHandler.sync(self)
            _la = self._input.LA(1)
            if _la==35:
                self.state = 99
                self.arg()
                self.state = 104
                self._errHandler.sync(self)
                _la = self._input.LA(1)
                while _la==29:
                    self.state = 100
                    self.match(TriggerPolicyParser.COMMA)
                    self.state = 101
                    self.arg()
                    self.state = 106
                    self._errHandler.sync(self)
                    _la = self._input.LA(1)



            self.state = 109
            self.match(TriggerPolicyParser.RPAREN)
        except RecognitionException as re:
            localctx.exception = re
            self._errHandler.reportError(self, re)
            self._errHandler.recover(self, re)
        finally:
            self.exitRule()
        return localctx


    class AgentNameContext(ParserRuleContext):
        __slots__ = 'parser'

        def __init__(self, parser, parent:ParserRuleContext=None, invokingState:int=-1):
            super().__init__(parent, invokingState)
            self.parser = parser

        def PRESSURE_AGENT(self):
            return self.getToken(TriggerPolicyParser.PRESSURE_AGENT, 0)

        def EMV_AGENT(self):
            return self.getToken(TriggerPolicyParser.EMV_AGENT, 0)

        def getRuleIndex(self):
            return TriggerPolicyParser.RULE_agentName

        def accept(self, visitor:ParseTreeVisitor):
            if hasattr( visitor, "visitAgentName" ):
                return visitor.visitAgentName(self)
            else:
                return visitor.visitChildren(self)




    def agentName(self):

        localctx = TriggerPolicyParser.AgentNameContext(self, self._ctx, self.state)
        self.enterRule(localctx, 18, self.RULE_agentName)
        self._la = 0 # Token type
        try:
            self.enterOuterAlt(localctx, 1)
            self.state = 111
            _la = self._input.LA(1)
            if not(_la==18 or _la==19):
                self._errHandler.recoverInline(self)
            else:
                self._errHandler.reportMatch(self)
                self.consume()
        except RecognitionException as re:
            localctx.exception = re
            self._errHandler.reportError(self, re)
            self._errHandler.recover(self, re)
        finally:
            self.exitRule()
        return localctx


    class ArgContext(ParserRuleContext):
        __slots__ = 'parser'

        def __init__(self, parser, parent:ParserRuleContext=None, invokingState:int=-1):
            super().__init__(parent, invokingState)
            self.parser = parser

        def ID(self):
            return self.getToken(TriggerPolicyParser.ID, 0)

        def COLON(self):
            return self.getToken(TriggerPolicyParser.COLON, 0)

        def value(self):
            return self.getTypedRuleContext(TriggerPolicyParser.ValueContext,0)


        def getRuleIndex(self):
            return TriggerPolicyParser.RULE_arg

        def accept(self, visitor:ParseTreeVisitor):
            if hasattr( visitor, "visitArg" ):
                return visitor.visitArg(self)
            else:
                return visitor.visitChildren(self)




    def arg(self):

        localctx = TriggerPolicyParser.ArgContext(self, self._ctx, self.state)
        self.enterRule(localctx, 20, self.RULE_arg)
        try:
            self.enterOuterAlt(localctx, 1)
            self.state = 113
            self.match(TriggerPolicyParser.ID)
            self.state = 114
            self.match(TriggerPolicyParser.COLON)
            self.state = 115
            self.value()
        except RecognitionException as re:
            localctx.exception = re
            self._errHandler.reportError(self, re)
            self._errHandler.recover(self, re)
        finally:
            self.exitRule()
        return localctx


    class ValueContext(ParserRuleContext):
        __slots__ = 'parser'

        def __init__(self, parser, parent:ParserRuleContext=None, invokingState:int=-1):
            super().__init__(parent, invokingState)
            self.parser = parser

        def number(self):
            return self.getTypedRuleContext(TriggerPolicyParser.NumberContext,0)


        def ID(self):
            return self.getToken(TriggerPolicyParser.ID, 0)

        def STRING(self):
            return self.getToken(TriggerPolicyParser.STRING, 0)

        def getRuleIndex(self):
            return TriggerPolicyParser.RULE_value

        def accept(self, visitor:ParseTreeVisitor):
            if hasattr( visitor, "visitValue" ):
                return visitor.visitValue(self)
            else:
                return visitor.visitChildren(self)




    def value(self):

        localctx = TriggerPolicyParser.ValueContext(self, self._ctx, self.state)
        self.enterRule(localctx, 22, self.RULE_value)
        try:
            self.state = 120
            self._errHandler.sync(self)
            token = self._input.LA(1)
            if token in [32, 33]:
                self.enterOuterAlt(localctx, 1)
                self.state = 117
                self.number()
                pass
            elif token in [35]:
                self.enterOuterAlt(localctx, 2)
                self.state = 118
                self.match(TriggerPolicyParser.ID)
                pass
            elif token in [34]:
                self.enterOuterAlt(localctx, 3)
                self.state = 119
                self.match(TriggerPolicyParser.STRING)
                pass
            else:
                raise NoViableAltException(self)

        except RecognitionException as re:
            localctx.exception = re
            self._errHandler.reportError(self, re)
            self._errHandler.recover(self, re)
        finally:
            self.exitRule()
        return localctx



    def sempred(self, localctx:RuleContext, ruleIndex:int, predIndex:int):
        if self._predicates == None:
            self._predicates = dict()
        self._predicates[4] = self.condition_sempred
        pred = self._predicates.get(ruleIndex, None)
        if pred is None:
            raise Exception("No predicate with index:" + str(ruleIndex))
        else:
            return pred(localctx, predIndex)

    def condition_sempred(self, localctx:ConditionContext, predIndex:int):
            if predIndex == 0:
                return self.precpred(self._ctx, 4)
         

            if predIndex == 1:
                return self.precpred(self._ctx, 3)
         




