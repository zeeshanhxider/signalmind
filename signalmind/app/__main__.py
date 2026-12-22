"""Command-line entry point: ``python -m signalmind policies/city.tp [options]``."""

from __future__ import annotations

import argparse
import dataclasses
import math
import os
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING

from signalmind.app.dashboard import render_dashboard

if TYPE_CHECKING:
    from signalmind.app.system import SignalMindSystem

REPO = Path(__file__).resolve().parent.parent.parent


def _parse(argv: Sequence[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="python -m signalmind",
        description="Run the SignalMind city: SUMO + trigger policy + agents.",
    )
    p.add_argument("policy", type=Path, help="trigger policy (.tp) file; edits are hot-reloaded")
    p.add_argument("--config", type=Path, default=REPO / "config" / "city.yaml")
    p.add_argument("--seconds", type=float, help="simulated seconds (default: from the config)")
    p.add_argument("--seed", type=int, help="SUMO seed (default: from the config)")
    p.add_argument("--controller", choices=("fixed", "maxpressure", "mplight"), default="fixed",
                   help="baseline for signals no agent is driving")  # fmt: skip
    p.add_argument("--gui", action="store_true", help="show sumo-gui (uses traci)")
    p.add_argument("--delay", type=int, default=100,
                   help="with --gui: real ms per simulated second (default 100)")  # fmt: skip
    p.add_argument("--model", type=Path, default=REPO / "models" / "mplight")
    p.add_argument("--tripinfo", type=Path, help="write SUMO trip statistics to this file")
    p.add_argument("--quiet", action="store_true", help="no periodic dashboard")
    p.add_argument("--every", type=float, default=60.0, help="dashboard period (sim seconds)")
    return p.parse_args(list(argv))


def next_dashboard_time(now: float, every: float) -> float:
    """Return the next multiple of every strictly after now.

    Requires: every > 0.
    Effects:  none.

    Args:
        now: current simulation time.
        every: dashboard period.
    Returns:
        The time of the next dashboard print (missed periods are skipped, not repeated).
    """
    return (math.floor(now / every) + 1) * every


def main(argv: Sequence[str] | None = None) -> int:
    """Run the SignalMind command-line program.

    Requires: the interpreter is not running with ``-O``.
    Effects:  loads the scenario and the policy (errors are printed and exit code 2 returned,
              nothing is started); then starts the simulator thread and the dispatcher thread,
              hot-reloads the policy file when it changes, prints a dashboard every
              ``--every`` simulated seconds (unless ``--quiet``), and on the end of the run
              (or Ctrl-C) shuts down in order: stop -> simulator closes the EventBus ->
              dispatcher waits for running agents. Prints the agent log at the end.

    Args:
        argv: command-line arguments without the program name; None means ``sys.argv[1:]``.
    Returns:
        0 on success, 1 if the simulation failed, 2 for invalid input or a missing model.
    """
    if not __debug__:
        print("signalmind: do not run with python -O (it disables _check_rep).", file=sys.stderr)
        return 2
    try:
        args = _parse(sys.argv[1:] if argv is None else argv)
    except SystemExit as exc:  # argparse: --help (0) or a usage error (2)
        return int(exc.code or 0)

    if args.gui and sys.platform != "win32" and not os.environ.get("DISPLAY"):
        hint = (
            "start XQuartz (Applications > Utilities), then run: export DISPLAY=:0; "
            "export XAUTHORITY=$HOME/.Xauthority"
            if sys.platform == "darwin"
            else "run it from a desktop session (DISPLAY is not set)"
        )
        print(f"signalmind: --gui needs an X display: {hint}", file=sys.stderr)
        return 2

    from signalmind.dsl import load_policy_file
    from signalmind.routing import RoadGraph
    from signalmind.sim import load_scenario

    try:
        scenario = load_scenario(args.config)
        overrides: dict[str, object] = {}
        if args.seconds is not None:
            overrides["end_time"] = args.seconds
        if args.seed is not None:
            overrides["seed"] = args.seed
        scenario = dataclasses.replace(scenario, **overrides)  # type: ignore[arg-type]
        graph = RoadGraph.from_net_xml(scenario.network)
        scenario.validate_against(graph)
        loaded = load_policy_file(args.policy, signals=graph.signals, hospitals=scenario.hospitals)
    except (OSError, ValueError) as exc:
        print(f"signalmind: {exc}", file=sys.stderr)
        return 2
    if loaded.program is None:
        print(f"signalmind: {args.policy} has errors:", file=sys.stderr)
        for error in loaded.errors:
            print(f"  {error}", file=sys.stderr)
        return 2

    from signalmind.app.system import SignalMindSystem

    try:
        system = SignalMindSystem(
            scenario, loaded.program, controller=args.controller, model_dir=args.model,
            gui=args.gui, tripinfo=args.tripinfo, gui_delay_ms=args.delay,
        )  # fmt: skip
    except (FileNotFoundError, ValueError) as exc:
        print(f"signalmind: {exc}", file=sys.stderr)
        return 2

    mtime = args.policy.stat().st_mtime
    next_dashboard = args.every
    print(f"SignalMind: {len(loaded.program.triggers)} trigger(s) from {args.policy}, "
          f"controller {args.controller}, {scenario.end_time:.0f} s simulated")  # fmt: skip
    system.start()
    try:
        while system.running():
            system.wait(timeout=0.5)
            try:
                new_mtime = args.policy.stat().st_mtime
            except OSError:
                new_mtime = mtime
            if new_mtime != mtime:
                mtime = new_mtime
                result = system.reload(args.policy)
                print("policy reloaded" if result.ok else "policy NOT reloaded (errors kept old):")
                for error in result.errors:
                    print(f"  {error}")
            if not args.quiet and system.grid.now >= next_dashboard:
                next_dashboard = next_dashboard_time(system.grid.now, args.every)
                print(_dashboard(system))
    except KeyboardInterrupt:
        print("stopping...")
        system.stop()
    system.join()

    log = system.log
    for entry in log.snapshot():
        where = f" [{entry.signal_id}]" if entry.signal_id else ""
        print(f"{entry.sim_time:6.0f}s {entry.source}{where}: {entry.message}")
    print(_dashboard(system, recent=0))
    held = system.held_at_end()
    print(f"held at end: {', '.join(sorted(held)) or 'none'}")
    if system.error is not None:
        print(f"signalmind: simulation failed: {system.error!r}", file=sys.stderr)
        return 1
    return 0


def _dashboard(system: SignalMindSystem, recent: int = 5) -> str:
    return render_dashboard(
        sim_time=system.grid.now,
        events=system.dispatcher.events_seen.value,
        agents_started=system.dispatcher.agents_started.value,
        skipped=system.dispatcher.skipped_by_cooldown.value,
        held=system.held_at_end(),
        recent=system.log.tail(recent),
    )


if __name__ == "__main__":
    raise SystemExit(main())
