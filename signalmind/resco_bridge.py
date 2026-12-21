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
- the ``rmtree`` of build/dist/.egg-info entries cannot be switched off, and it acts on the
  folder that contains ``resco_benchmark``. Before importing, ``vendored_resco_dir()``
  therefore checks that this folder is our ``vendor/resco`` (it holds
  ``MANIFEST.sha256``; after a non-editable ``pip install .`` it would be site-packages)
  and that nothing in it would be deleted. Otherwise it refuses to import.

``tests/test_resco_bridge.py`` checks in a fresh process that the import creates,
deletes and changes nothing in the repo and leaves the process state unchanged;
``tests/test_resco_bridge_guard.py`` checks the pre-import guard.

Only ``agents/mplight_policy.py`` (model classes) and ``sim/`` (signal/state code)
may use what this module returns (CLAUDE.md section 10).
"""

from __future__ import annotations

import importlib
import importlib.util
import logging
import os
import sys
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType
from typing import Any

#: Upstream commit the files under vendor/resco/ were copied from.
RESCO_COMMIT = "f1ed9a174f8de41fc9d8689373b836bc882570dc"

#: Names RESCO's config.py deletes (shutil.rmtree) next to its package at import time.
_DOOMED_SUFFIXES = ("build", "dist", ".egg-info")
_ARGV0 = "signalmind-resco-utils-import"
_lock = threading.Lock()
_loaded: RescoModules | None = None


def check_vendor_dir(vendor_dir: Path) -> None:
    """Refuse a RESCO location where importing RESCO's config could delete files.

    Requires: vendor_dir is an existing directory.
    Effects:  none. Returns normally only if vendor_dir holds ``MANIFEST.sha256`` (so it is
              our vendored copy, not site-packages) and has no entry whose name ends in
              build, dist or .egg-info (RESCO would rmtree those on import).

    Args:
        vendor_dir: the folder that contains the ``resco_benchmark`` package.
    Raises:
        RuntimeError: if vendor_dir is not the vendored copy, or holds an entry RESCO
            would delete. The message names the problem.
    """
    if not (vendor_dir / "MANIFEST.sha256").is_file():
        raise RuntimeError(
            f"resco_benchmark is loaded from {vendor_dir}, not the vendored copy in "
            "vendor/resco. Install SignalMind in editable mode: pip install -e ."
        )
    doomed = sorted(p.name for p in vendor_dir.iterdir() if p.name.endswith(_DOOMED_SUFFIXES))
    if doomed:
        raise RuntimeError(
            f"Refusing to import RESCO: its config would delete {doomed} in {vendor_dir}. "
            "Move or remove them first."
        )


def vendored_resco_dir() -> Path:
    """Locate the installed resco_benchmark package without importing it, and vet the location.

    Requires: nothing.
    Effects:  none (the package is located, not imported).

    Returns:
        The folder that contains ``resco_benchmark`` (our ``vendor/resco``).
    Raises:
        RuntimeError: if resco_benchmark is not installed, or ``check_vendor_dir`` rejects
            its location.
    """
    spec = importlib.util.find_spec("resco_benchmark")
    if spec is None or spec.origin is None:
        raise RuntimeError("resco_benchmark is not installed: run pip install -e .")
    vendor_dir = Path(spec.origin).resolve().parent.parent
    check_vendor_dir(vendor_dir)
    return vendor_dir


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


def loaded_binding() -> bool | None:
    """Tell which SUMO binding RESCO was loaded with in this process, if any.

    Requires: nothing.
    Effects:  none.

    Returns:
        True for libsumo, False for traci, None if load_resco has not been called yet.
    """
    with _lock:
        return None if _loaded is None else _loaded.use_libsumo


def load_resco(use_libsumo: bool = True) -> RescoModules:
    """Import the vendored RESCO modules in-process, once, with side effects contained.

    Requires: the vendored ``resco_benchmark`` package is installed in editable mode
              (``pip install -e .``).
    Effects:  on the first call, vets the package location with ``vendored_resco_dir()``
              (nothing is imported if it fails), then imports RESCO's config (grid4x4 +
              MPLight profiles, the given SUMO binding), the FRAP model module, the state
              functions and the signal wrapper. cwd, ``sys.argv``, root logging and
              stdout/stderr are the same afterwards, and no file is created or deleted.
              Then it completes the fields of RESCO's config that its skipped setup would
              have set and that SignalMind reads:
              ``directions`` (name-to-index mapping),
              ``network`` (absolute path of ``grid4x4.net.xml``),
              ``route`` (None: callers choose the demand file),
              ``map`` ("grid4x4"), ``algorithm`` ("MPLight") and ``uuid``.
              Run-only fields (``run_path``, ``run_name``, ``hashed_name``) stay unset on
              purpose: RESCO's runner is never used in-process.
              Later calls return the same object.

    Args:
        use_libsumo: import RESCO with libsumo (True) or traci (False).
    Returns:
        The loaded modules.
    Raises:
        RuntimeError: if resco_benchmark is not the vendored copy, or importing it would
            delete files (see ``check_vendor_dir``).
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

        vendor_dir = vendored_resco_dir()
        argv = [_ARGV0, "@grid4x4", "@MPLight", f"libsumo:{use_libsumo}", "gui:False"]
        with _contained(argv):
            config = importlib.import_module("resco_benchmark.config.config").config
            mplight = importlib.import_module("resco_benchmark.agents.action_value.mplight")
            states = importlib.import_module("resco_benchmark.mdp_options.states")
            traffic_signal = importlib.import_module("resco_benchmark.traffic_signal")

        env_dir = vendor_dir / "resco_benchmark" / "environments" / "grid4x4"
        if not isinstance(config.directions, dict):
            config.directions = {name: i for i, name in enumerate(config.directions)}
        config.network = str(env_dir / "grid4x4.net.xml")
        config.route = None
        config.map = "grid4x4"
        config.algorithm = "MPLight"
        if "uuid" not in config:
            config.uuid = "signalmind"

        _loaded = RescoModules(config, mplight, states, traffic_signal, use_libsumo)
        return _loaded
