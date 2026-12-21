"""Blackbox tests for load_policy: parsing, AST building and semantic checks.

Partitions:
- valid input: policies/city.tp; an empty file; comments and whitespace only;
- syntax errors (load never raises; program is None; each error has a line): missing
  operand, missing ';', unknown agent, garbage characters, negative cooldown (the grammar
  has no minus sign), policies/broken.tp (every broken trigger reported), a condition
  nested too deeply for the recursive parser (reported as an error, not a RecursionError);
- broken then valid: loading broken.tp and then city.tp gives a clean program (the loader
  keeps no state between calls);
- AST shape: operator precedence not > and > or; parentheses override it; directions and
  decimals; default scope "any" is None; cooldown default 0; argument values;
- semantic errors (program is None, errors have lines): duplicate trigger name; unknown
  signal in ``at``; ``at`` a signal on emergency_dispatch; unknown / duplicate / wrongly
  typed agent argument; agent not allowed for the event; ``severity`` in a traffic_update
  condition and ``queue``/``pressure`` in an emergency condition; unknown hospital target;
- immutability: Program and its triggers are frozen.
"""

from __future__ import annotations

import dataclasses
from pathlib import Path

import pytest

from signalmind.dsl import (
    AgentName,
    And,
    Compare,
    CompOp,
    Not,
    NumberExpr,
    Or,
    PressureExpr,
    QueueExpr,
    SeverityExpr,
    WaitExpr,
    load_policy,
    load_policy_file,
)
from signalmind.model import Direction, EventType

POLICIES = Path(__file__).resolve().parent.parent / "policies"
SIGNALS = {f"{c}{r}" for c in "ABCD" for r in range(4)}
HOSPITALS = {"top3", "right0"}


def ok(source: str):  # type: ignore[no-untyped-def]
    result = load_policy(source, signals=SIGNALS, hospitals=HOSPITALS)
    assert result.errors == (), result.errors
    assert result.program is not None
    return result.program


def errors(source: str) -> list[str]:
    result = load_policy(source, signals=SIGNALS, hospitals=HOSPITALS)
    assert result.program is None
    assert result.errors
    return [str(e) for e in result.errors]


def test_city_policy() -> None:
    result = load_policy_file(POLICIES / "city.tp", signals=SIGNALS, hospitals=HOSPITALS)
    assert result.ok and result.program is not None
    congestion, ambulance = result.program.triggers
    assert congestion.name == "congestion"
    assert congestion.event is EventType.TRAFFIC_UPDATE
    assert congestion.scope is None
    assert congestion.condition == Compare(PressureExpr(), CompOp.GT, NumberExpr(12.0))
    assert congestion.cooldown == 2
    assert congestion.call.agent is AgentName.PRESSURE_AGENT
    assert congestion.call.arg("min_green") == 10.0
    assert congestion.line == 2
    assert ambulance.event is EventType.EMERGENCY_DISPATCH
    assert ambulance.condition == Compare(SeverityExpr(), CompOp.GE, NumberExpr(2.0))
    assert ambulance.call.arg("target") == "nearest_hospital"
    assert ambulance.cooldown == 0


@pytest.mark.parametrize("source", ["", "   \n\n", "# just a comment\n  # another\n"])
def test_empty_programs(source: str) -> None:
    assert ok(source).triggers == ()


@pytest.mark.parametrize(
    "source",
    [
        'trigger "t" on traffic_update when pressure > run pressure_agent();',
        'trigger "t" on traffic_update run pressure_agent()',
        'trigger "t" on traffic_update run teleport_agent();',
        "@@@ ###",
        'trigger "t" on traffic_update cooldown -1 run pressure_agent();',
    ],
    ids=["missing-operand", "missing-semicolon", "unknown-agent", "garbage", "neg-cooldown"],
)
def test_syntax_errors_are_reported_not_raised(source: str) -> None:
    messages = errors(source)
    assert all(m.startswith("line 1:") for m in messages)


