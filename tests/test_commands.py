"""Blackbox tests for the command hierarchy and IssuedCommand.

Partitions and boundaries:
- SetPhase: phase 0 (boundary) / -1; min_seconds 0 (boundary) / negative / infinite;
- Preempt: phase -1 rejected; vehicle_id empty rejected;
- ReleasePreemption: vehicle_id empty rejected;
- Reroute: edges copied from a list into a tuple; empty edge list / empty edge name rejected;
- Alert: message stripped; blank message rejected;
- dispatch with ``match``: ``describe_command`` handles every command type;
  ``targets_signal`` is True exactly for SetPhase / Preempt / ReleasePreemption;
- IssuedCommand: a signal command needs a signal_id, a non-signal command must not have one;
  issued_by must be non-empty; a non-Command object is rejected;
- immutability: every command is frozen.
"""

from __future__ import annotations

import dataclasses
import math

import pytest

from signalmind.model import (
    Alert,
    Command,
    IssuedCommand,
    Preempt,
    ReleasePreemption,
    Reroute,
    SetPhase,
    describe_command,
    targets_signal,
)

ALL: list[Command] = [
    SetPhase(phase_index=1, min_seconds=10.0),
    Preempt(phase_index=4, vehicle_id="amb1"),
    ReleasePreemption(vehicle_id="amb1"),
    Reroute(vehicle_id="amb1", edges=("left0A0", "A0B0")),
    Alert(message="ambulance arrived"),
]


def test_set_phase_boundaries() -> None:
    assert SetPhase(phase_index=0, min_seconds=0.0).phase_index == 0
    with pytest.raises(ValueError, match="phase_index"):
        SetPhase(phase_index=-1, min_seconds=5.0)
    for bad in (-1.0, math.inf):
        with pytest.raises(ValueError, match="min_seconds"):
            SetPhase(phase_index=0, min_seconds=bad)


def test_preempt_and_release_validation() -> None:
    with pytest.raises(ValueError, match="phase_index"):
        Preempt(phase_index=-1, vehicle_id="amb1")
    with pytest.raises(ValueError, match="vehicle_id"):
        Preempt(phase_index=0, vehicle_id="")
    with pytest.raises(ValueError, match="vehicle_id"):
        ReleasePreemption(vehicle_id="")


def test_reroute_copies_edges_and_validates() -> None:
    edges = ["left0A0", "A0B0"]
    command = Reroute(vehicle_id="amb1", edges=edges)  # type: ignore[arg-type]
    edges.append("B0C0")
    assert command.edges == ("left0A0", "A0B0")
    with pytest.raises(ValueError, match="edges"):
        Reroute(vehicle_id="amb1", edges=())
    with pytest.raises(ValueError, match="edges"):
        Reroute(vehicle_id="amb1", edges=("A0B0", ""))


def test_alert_message_is_stripped_and_required() -> None:
    assert Alert(message="  hello ").message == "hello"
    with pytest.raises(ValueError, match="message"):
        Alert(message="   ")


@pytest.mark.parametrize("command", ALL, ids=lambda c: type(c).__name__)
def test_every_command_is_described_and_frozen(command: Command) -> None:
    text = describe_command(command)
    assert type(command).__name__ in text
    field = dataclasses.fields(command)[0].name
    with pytest.raises(dataclasses.FrozenInstanceError):
        setattr(command, field, None)


def test_targets_signal_only_for_signal_commands() -> None:
    assert [targets_signal(c) for c in ALL] == [True, True, True, False, False]


def test_issued_command_signal_rules() -> None:
    ok = IssuedCommand(command=ALL[0], issued_by="pressure_agent", signal_id="B1")
    assert ok.signal_id == "B1"
    assert IssuedCommand(command=ALL[3], issued_by="emv_agent").signal_id is None
    with pytest.raises(ValueError, match="signal_id"):
        IssuedCommand(command=ALL[1], issued_by="emv_agent")
    with pytest.raises(ValueError, match="signal_id"):
        IssuedCommand(command=ALL[4], issued_by="emv_agent", signal_id="B1")
    with pytest.raises(ValueError, match="issued_by"):
        IssuedCommand(command=ALL[0], issued_by="", signal_id="B1")


def test_issued_command_rejects_non_commands() -> None:
    with pytest.raises(TypeError, match="command"):
        IssuedCommand(command="set phase 2", issued_by="pressure_agent")  # type: ignore[arg-type]
