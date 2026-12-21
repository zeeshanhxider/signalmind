"""Blackbox tests for the package skeleton.

Partitions:
- top-level package: imports, exposes a version string;
- subpackages: every subpackage from CLAUDE.md section 3 imports and has a docstring;
- entry point: ``python -m signalmind`` has a callable ``main`` returning an exit code.
"""

from __future__ import annotations

import importlib

import pytest

SUBPACKAGES = [
    "signalmind.model",
    "signalmind.adt",
    "signalmind.routing",
    "signalmind.dsl",
    "signalmind.dsl.generated",
    "signalmind.engine",
    "signalmind.agents",
    "signalmind.sim",
    "signalmind.runtime",
    "signalmind.app",
]


def test_package_imports_and_has_version() -> None:
    import signalmind

    assert isinstance(signalmind.__version__, str)
    assert signalmind.__version__.count(".") == 2


@pytest.mark.parametrize("name", SUBPACKAGES)
def test_subpackage_imports_with_docstring(name: str) -> None:
    module = importlib.import_module(name)
    assert module.__doc__ is not None and module.__doc__.strip() != ""


def test_entry_point_main_returns_exit_code() -> None:
    from signalmind.app.__main__ import main

    assert isinstance(main([]), int)
