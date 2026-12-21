"""CityGrid: the shared repository between agents and the simulator thread."""

from __future__ import annotations

import threading
from collections.abc import Iterable, Mapping
from types import MappingProxyType

from signalmind.adt.intersection_state import IntersectionSnapshot, IntersectionState, Mode
from signalmind.model import (
    Alert,
    Command,
    IssuedCommand,
    NetworkSnapshot,
    Preempt,
    ReleasePreemption,
    Reroute,
    SetPhase,
    TelemetryRecord,
)
from signalmind.routing import RoadGraph
from signalmind.runtime import CommandBus


class CityGrid:
    """The city as the controller believes it to be, shared by all agents and the simulator.

    Abstraction function:
        AF = the city over the fixed road network ``graph``: for each signal s, the light
        AF(_states[s]) (phase, hold status); the hospitals ``hospitals``; for each signal
        with measurements, its latest TelemetryRecord ``_last_telemetry[s]``; and the current
        simulation time ``_clock``. Commands accepted by the grid are on their way to SUMO
        through ``_commands``.

    Rep invariant:
        the keys of _states are exactly graph.signals, and each state's num_phases equals
        graph.signals[s]; hospitals ⊆ graph.nodes; every key of _last_telemetry is a signal
        and equals its record's signal_id; _clock >= 0 and >= every stored telemetry time.

    Safety from rep exposure:
        _graph is immutable and _hospitals is a frozenset, so both are returned directly.
        States are returned only as frozen IntersectionSnapshots; mappings are returned as
        MappingProxyType views over fresh copies. TelemetryRecords are frozen.

    Thread safety:
        every public method holds ``_lock`` (an RLock) for its whole body, so each one is
        atomic. In particular, the hold check and the phase change in ``apply_command`` happen
        in one critical section (an ambulance's hold always wins), and an accepted command is
        put on the CommandBus inside the same critical section, so the bus order equals the
        order of state changes.
    """

    def __init__(self, graph: RoadGraph, hospitals: Iterable[str], commands: CommandBus) -> None:
        """Create the grid with every signal in NORMAL mode on phase 0.

        Requires: nothing (arguments are checked).
        Effects:  creates one IntersectionState per signal of graph.

        Args:
            graph: the road network.
            hospitals: junction ids of hospitals.
            commands: the bus accepted commands are put on, for the simulator thread.
        Raises:
            ValueError: if a hospital is not a node of graph.
        """
        self._graph = graph
        self._hospitals = frozenset(hospitals)
        missing = self._hospitals - graph.nodes
        if missing:
            raise ValueError(f"hospital(s) not in the road network: {sorted(missing)}")
        self._states = {s: IntersectionState(n) for s, n in graph.signals.items()}
        self._last_telemetry: dict[str, TelemetryRecord] = {}
        self._clock = 0.0
        self._commands = commands
        self._network: NetworkSnapshot | None = None
        self._lock = threading.RLock()
        # Signalled whenever a newer network snapshot arrives (EmvAgent waits on it).
        self._network_changed = threading.Condition(self._lock)
        self._check_rep()

    def _check_rep(self) -> None:
        assert set(self._states) == set(self._graph.signals), "states cover exactly the signals"
        assert all(st.num_phases == self._graph.signals[s] for s, st in self._states.items()), (
            "num_phases matches the network"
        )
        assert self._hospitals <= self._graph.nodes, "hospitals ⊆ graph nodes"
        assert all(
            s in self._states and r.signal_id == s for s, r in self._last_telemetry.items()
        ), "telemetry keyed by known signal"
        assert self._clock >= 0, "clock >= 0"
        assert all(r.sim_time <= self._clock for r in self._last_telemetry.values()), (
            "clock >= telemetry times"
        )
        assert self._network is None or self._network.sim_time <= self._clock, (
            "clock >= network time"
        )

    # --- commands ------------------------------------------------------------------------

    def apply_command(self, node_id: str, command: Command, agent: str) -> bool:
        """Apply a control command to one intersection.

        Requires: node_id is a signal of this grid; command is a SetPhase, Preempt or
                  ReleasePreemption whose phase (if any) is valid for that signal; agent is
                  non-blank.
        Effects:  if the node is held for an ambulance and command is not that vehicle's
                  Preempt/Release, the grid is unchanged and returns False; otherwise the
                  node's state reflects the command (state changes are stamped with the
                  grid's current time), the command is queued for the simulator, and returns
                  True. A ReleasePreemption for a vehicle that does not hold the node is
                  rejected the same way. Nothing is queued unless True is returned.

        Args:
            node_id: the intersection to change.
            command: the command to apply.
            agent: name of the issuing agent, for the log.
        Returns:
            True if the command took effect.
        Raises:
            KeyError: if node_id is not a signal of this grid.
            ValueError: if command is not a signal command, its phase is out of range, or
                agent is blank. In every error case the grid is unchanged.
        """
        with self._lock:
            self._check_rep()
            state = self._states[node_id]
            now = max(self._clock, state.since)
            # Build the envelope first: it validates agent, so a bad argument raises before
            # any state changes (no half-applied command).
            issued = (
                IssuedCommand(command, issued_by=agent, signal_id=node_id)
                if isinstance(command, SetPhase | Preempt | ReleasePreemption)
                else None
            )
            match command:
                case SetPhase(phase_index=phase):
                    accepted = state.set_phase(phase, now)
                case Preempt(phase_index=phase, vehicle_id=vehicle):
                    accepted = state.preempt(phase, vehicle, now)
                case ReleasePreemption(vehicle_id=vehicle):
                    accepted = state.release(vehicle, now)
                case _:
                    raise ValueError(
                        f"apply_command takes a signal command, got {type(command).__name__}; "
                        "use send() for Reroute and Alert"
                    )
            if accepted:
                assert issued is not None
                self._commands.put(issued)
            self._check_rep()
            return accepted

    def send(self, command: Reroute | Alert, agent: str) -> None:
        """Queue a command that does not act on a signal (Reroute, Alert) for the simulator.

        Requires: command is a Reroute or Alert; agent is non-blank.
        Effects:  the command is queued on the CommandBus with no signal.

        Args:
            command: the command.
            agent: name of the issuing agent.
        Raises:
            ValueError: if command is a signal command (use apply_command).
        """
        with self._lock:
            self._check_rep()
            if not isinstance(command, Reroute | Alert):
                raise ValueError(f"{type(command).__name__} acts on a signal: use apply_command()")
            self._commands.put(IssuedCommand(command, issued_by=agent))
            self._check_rep()

    # --- telemetry -----------------------------------------------------------------------

    def update_telemetry(self, record: TelemetryRecord) -> None:
        """Store the latest measurements of one signal.

        Requires: record.signal_id is a signal of this grid.
        Effects:  record becomes that signal's latest telemetry unless the stored record for
                  that signal is newer (later sim_time), in which case record is ignored; the
                  grid clock advances to record.sim_time if that is later.

        Args:
            record: the new measurements.
        Raises:
            KeyError: if record.signal_id is not a signal of this grid.
        """
        with self._lock:
            self._check_rep()
            if record.signal_id not in self._states:
                raise KeyError(record.signal_id)
            stored = self._last_telemetry.get(record.signal_id)
            if stored is None or record.sim_time >= stored.sim_time:
                self._last_telemetry[record.signal_id] = record
            self._clock = max(self._clock, record.sim_time)
            self._check_rep()

    def telemetry(self, node_id: str) -> TelemetryRecord | None:
        """Return the latest measurements of one signal, or None if none yet.

        Requires: nothing.
        Effects:  none.

        Args:
            node_id: the signal.
        Returns:
            The latest TelemetryRecord (immutable), or None.
        """
        with self._lock:
            self._check_rep()
            record = self._last_telemetry.get(node_id)
            self._check_rep()
            return record

    def latest_telemetry(self) -> Mapping[str, TelemetryRecord]:
        """Return the latest measurements of every signal that has some.

        Requires: nothing.
        Effects:  none.

        Returns:
            A read-only mapping signal -> TelemetryRecord, copied now (not a live view).
        """
        with self._lock:
            self._check_rep()
            view = MappingProxyType(dict(self._last_telemetry))
            self._check_rep()
            return view

    # --- network state (for the EmvAgent) -------------------------------------------------

    def update_network(self, snapshot: NetworkSnapshot) -> None:
        """Store the simulator's latest network snapshot and wake agents waiting for it.

        Requires: snapshot is a NetworkSnapshot.
        Effects:  snapshot becomes the latest one unless the stored snapshot is newer (an
                  ``ended`` snapshot of the same time still replaces it); every thread blocked
                  in wait_for_network is woken. The grid clock advances to snapshot.sim_time.

        Args:
            snapshot: the network state after one simulator step.
        """
        with self._lock:
            self._check_rep()
            old = self._network
            if (
                old is None
                or snapshot.sim_time > old.sim_time
                or (snapshot.sim_time == old.sim_time and snapshot.ended)
            ):
                self._network = snapshot
                self._clock = max(self._clock, snapshot.sim_time)
                self._network_changed.notify_all()
            self._check_rep()

    def network_snapshot(self) -> NetworkSnapshot | None:
        """Return the latest network snapshot, or None before the first one.

        Requires: nothing.
        Effects:  none.

        Returns:
            The latest NetworkSnapshot (immutable), or None.
        """
        with self._lock:
            self._check_rep()
            return self._network

    def wait_for_network(self, after: float, timeout: float) -> NetworkSnapshot | None:
        """Block until there is a snapshot newer than ``after`` (or the network has ended).

        Requires: timeout >= 0.
        Effects:  may block the calling thread for up to timeout seconds (the lock is released
                  while waiting).

        Args:
            after: simulation time of the last snapshot the caller has seen (-1 for none).
            timeout: maximum real seconds to wait.
        Returns:
            The latest snapshot if its sim_time > after, or if it is ``ended`` (so waiters
            learn that the simulation stopped); otherwise None after the timeout.
        """

        def ready() -> bool:
            snap = self._network
            return snap is not None and (snap.sim_time > after or snap.ended)

        with self._lock:
            self._check_rep()
            if not self._network_changed.wait_for(ready, timeout=timeout):
                return None
            return self._network

    # --- observers -----------------------------------------------------------------------

    def state(self, node_id: str) -> IntersectionSnapshot:
        """Return a frozen snapshot of one signal.

        Requires: nothing.
        Effects:  none.

        Args:
            node_id: the signal.
        Returns:
            Its state now.
        Raises:
            KeyError: if node_id is not a signal of this grid.
        """
        with self._lock:
            self._check_rep()
            snap = self._states[node_id].snapshot()
            self._check_rep()
            return snap

    def states(self) -> Mapping[str, IntersectionSnapshot]:
        """Return frozen snapshots of every signal, taken atomically.

        Requires: nothing.
        Effects:  none.

        Returns:
            A read-only mapping signal -> IntersectionSnapshot, copied now.
        """
        with self._lock:
            self._check_rep()
            view = MappingProxyType({s: st.snapshot() for s, st in self._states.items()})
            self._check_rep()
            return view

    def is_held(self, node_id: str) -> bool:
        """Tell whether a signal is held for an emergency vehicle.

        Requires: nothing.
        Effects:  none.

        Args:
            node_id: the signal.
        Returns:
            True if PREEMPTED.
        Raises:
            KeyError: if node_id is not a signal of this grid.
        """
        with self._lock:
            self._check_rep()
            held = self._states[node_id].mode is Mode.PREEMPTED
            self._check_rep()
            return held

    def held_by(self, vehicle_id: str) -> frozenset[str]:
        """Return every signal held by one emergency vehicle.

        Requires: nothing.
        Effects:  none.

        Args:
            vehicle_id: the vehicle.
        Returns:
            The signals whose hold belongs to vehicle_id (empty if none).
        """
        with self._lock:
            self._check_rep()
            held = frozenset(s for s, st in self._states.items() if st.held_by == vehicle_id)
            self._check_rep()
            return held

    @property
    def now(self) -> float:
        """The grid clock: the latest telemetry time seen (0 before any)."""
        with self._lock:
            self._check_rep()
            return self._clock

    @property
    def graph(self) -> RoadGraph:
        """The road network (immutable)."""
        return self._graph

    @property
    def hospitals(self) -> frozenset[str]:
        """Hospital junctions (immutable)."""
        return self._hospitals
