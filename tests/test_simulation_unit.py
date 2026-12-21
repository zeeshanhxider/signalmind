"""Blackbox tests of SumoSimulation that need no SUMO.

Partitions: unknown controller name → ValueError; gui=True when RESCO is already loaded
in this process with libsumo → ValueError at construction (the GUI needs traci, and the
binding cannot change within a process), instead of a failure later inside the thread.
"""

from __future__ import annotations

import types
from pathlib import Path

import pytest

from signalmind import resco_bridge
from signalmind.runtime import CommandBus, EventBus
from signalmind.sim import SumoSimulation, load_scenario

CITY = Path(__file__).resolve().parent.parent / "config" / "city.yaml"


def test_unknown_controller_rejected() -> None:
    with pytest.raises(ValueError, match="controller"):
        SumoSimulation(load_scenario(CITY), CommandBus(), EventBus(), controller="mplight?")


def test_gui_with_libsumo_already_loaded_fails_fast(monkeypatch: pytest.MonkeyPatch) -> None:
    dummy = types.ModuleType("dummy")
    loaded = resco_bridge.RescoModules(None, dummy, dummy, dummy, use_libsumo=True)
    monkeypatch.setattr(resco_bridge, "_loaded", loaded)
    with pytest.raises(ValueError, match="libsumo"):
        SumoSimulation(load_scenario(CITY), CommandBus(), EventBus(), gui=True)
