"""Shared pytest setup.

- Refuses to run under ``python -O``: that strips ``assert`` and so disables ``_check_rep``.
- Skips tests marked ``@pytest.mark.sumo`` when SUMO cannot be imported.
"""

from __future__ import annotations

import importlib.util

import pytest

if not __debug__:
    raise RuntimeError("Do not run the tests with python -O: it disables _check_rep assertions.")


def _sumo_available() -> bool:
    return all(importlib.util.find_spec(name) is not None for name in ("sumo", "traci"))


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """Skip SUMO-marked tests when SUMO is not installed."""
    if _sumo_available():
        return
    skip = pytest.mark.skip(reason="SUMO (eclipse-sumo + traci) is not installed")
    for item in items:
        if "sumo" in item.keywords:
            item.add_marker(skip)