def test_broken_file_reports_each_trigger_then_valid_file_loads() -> None:
    broken = load_policy_file(POLICIES / "broken.tp", signals=SIGNALS, hospitals=HOSPITALS)
    assert broken.program is None
    lines = {e.line for e in broken.errors}
    assert 4 in lines  # missing operand
    assert 7 in lines or 10 in lines  # missing ';' is detected at the next 'trigger'
    assert 10 in lines  # unknown agent
    assert 13 not in lines  # the valid trigger has no error
    city = load_policy_file(POLICIES / "city.tp", signals=SIGNALS, hospitals=HOSPITALS)
    assert city.ok


def test_precedence_and_parentheses() -> None:
    p, q, r = "pressure > 1", "queue(NORTH) >= 3.5", "wait(EAST) < 10"
    a = Compare(PressureExpr(), CompOp.GT, NumberExpr(1.0))
    b = Compare(QueueExpr(Direction.NORTH), CompOp.GE, NumberExpr(3.5))
    c = Compare(WaitExpr(Direction.EAST), CompOp.LT, NumberExpr(10.0))
    flat = ok(f'trigger "t" on traffic_update when not {p} and {q} or {r} run pressure_agent();')
    assert flat.triggers[0].condition == Or(And(Not(a), b), c)
    grouped = ok(f'trigger "t" on traffic_update when {p} and ({q} or {r}) run pressure_agent();')
    assert grouped.triggers[0].condition == And(a, Or(b, c))


def test_scope_signal() -> None:
    program = ok('trigger "t" on traffic_update at B1 run pressure_agent(min_green: 7.5);')
    assert program.triggers[0].scope == "B1"
    assert program.triggers[0].call.arg("min_green") == 7.5


@pytest.mark.parametrize(
    ("source", "fragment"),
    [
        (
            'trigger "t" on traffic_update run pressure_agent();\n'
            'trigger "t" on traffic_update run pressure_agent();',
            "duplicate trigger name",
        ),
        ('trigger "t" on traffic_update at Z9 run pressure_agent();', "unknown signal"),
        ('trigger "t" on emergency_dispatch at B1 run emv_agent();', "at"),
        ('trigger "t" on traffic_update run pressure_agent(speed: 3);', "unknown argument"),
        (
            'trigger "t" on traffic_update run pressure_agent(min_green: 1, min_green: 2);',
            "duplicate argument",
        ),
        ('trigger "t" on traffic_update run pressure_agent(min_green: fast);', "number"),
        ('trigger "t" on emergency_dispatch run pressure_agent();', "pressure_agent"),
        ('trigger "t" on traffic_update run emv_agent();', "emv_agent"),
        ('trigger "t" on traffic_update when severity > 1 run pressure_agent();', "severity"),
        ('trigger "t" on emergency_dispatch when pressure > 1 run emv_agent();', "pressure"),
        ('trigger "t" on emergency_dispatch when queue(NORTH) > 1 run emv_agent();', "queue"),
        ('trigger "t" on emergency_dispatch run emv_agent(target: mars);', "hospital"),
    ],
)
def test_semantic_errors(source: str, fragment: str) -> None:
    messages = errors(source)
    assert any(fragment in m for m in messages), messages
    assert all(m.startswith("line ") for m in messages)


def test_program_is_immutable() -> None:
    program = ok('trigger "t" on traffic_update run pressure_agent();')
    assert isinstance(program.triggers, tuple)
    with pytest.raises(dataclasses.FrozenInstanceError):
        program.triggers[0].cooldown = 5  # type: ignore[misc]


def test_deeply_nested_condition_is_an_error_not_a_crash() -> None:
    deep = "(" * 2000 + "pressure > 1" + ")" * 2000
    result = load_policy(f'trigger "t" on traffic_update when {deep} run pressure_agent();')
    assert result.program is None
    assert any("nested too deeply" in str(e) for e in result.errors)
    assert load_policy(
        'trigger "t" on traffic_update when ((pressure > 1)) run pressure_agent();'
    ).ok
