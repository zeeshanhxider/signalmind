"""PressureAgent: wakes on congestion, asks MPLight for the best phase, applies it, exits."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from signalmind.agents.base import AgentContext, AgentResult
from signalmind.dsl import DEFAULT_MIN_GREEN
from signalmind.model import LogEntry, SetPhase


class PhasePolicy(Protocol):
    """Anything that scores phases from an MPLight observation (MplightPolicy, or a fake)."""

    def q_values(self, obs: Sequence[float]) -> tuple[float, ...]:
        """Return one score per phase (higher is better)."""
        ...


class PressureAgent:
    """The MPLight agent (Chen et al., AAAI 2020), run on demand for one intersection.

    Stateless apart from the (thread-safe) policy, so many runs can happen at once on
    different worker threads.
    """

    name = "pressure_agent"

    def __init__(self, policy: PhasePolicy) -> None:
        """Create the agent.

        Requires: policy scores the MPLight observations found in telemetry.
        Effects:  none.

        Args:
            policy: usually an MplightPolicy.
        """
        self._policy = policy

    def run(self, ctx: AgentContext) -> AgentResult:
        """Choose and apply the best phase for the event's intersection.

        Requires: ctx.event is a TRAFFIC_UPDATE for a signal of ctx.grid.
        Effects:  if the signal is held for an ambulance, or the event has no telemetry,
                  does nothing. Otherwise asks the policy for Q-values, picks the best phase
                  among the signal's phases, and calls ``grid.apply_command(signal,
                  SetPhase(phase, min_green), "pressure_agent")``, with min_green taken from
                  the trigger's ``min_green`` argument (default DEFAULT_MIN_GREEN). Logs the
                  decision with its Q-value either way.

        Args:
            ctx: the firing's context.
        Returns:
            acted=True if the SetPhase was accepted by the grid.
        """
        event = ctx.event
        tele, signal = event.telemetry, event.signal_id
        if tele is None or signal is None:
            return AgentResult(self.name, False, "ignored: event has no telemetry")
        state = ctx.grid.state(signal)
        if state.held_by is not None:
            message = f"skipped: held for {state.held_by}"
            ctx.log(LogEntry(event.sim_time, self.name, message, signal))
            return AgentResult(self.name, False, message)

        q = self._policy.q_values(tele.mplight_obs)
        phase = max(range(min(state.num_phases, len(q))), key=q.__getitem__)
        raw = ctx.call.arg("min_green")  # 0 is valid: only None means "absent"
        min_green = DEFAULT_MIN_GREEN if raw is None else float(raw)
        # apply_command re-checks the hold atomically: if an ambulance took the signal since
        # the check above, the command is rejected and nothing reaches SUMO.
        accepted = ctx.grid.apply_command(signal, SetPhase(phase, min_green), self.name)
        scores = ", ".join(f"{v:.2f}" for v in q)
        outcome = f"set for >= {min_green:g} s" if accepted else "rejected (held)"
        message = f"MPLight chose phase {phase} (Q={q[phase]:.2f}; all: {scores}): {outcome}"
        ctx.log(LogEntry(event.sim_time, self.name, message, signal))
        return AgentResult(self.name, accepted, message)
