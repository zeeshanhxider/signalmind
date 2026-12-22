"""SignalMindSystem: wires simulator, dispatcher, grid and agents (CLI and evaluate.py)."""

from __future__ import annotations

import threading
from collections.abc import Callable, Mapping
from pathlib import Path

from signalmind.adt import CityGrid
from signalmind.agents import Agent, EmvAgent, MplightPolicy, PressureAgent
from signalmind.agents.mplight_baseline import MplightBaseline
from signalmind.dsl import AgentName, LoadResult, Program
from signalmind.engine import EngineRef, TriggerEngine
from signalmind.model import TrafficEvent
from signalmind.resco_bridge import load_resco
from signalmind.routing import RoadGraph
from signalmind.runtime import CommandBus, EventBus, SharedEventLog
from signalmind.runtime.dispatcher import TriggerDispatcher
from signalmind.sim import BaselineController, ScenarioConfig, SumoSimulation


class SignalMindSystem:
    """One run of the whole system: SUMO thread + dispatcher thread + agents on a thread pool.

    Construction wires everything and loads the model if the policy or the controller needs
    it; ``start()`` starts the two threads; ``join()`` waits for the end of the simulation and
    then for the dispatcher (which waits for running agents). ``stop()`` ends a run early.
    """

    def __init__(
        self,
        scenario: ScenarioConfig,
        program: Program,
        *,
        controller: str = "fixed",
        model_dir: Path | None = None,
        gui: bool = False,
        tripinfo: Path | None = None,
        on_event: Callable[[TrafficEvent], None] | None = None,
        gui_delay_ms: int = 100,
    ) -> None:
        """Wire a run.

        Requires: program came from load_policy without errors for this scenario's network;
                  controller is fixed, maxpressure or mplight.
        Effects:  imports RESCO with the right SUMO binding (once per process), builds the
                  road graph, the grid, buses, agents, dispatcher and simulator (not started).

        Args:
            scenario: what to simulate.
            program: the trigger policy.
            controller: baseline for signals no agent drives.
            model_dir: trained MPLight model (default models/mplight).
            gui: show sumo-gui.
            tripinfo: SUMO trip statistics output file.
            on_event: called (on the dispatcher thread) with every event.
            gui_delay_ms: with gui, real milliseconds per simulated second.
        Raises:
            FileNotFoundError: if the model is needed but missing.
            ValueError: if the scenario does not fit the network or the controller is unknown.
        """
        self.use_libsumo = scenario.use_libsumo and not gui
        load_resco(use_libsumo=self.use_libsumo)
        self.graph = RoadGraph.from_net_xml(scenario.network)
        scenario.validate_against(self.graph)
        self.scenario = scenario
        needs_model = controller == "mplight" or any(
            t.call.agent is AgentName.PRESSURE_AGENT for t in program.triggers
        )
        policy = None
        if needs_model:
            kwargs = {} if model_dir is None else {"model_dir": model_dir}
            policy = MplightPolicy(**kwargs, use_libsumo=self.use_libsumo)
        commands, events = CommandBus(), EventBus()
        self.log = SharedEventLog()
        self.grid = CityGrid(self.graph, scenario.hospitals, commands)
        agents: dict[AgentName, Agent] = {AgentName.EMV_AGENT: EmvAgent()}
        if policy is not None:
            agents[AgentName.PRESSURE_AGENT] = PressureAgent(policy)
        chosen: str | BaselineController = controller
        if controller == "mplight":
            assert policy is not None
            chosen = MplightBaseline(policy, self.graph.signals)
        self.stop_event = threading.Event()
        self.engine = EngineRef(TriggerEngine(program))
        self.dispatcher = TriggerDispatcher(
            events, self.grid, self.engine, agents, self.log, stop=self.stop_event,
            on_event=on_event,
        )  # fmt: skip
        self.simulation = SumoSimulation(
            scenario, commands, events, controller=chosen, gui=gui, stop=self.stop_event,
            on_log=self.log.append, on_network=self.grid.update_network, tripinfo=tripinfo,
            gui_delay_ms=gui_delay_ms,
        )  # fmt: skip

    def start(self) -> None:
        """Start the dispatcher and the simulator threads."""
        self.dispatcher.start()
        self.simulation.start()

    def running(self) -> bool:
        """True while the simulation is running."""
        return self.simulation.is_alive()

    def wait(self, timeout: float) -> None:
        """Wait up to timeout seconds for the simulation to end."""
        self.simulation.join(timeout=timeout)

    def stop(self) -> None:
        """Ask the simulation and agents to stop early."""
        self.stop_event.set()

    def join(self) -> None:
        """Wait for the simulation, then for the dispatcher and its running agents."""
        self.simulation.join()
        self.dispatcher.join()

    def reload(self, policy: Path) -> LoadResult:
        """Hot-reload a policy file (kept only if it loads without errors)."""
        return self.engine.reload(policy, signals=self.graph.signals,
                                  hospitals=self.scenario.hospitals)  # fmt: skip

    def held_at_end(self) -> Mapping[str, str]:
        """Signals still held for an emergency vehicle (should be empty after a run)."""
        return {s: st.held_by for s, st in self.grid.states().items() if st.held_by is not None}

    @property
    def error(self) -> BaseException | None:
        """The exception that ended the simulation, if any."""
        return self.simulation.error
