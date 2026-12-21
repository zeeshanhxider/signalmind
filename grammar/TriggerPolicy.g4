// Trigger-policy DSL: which event, under which condition, wakes which agent.
// Generate (Java needed only for this step):
//   antlr4 -v 4.13.2 -Dlanguage=Python3 -visitor -no-listener \
//          -o signalmind/dsl/generated -Xexact-output-dir grammar/TriggerPolicy.g4
grammar TriggerPolicy;

program   : trigger* EOF ;
trigger   : TRIGGER STRING ON eventType scope? (WHEN condition)? (COOLDOWN INT)? RUN agentCall SEMI ;
eventType : TRAFFIC_UPDATE | EMERGENCY_DISPATCH | ROAD_INCIDENT ;
scope     : AT (ANY | ID) ;

// Alternatives listed first bind tighter: not > and > or.
condition : NOT condition                          # notCond
          | condition AND condition                # andCond
          | condition OR condition                 # orCond
          | LPAREN condition RPAREN                # parenCond
          | expr compOp expr                       # compareCond
          ;

expr      : QUEUE LPAREN DIRECTION RPAREN          # queueExpr
          | WAIT LPAREN DIRECTION RPAREN           # waitExpr
          | PRESSURE                               # pressureExpr
          | SEVERITY                               # severityExpr
          | number                                 # numExpr
          ;
number    : INT | DECIMAL ;
compOp    : GT | GE | LT | LE | EQ | NEQ ;

agentCall : agentName LPAREN (arg (COMMA arg)*)? RPAREN ;
agentName : PRESSURE_AGENT | EMV_AGENT ;
arg       : ID COLON value ;
value     : number | ID | STRING ;

TRIGGER : 'trigger' ; ON : 'on' ; AT : 'at' ; ANY : 'any' ; WHEN : 'when' ;
COOLDOWN : 'cooldown' ; RUN : 'run' ;
AND : 'and' ; OR : 'or' ; NOT : 'not' ;
TRAFFIC_UPDATE : 'traffic_update' ; EMERGENCY_DISPATCH : 'emergency_dispatch' ; ROAD_INCIDENT : 'road_incident' ;
QUEUE : 'queue' ; WAIT : 'wait' ; PRESSURE : 'pressure' ; SEVERITY : 'severity' ;
PRESSURE_AGENT : 'pressure_agent' ; EMV_AGENT : 'emv_agent' ;
DIRECTION : 'NORTH' | 'SOUTH' | 'EAST' | 'WEST' ;
GE : '>=' ; LE : '<=' ; EQ : '==' ; NEQ : '!=' ; GT : '>' ; LT : '<' ;
LPAREN : '(' ; RPAREN : ')' ; COMMA : ',' ; SEMI : ';' ; COLON : ':' ;
DECIMAL : [0-9]+ '.' [0-9]+ ;
INT     : [0-9]+ ;
STRING  : '"' (~["\\\r\n])* '"' ;
ID      : [A-Za-z_][A-Za-z_0-9]* ;
LINE_COMMENT : '#' ~[\r\n]* -> skip ;
WS : [ \t\r\n]+ -> skip ;
