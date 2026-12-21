"""The one way SignalMind imports the vendored RESCO code in-process.

RESCO's ``config/config.py`` does work at import time: it parses ``sys.argv`` with
quik_config, calls ``os.chdir("..")`` unless the working directory ends in
``resco_benchmark``, deletes folders ending in build/dist/.egg-info next to the
package, creates run folders, and can redirect logging and stdout. This module
contains all of that:

- ``sys.argv`` is replaced, for the duration of the import only, with RESCO's own
  profile arguments (``@grid4x4 @MPLight``). Its ``argv[0]`` contains ``utils``: RESCO
  treats that as "called from one of its utility scripts" and then skips the
  ``chdir``, the run-folder creation and the logging setup.
- cwd, argv, root logging and stdout/stderr are saved and restored in ``finally``.
- the import runs once per process, under a lock.

``tests/test_resco_bridge.py`` checks in a fresh process that the import creates,
deletes and changes nothing in the repo and leaves the process state unchanged.

Only ``agents/mplight_policy.py`` (model classes) and ``sim/`` (signal/state code)
may use what this module returns (CLAUDE.md section 10).
"""

from __future__ import annotations

import importlib
import logging
import os
import sys
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from types import ModuleType
from typing import Any

#: Upstream commit the files under vendor/resco/ were copied from.
RESCO_COMMIT = "f1ed9a174f8de41fc9d8689373b836bc882570dc"

_ARGV0 = "signalmind-resco-utils-import"
_lock = threading.Lock()
_loaded: RescoModules | None = None


@dataclass(frozen=True, slots=True)
class RescoModules:
    """Handles to the vendored RESCO modules SignalMind uses.

    Attributes:
        config: RESCO's global config object, loaded with the grid4x4 and MPLight profiles.
        mplight: ``resco_benchmark.agents.action_value.mplight`` (``FRAP``, ``build_comp_mask``).
        states: ``resco_benchmark.mdp_options.states`` (the ``mplight`` state function).
        traffic_signal: ``resco_benchmark.traffic_signal`` (the SUMO ``Signal`` wrapper).
        use_libsumo: which SUMO binding RESCO's modules were imported with.
    """

    config: Any
    mplight: ModuleType
    states: ModuleType
    traffic_signal: ModuleType
    use_libsumo: bool


@contextmanager
def _contained(argv: list[str]) -> Iterator[None]:
    """Run a block with ``argv`` as ``sys.argv``, then restore the process state."""
    saved_cwd = os.getcwd()
    saved_argv = sys.argv[:]
    saved_stdout, saved_stderr = sys.stdout, sys.stderr
    root = logging.getLogger()
    saved_handlers, saved_level = root.handlers[:], root.level
    sys.argv = argv
    try:
        yield
    finally:
        sys.argv = saved_argv
        os.chdir(saved_cwd)
        sys.stdout, sys.stderr = saved_stdout, saved_stderr
        root.handlers[:] = saved_handlers
        root.setLevel(saved_level)


def load_resco(use_libsumo: bool = True) -> RescoModules:
    """Import the vendored RESCO modules in-process, once, with side effects contained.

    Requires: the vendored ``resco_benchmark`` package is importable (``pip install -e .``).
    Effects:  on the first call, imports RESCO's config (grid4x4 + MPLight profiles, the
              given SUMO binding), the FRAP model module, the state functions and the
              signal wrapper. cwd, ``sys.argv``, root logging and stdout/stderr are the
              same afterwards, and no file is created or deleted. RESCO's config is then
              completed with the two fields its skipped run setup would have set
              (``directions`` as a name-to-index mapping, and ``uuid``). Later calls
              return the same object.

    Args:
        use_libsumo: import RESCO with libsumo (True) or traci (False).
    Returns:
        The loaded modules.
    Raises:
        ValueError: if RESCO was already loaded with the other SUMO binding (the binding
            is fixed at import time).
    """
    global _loaded
    with _lock:
        if _loaded is not None:
            if _loaded.use_libsumo != use_libsumo:
                raise ValueError(
                    f"RESCO is already loaded with use_libsumo={_loaded.use_libsumo}; "
                    "the SUMO binding cannot change within one process."
                )
            return _loaded

        argv = [_ARGV0, "@grid4x4", "@MPLight", f"libsumo:{use_libsumo}", "gui:False"]
        with _contained(argv):
            config = importlib.import_module("resco_benchmark.config.config").config
            mplight = importlib.import_module("resco_benchmark.agents.action_value.mplight")
            states = importlib.import_module("resco_benchmark.mdp_options.states")
            traffic_signal = importlib.import_module("resco_benchmark.traffic_signal")

        if not isinstance(config.directions, dict):
            config.directions = {name: i for i, name in enumerate(config.directions)}
        if "uuid" not in config:
            config.uuid = "signalmind"

        _loaded = RescoModules(config, mplight, states, traffic_signal, use_libsumo)
        return _loaded
