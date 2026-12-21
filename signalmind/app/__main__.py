"""Command-line entry point: ``python -m signalmind policies/city.tp [options]``."""

from __future__ import annotations

import argparse
import dataclasses
import sys
import threading
from collections.abc import Sequence
from pathlib import Path

from signalmind.app.dashboard import render_dashboard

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
    p.add_argument("--model", type=Path, default=REPO / "models" / "mplight")
    p.add_argument("--tripinfo", type=Path, help="write SUMO trip statistics to this file")
    p.add_argument("--quiet", action="store_true", help="no periodic dashboard")
    p.add_argument("--every", type=float, default=60.0, help="dashboard period (sim seconds)")
    return p.parse_args(list(argv))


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

    from signalmind.dsl import AgentName, load_policy_file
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

    from signalmind.adt import CityGrid
    from signalmind.agents import Agent, EmvAgent, MplightPolicy, PressureAgent
    from signalmind.agents.mplight_baseline import MplightBaseline
    from signalmind.engine import EngineRef, TriggerEngine
    from signalmind.resco_bridge import load_resco
    from signalmind.runtime import CommandBus, EventBus, SharedEventLog, TriggerDispatcher
    from signalmind.sim import BaselineController, SumoSimulation

    use_libsumo = scenario.use_libsumo and not args.gui
    load_resco(use_libsumo=use_libsumo)  # choose the SUMO binding once, before anything else

    needs_model = args.controller == "mplight" or any(
        t.call.agent is AgentName.PRESSURE_AGENT for t in loaded.program.triggers
    )
    policy = None
    if needs_model:
        try:
            policy = MplightPolicy(args.model, use_libsumo=use_libsumo)
        except (FileNotFoundError, ValueError) as exc:
            print(f"signalmind: {exc}", file=sys.stderr)
            return 2

    commands, events, log = CommandBus(), EventBus(), SharedEventLog()
    grid = CityGrid(graph, scenario.hospitals, commands)
    agents: dict[AgentName, Agent] = {AgentName.EMV_AGENT: EmvAgent()}
    if policy is not None:
        agents[AgentName.PRESSURE_AGENT] = PressureAgent(policy)
    controller: str | BaselineController = args.controller
    if args.controller == "mplight":
        assert policy is not None
        controller = MplightBaseline(policy, graph.signals)

    stop = threading.Event()
    engine = EngineRef(TriggerEngine(loaded.program))
    dispatcher = TriggerDispatcher(events, grid, engine, agents, log, stop=stop)
    sim = SumoSimulation(
        scenario, commands, events, controller=controller, gui=args.gui, stop=stop,
        on_log=log.append, on_network=grid.update_network, tripinfo=args.tripinfo,
    )  # fmt: skip

    mtime = args.policy.stat().st_mtime
    next_dashboard = args.every
    print(f"SignalMind: {len(loaded.program.triggers)} trigger(s) from {args.policy}, "
          f"controller {args.controller}, {scenario.end_time:.0f} s simulated")  # fmt: skip
    dispatcher.start()
    sim.start()
    try:
        while sim.is_alive():
            sim.join(timeout=0.5)
            try:
                new_mtime = args.policy.stat().st_mtime
            except OSError:
                new_mtime = mtime
            if new_mtime != mtime:
                mtime = new_mtime
                result = engine.reload(args.policy, signals=graph.signals,
                                       hospitals=scenario.hospitals)  # fmt: skip
                print("policy reloaded" if result.ok else "policy NOT reloaded (errors kept old):")
                for error in result.errors:
                    print(f"  {error}")
            if not args.quiet and grid.now >= next_dashboard:
                next_dashboard += args.every
                print(_dashboard(grid, dispatcher, log))
    except KeyboardInterrupt:
        print("stopping...")
        stop.set()
        sim.join()
    dispatcher.join()

    for entry in log.snapshot():
        where = f" [{entry.signal_id}]" if entry.signal_id else ""
        print(f"{entry.sim_time:6.0f}s {entry.source}{where}: {entry.message}")
    print(_dashboard(grid, dispatcher, log, recent=0))
    held = {s: st.held_by for s, st in grid.states().items() if st.held_by}
    print(f"held at end: {', '.join(sorted(held)) or 'none'}")
    if sim.error is not None:
        print(f"signalmind: simulation failed: {sim.error!r}", file=sys.stderr)
        return 1
    return 0


def _dashboard(grid: object, dispatcher: object, log: object, recent: int = 5) -> str:
    from signalmind.adt import CityGrid
    from signalmind.runtime import SharedEventLog
    from signalmind.runtime.dispatcher import TriggerDispatcher

    assert isinstance(grid, CityGrid) and isinstance(dispatcher, TriggerDispatcher)
    assert isinstance(log, SharedEventLog)
    held = {s: st.held_by for s, st in grid.states().items() if st.held_by is not None}
    return render_dashboard(
        sim_time=grid.now,
        events=dispatcher.events_seen.value,
        agents_started=dispatcher.agents_started.value,
        skipped=dispatcher.skipped_by_cooldown.value,
        held=held,
        recent=log.tail(recent),
    )


if __name__ == "__main__":
    raise SystemExit(main())
