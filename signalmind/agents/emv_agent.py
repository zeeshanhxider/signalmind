"""EmvAgent: EMVLight-style dynamic routing and signal pre-emption for one ambulance trip."""

from __future__ import annotations

from collections.abc import Callable

from signalmind.adt import CityGrid
from signalmind.agents.base import AgentContext, AgentResult
from signalmind.dsl import NEAREST_HOSPITAL
from signalmind.model import LogEntry, Preempt, ReleasePreemption, Reroute, TrafficEvent
from signalmind.routing import find_route


class EmvAgent:
    """Guides one emergency vehicle to a hospital (based on Su et al., AAAI 2022, EMVLight).

    For every simulator step until the vehicle arrives:
    1. read where the vehicle is and the live travel times (the grid's latest
       NetworkSnapshot);
    2. release every signal it has already passed (release behind);
    3. compute the fastest route from the next junction to the hospital with the recursive
       ``find_route``; if it differs from the route the vehicle is following, issue a Reroute;
    4. pre-empt the next junction's signal on the phase that serves the vehicle's turn
       (green wave), through ``CityGrid.apply_command`` (so a light held by another ambulance
       is never taken over); if a re-route changes the turn at a junction already held, the
       hold is moved to the new turn's phase.
    Every pre-emption is released in ``finally``, so a stop request, an error or the end of the
    simulation can never leave a light held. Left out of EMVLight: its learned (RL) signal
    agents; routing and pre-emption here are rule-based (see docs/PAPERS.md).
    """

    name = "emv_agent"

    def __init__(
        self, *, step_timeout: float = 30.0, on_step: Callable[[], None] | None = None
    ) -> None:
        """Create the agent.

        Requires: step_timeout > 0.
        Effects:  none.

        Args:
            step_timeout: real seconds to wait for the next simulator step before giving up.
            on_step: called after each processed step (tests use it to pace a fake simulator).
        """
        self._timeout = step_timeout
        self._on_step = on_step

    def run(self, ctx: AgentContext) -> AgentResult:
        """Guide the event's vehicle to its hospital, then exit.

        Requires: ctx.event is an EMERGENCY_DISPATCH; the simulator feeds the grid with
                  NetworkSnapshots that include this vehicle.
        Effects:  issues Reroute, Preempt and ReleasePreemption commands through ctx.grid and
                  logs the trip. On return no signal is held for this vehicle.

        Args:
            ctx: the firing's context.
        Returns:
            acted=True if the vehicle arrived; the message reports trip time and re-routes.
        """
        event, grid = ctx.event, ctx.grid
        vehicle = event.vehicle_id
        if vehicle is None:
            return AgentResult(self.name, False, "ignored: event has no vehicle")
        graph = grid.graph
        target_arg = ctx.call.arg("target")
        target = (
            event.target_hospital if target_arg in (None, NEAREST_HOSPITAL) else str(target_arg)
        )
        if target is None:  # nearest hospital not chosen by the simulator: pick it now
            target = min(sorted(grid.hospitals), key=lambda h: _free_flow_eta(grid, event, h))

        held: dict[str, int] = {}  # junction -> phase held for the vehicle
        reroutes = preempts = 0
        followed: tuple[str, ...] | None = None
        seen = -1.0
        outcome, arrived_at = "stopped", None
        try:
            while not ctx.stop.is_set():
                snap = grid.wait_for_network(seen, timeout=self._timeout)
                if snap is None:
                    outcome = "no simulator update"
                    break
                seen = snap.sim_time
                status = snap.vehicles.get(vehicle)
                if status is not None and status.arrived:
                    outcome, arrived_at = "arrived", snap.sim_time
                    break
                if snap.ended:
                    outcome = "simulation ended before arrival"
                    break
                if status is not None and status.edge_id in graph.edges:
                    edge = graph.edge(status.edge_id)
                    junction = edge.to_node
                    for passed in sorted(set(held) - {junction}):  # release behind
                        grid.apply_command(passed, ReleasePreemption(vehicle), self.name)
                        del held[passed]
                    route = (
                        None
                        if junction == target
                        else find_route(graph, snap.edge_times, junction, target)
                    )
                    if route is not None:
                        full = (edge.id, *route.edges)
                        remaining = (
                            followed[followed.index(edge.id) :]
                            if followed is not None and edge.id in followed
                            else None
                        )
                        if remaining != full:
                            grid.send(Reroute(vehicle, full), self.name)
                            reroutes += followed is not None
                            followed = full
                        phase = (
                            graph.phase_for(junction, edge.id, route.edges[0])
                            if junction in graph.signals
                            else None
                        )
                        # (Re-)pre-empt when the junction is not held yet, or when a re-route
                        # changed the turn: otherwise the ambulance would wait at red behind
                        # its own hold.
                        if phase is not None and held.get(junction) != phase:
                            if grid.apply_command(junction, Preempt(phase, vehicle), self.name):
                                preempts += junction not in held
                                held[junction] = phase
                if self._on_step is not None:
                    self._on_step()
        finally:
            for signal in sorted(set(held) | grid.held_by(vehicle)):
                grid.apply_command(signal, ReleasePreemption(vehicle), self.name)

        if arrived_at is not None:
            message = (
                f"{vehicle} arrived at {target}: trip {arrived_at - event.sim_time:.0f} s, "
                f"{reroutes} re-route(s), {preempts} pre-emption(s)"
            )
        else:
            message = f"{vehicle} {outcome}: {reroutes} re-route(s), {preempts} pre-emption(s)"
        grid_time = grid.now
        ctx.log(LogEntry(max(grid_time, event.sim_time), self.name, message))
        return AgentResult(self.name, arrived_at is not None, message)


def _free_flow_eta(grid: CityGrid, event: TrafficEvent, hospital: str) -> float:
    """Free-flow travel time from the event's origin edge to a hospital (inf if unreachable)."""
    origin = grid.graph.edges.get(event.origin_edge or "")
    if origin is None:
        return float("inf")
    route = find_route(grid.graph, {}, origin.to_node, hospital)
    return float("inf") if route is None else route.seconds
