"""SumoSimulation: the simulator thread, the only thread that talks to SUMO."""

from __future__ import annotations

import logging
import math
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

import sumolib

from signalmind.model import (
    Alert,
    LogEntry,
    NetworkSnapshot,
    Preempt,
    ReleasePreemption,
    Reroute,
    SetPhase,
    TelemetryRecord,
    TrafficEvent,
    VehicleStatus,
)
from signalmind.resco_bridge import RescoModules, load_resco, loaded_binding
from signalmind.routing import RoadGraph
from signalmind.runtime import CommandBus, EventBus
from signalmind.sim.controllers import (
    BaselineController,
    FixedTimeController,
    MaxPressureController,
)
from signalmind.sim.scenario import AmbulanceSpec, ScenarioConfig
from signalmind.sim.telemetry_builder import build_telemetry

logger = logging.getLogger(__name__)

AMBULANCE_TYPE = "signalmind_ambulance"


class SumoSimulation(threading.Thread):
    """Runs SUMO in its own thread and connects it to the rest of SignalMind by message passing.

    Thread confinement: the SUMO connection (traci or libsumo, neither thread-safe) is
    opened, used and closed only inside ``run()``, i.e. only on this thread. Every other
    thread talks to the simulation through the two buses: commands in (CommandBus), events
    out (EventBus). ``sumo_thread_ids`` records which threads called into SUMO, so a test can
    check that it is only this one. The vendored RESCO ``Signal`` objects also call SUMO,
    but they are created and called only here, with this thread's connection.

    Each control step (``scenario.step_length`` seconds, 5 as in RESCO):
    1. drain the CommandBus and apply the commands: SetPhase holds a phase for at least
       its min_seconds; Preempt holds a phase until the same vehicle releases it (a
       Preempt or ReleasePreemption from another vehicle is ignored and logged);
       Reroute calls ``vehicle.setRoute``; Alert is logged;
    2. choose every signal's phase: a preempted phase, else an unexpired SetPhase, else the
       baseline controller (fixed time or max pressure); switch through RESCO's Signal,
       which inserts the yellow phase;
    3. advance SUMO step_length seconds (the last step stops at end_time);
    4. observe with RESCO's Signal and ``mplight`` state function (the exact inputs the
       model was trained on), build a TelemetryRecord per signal and publish
       TRAFFIC_UPDATE events; publish EMERGENCY_DISPATCH for each scenario ambulance that
       departed during the step.
    The EventBus is closed when the run ends, normally or not; ``error`` holds the exception
    if it failed.
    """

    def __init__(
        self,
        scenario: ScenarioConfig,
        commands: CommandBus,
        events: EventBus,
        *,
        controller: str | BaselineController = "fixed",
        gui: bool = False,
        stop: threading.Event | None = None,
        on_log: Callable[[LogEntry], None] | None = None,
        tripinfo: Path | None = None,
        on_network: Callable[[NetworkSnapshot], None] | None = None,
        gui_delay_ms: int = 100,
    ) -> None:
        """Prepare the simulation; ``start()`` runs it.

        Requires: controller is "fixed", "maxpressure" or a BaselineController.
        Effects:  none until started (SUMO is not touched here).

        Args:
            scenario: what to simulate.
            commands: bus the simulator takes commands from.
            events: bus the simulator publishes events on (closed at the end).
            controller: baseline for signals no agent is driving.
            gui: run sumo-gui (forces traci instead of libsumo).
            stop: set it to end the run early.
            on_log: receives Alert messages and failed commands (default: logging).
            tripinfo: if given, SUMO writes per-vehicle trip statistics there.
            on_network: receives a NetworkSnapshot after every step (ambulance positions and
                live travel times; usually CityGrid.update_network), and a final one with
                ended=True when the run stops for any reason.
            gui_delay_ms: with gui, sumo-gui waits this many real milliseconds per simulated
                second, so a demo is watchable (0 = as fast as possible).
        Raises:
            ValueError: if controller is an unknown name, or RESCO is already loaded in this
                process with a different SUMO binding than this run needs (the GUI needs
                traci; choose the binding once at startup, before anything loads RESCO).
        """
        super().__init__(name="sumo-simulation", daemon=True)
        if isinstance(controller, str) and controller not in ("fixed", "maxpressure"):
            raise ValueError(f"unknown controller {controller!r}: use fixed or maxpressure")
        self._use_libsumo = scenario.use_libsumo and not gui
        already = loaded_binding()
        if already is not None and already != self._use_libsumo:
            have, need = ("libsumo", "traci") if already else ("traci", "libsumo")
            raise ValueError(
                f"RESCO is already loaded with {have} in this process, but this run needs "
                f"{need}; load it with the right binding before anything else does"
            )
        self._scenario = scenario
        self._commands = commands
        self._events = events
        self._controller_choice = controller
        self._gui = gui
        self._stop_event = stop or threading.Event()
        self._on_log = on_log
        self._tripinfo = tripinfo
        self._on_network = on_network
        self._gui_delay_ms = max(0, gui_delay_ms)
        self._last_network: NetworkSnapshot | None = None
        self._ambulance_road: dict[str, str] = {}  # vehicle -> last road seen
        self._arrived: set[str] = set()
        # Simulator-thread state (touched only inside run()).
        self._holds: dict[str, tuple[int, float]] = {}  # signal -> (phase, until)
        self._preempted: dict[str, tuple[int, str]] = {}  # signal -> (phase, vehicle)
        self._ambulances: dict[str, AmbulanceSpec] = {}
        self._targets: dict[str, str] = {}  # vehicle -> hospital
        #: Exception that ended the run, if any.
        self.error: BaseException | None = None
        #: Ids of the threads that called into SUMO (should be exactly {self.ident}).
        self.sumo_thread_ids: set[int] = set()

    # --- thread entry ----------------------------------------------------------------------

    def run(self) -> None:
        """Run the simulation to scenario.end_time (or until stop is set).

        Requires: called by ``start()`` (on this thread).
        Effects:  starts SUMO, steps it, publishes events, applies commands, closes SUMO and
                  the EventBus. On failure, stores the exception in ``error``.
        """
        try:
            self._run()
        except BaseException as exc:  # reported through self.error, never lost
            self.error = exc
            logger.exception("simulation failed")
        finally:
            if self._on_network is not None:
                last = self._last_network
                self._on_network(NetworkSnapshot(
                    sim_time=0.0 if last is None else last.sim_time,
                    edge_times={} if last is None else last.edge_times,
                    vehicles={} if last is None else last.vehicles,
                    ended=True,
                ))  # fmt: skip
            self._events.close()

    def _touch(self) -> None:
        self.sumo_thread_ids.add(threading.get_ident())

    def _log(self, sim_time: float, message: str, signal_id: str | None = None) -> None:
        entry = LogEntry(
            sim_time=sim_time, source="simulator", message=message, signal_id=signal_id
        )
        if self._on_log is not None:
            self._on_log(entry)
        else:
            logger.info("t=%.0f %s", sim_time, message)

    def _run(self) -> None:
        scenario = self._scenario
        mods = load_resco(use_libsumo=self._use_libsumo)
        conn = mods.traffic_signal.traci  # the binding RESCO's Signal uses: one connection
        graph = RoadGraph.from_net_xml(scenario.network)
        scenario.validate_against(graph)

        self._touch()
        conn.start(self._sumo_command())
        try:
            signals = self._make_signals(conn, mods)
            directions = dict(mods.config.directions)
            controller = self._resolve_controller(signals, mods)
            self._insert_ambulances(conn, graph)
            now = float(conn.simulation.getTime())
            obs = mods.states.mplight(signals)
            tele = {s: build_telemetry(sig, obs[s], now, directions) for s, sig in signals.items()}

            while not self._stop_event.is_set() and now < scenario.end_time:
                self._touch()
                self._apply_commands(conn, signals, now)
                for s, sig in signals.items():
                    sig.switch_phase(self._desired_phase(s, sig, tele[s], now, controller))
                departed: list[str] = []
                arrived: list[str] = []
                # The last step is shortened so SUMO is never stepped past its --end time.
                seconds = min(scenario.step_length, math.ceil(scenario.end_time - now))
                for _ in range(seconds):
                    conn.simulationStep()
                    for sig in signals.values():
                        sig.step()
                    departed.extend(conn.simulation.getDepartedIDList())
                    arrived.extend(conn.simulation.getArrivedIDList())
                now = float(conn.simulation.getTime())
                for sig in signals.values():
                    sig.observe()
                obs = mods.states.mplight(signals)
                for s, sig in signals.items():
                    tele[s] = build_telemetry(sig, obs[s], now, directions)
                    self._events.put(TrafficEvent.traffic_update(tele[s]))
                for vehicle_id in departed:
                    self._publish_dispatch(vehicle_id, now)
                self._publish_network(conn, graph, arrived, now)
        finally:
            self._touch()
            conn.close()

    # --- setup -----------------------------------------------------------------------------

    def _sumo_command(self) -> list[str]:
        s = self._scenario
        cmd = [
            sumolib.checkBinary("sumo-gui" if self._gui else "sumo"),
            "--net-file", str(s.network),
            "--route-files", str(s.routes),
            "--seed", str(s.seed),
            "--step-length", "1",
            "--begin", "0",
            "--end", str(s.end_time),
            "--time-to-teleport", "-1",
            "--no-warnings", "true",
            "--no-step-log", "true",
        ]  # fmt: skip
        if self._gui:
            cmd += ["--delay", str(self._gui_delay_ms), "--start", "true",
                    "--window-size", "1200,950", "--window-pos", "40,40"]  # fmt: skip
            settings = Path(self._scenario.network).resolve().parents[0] / "gui-settings.xml"
            repo_settings = Path(__file__).resolve().parents[2] / "config" / "gui-settings.xml"
            for candidate in (settings, repo_settings):
                if candidate.is_file():
                    cmd += ["--gui-settings-file", str(candidate)]
                    break
        if self._tripinfo is not None:
            cmd += ["--tripinfo-output", str(self._tripinfo)]
            cmd += ["--tripinfo-output.write-unfinished", "true"]
        return cmd

    def _make_signals(self, conn: Any, mods: RescoModules) -> dict[str, Any]:
        signals = {s: mods.traffic_signal.Signal(conn, s) for s in conn.trafficlight.getIDList()}
        for sig in signals.values():
            sig.signals = signals  # RESCO's way of letting signals see their neighbours
            sig.observe()
        return signals

    def _resolve_controller(
        self, signals: dict[str, Any], mods: RescoModules
    ) -> BaselineController:
        choice = self._controller_choice
        if not isinstance(choice, str):
            return choice
        if choice == "fixed":
            return FixedTimeController({s: len(sig.green_phases) for s, sig in signals.items()})
        pairs = [list(p) for p in mods.config.phase_pairs]
        return MaxPressureController(pairs, dict(mods.config.directions))

    def _insert_ambulances(self, conn: Any, graph: RoadGraph) -> None:
        if not self._scenario.ambulances:
            return
        conn.vehicletype.copy("DEFAULT_VEHTYPE", AMBULANCE_TYPE)
        conn.vehicletype.setVehicleClass(AMBULANCE_TYPE, "emergency")
        conn.vehicletype.setColor(AMBULANCE_TYPE, (255, 0, 0, 255))
        entry = {h: next(e.id for e in graph.edges.values() if e.to_node == h)
                 for h in self._scenario.hospitals}  # fmt: skip
        for amb in self._scenario.ambulances:
            options = [amb.hospital] if amb.hospital else list(self._scenario.hospitals)
            routes = {h: conn.simulation.findRoute(amb.origin_edge, entry[h]) for h in options}
            reachable = [h for h in options if routes[h].edges]
            if not reachable:
                self._log(0.0, f"skipped ambulance {amb.vehicle_id}: no route from "
                               f"{amb.origin_edge} to {', '.join(options)}")  # fmt: skip
                continue
            hospital = min(reachable, key=lambda h: routes[h].travelTime)
            route_id = f"route_{amb.vehicle_id}"
            conn.route.add(route_id, list(routes[hospital].edges))
            conn.vehicle.add(
                amb.vehicle_id, route_id, typeID=AMBULANCE_TYPE, depart=str(amb.depart)
            )
            self._ambulances[amb.vehicle_id] = amb
            self._targets[amb.vehicle_id] = hospital

    # --- per step --------------------------------------------------------------------------

    def _apply_commands(self, conn: Any, signals: dict[str, Any], now: float) -> None:
        for issued in self._commands.drain():
            sid = issued.signal_id
            match issued.command:
                case SetPhase(phase_index=phase, min_seconds=seconds) if sid in signals:
                    if self._valid_phase(signals, sid, phase, now):
                        self._holds[sid] = (phase, now + seconds)
                case Preempt(phase_index=phase, vehicle_id=vehicle) if sid in signals:
                    holder = self._preempted.get(sid)
                    if holder is not None and holder[1] != vehicle:
                        self._log(now, f"ignored preempt by {vehicle}: held by {holder[1]}", sid)
                    elif self._valid_phase(signals, sid, phase, now):
                        self._preempted[sid] = (phase, vehicle)
                        self._holds.pop(sid, None)
                case ReleasePreemption(vehicle_id=vehicle) if sid in signals:
                    holder = self._preempted.get(sid)
                    if holder is not None and holder[1] == vehicle:
                        del self._preempted[sid]
                    else:
                        self._log(now, f"ignored release by {vehicle}: not the holder", sid)
                case Reroute(vehicle_id=vehicle, edges=edges):
                    try:
                        conn.vehicle.setRoute(vehicle, list(edges))
                    except Exception as exc:  # traci and libsumo raise different classes
                        self._log(now, f"reroute of {vehicle} failed: {exc}")
                case Alert(message=message):
                    self._log(now, f"alert from {issued.issued_by}: {message}")
                case _:
                    self._log(now, f"ignored command for unknown signal {sid}: {issued.command}")

    def _valid_phase(self, signals: dict[str, Any], sid: str, phase: int, now: float) -> bool:
        if phase < len(signals[sid].green_phases):
            return True
        self._log(now, f"ignored phase {phase}: out of range", signal_id=sid)
        return False

    def _desired_phase(
        self,
        signal_id: str,
        signal: Any,
        telemetry: TelemetryRecord,
        now: float,
        controller: BaselineController,
    ) -> int:
        if signal_id in self._preempted:
            return self._preempted[signal_id][0]
        hold = self._holds.get(signal_id)
        if hold is not None and now < hold[1]:
            return hold[0]
        return controller.choose(telemetry, float(signal.time_in_phase))

    def _publish_network(self, conn: Any, graph: RoadGraph, arrived: list[str], now: float) -> None:
        if self._on_network is None:
            return
        self._arrived.update(v for v in arrived if v in self._ambulances)
        present = set(conn.vehicle.getIDList())
        vehicles: dict[str, VehicleStatus] = {}
        for vid in self._ambulances:
            if vid in present:
                self._ambulance_road[vid] = str(conn.vehicle.getRoadID(vid))
            if vid in self._ambulance_road:
                vehicles[vid] = VehicleStatus(vid, self._ambulance_road[vid], vid in self._arrived)
        times = {e: max(0.0, float(conn.edge.getTraveltime(e))) for e in graph.edges}
        self._last_network = NetworkSnapshot(sim_time=now, edge_times=times, vehicles=vehicles)
        self._on_network(self._last_network)

    def _publish_dispatch(self, vehicle_id: str, now: float) -> None:
        amb = self._ambulances.get(vehicle_id)
        if amb is None:
            return
        self._events.put(
            TrafficEvent.emergency_dispatch(
                vehicle_id=vehicle_id,
                origin_edge=amb.origin_edge,
                severity=amb.severity,
                sim_time=now,
                target_hospital=self._targets[vehicle_id],
            )
        )
