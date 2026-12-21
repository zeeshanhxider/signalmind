"""MplightBaseline: the trained MPLight model as the baseline controller for every signal."""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType

from signalmind.agents.mplight_policy import MplightPolicy
from signalmind.model import TelemetryRecord


class MplightBaseline:
    """``--controller mplight``: every signal follows MPLight's best phase each control step.

    This is how RESCO runs MPLight (a decision every step, for every signal), used as the
    third baseline in docs/RESULTS.md. It implements sim.BaselineController. Thread safety:
    the policy locks inference; the phase-count mapping is read-only.
    """

    def __init__(self, policy: MplightPolicy, num_phases: Mapping[str, int]) -> None:
        """Create the controller.

        Requires: every value of num_phases is in 1..policy.num_actions.
        Effects:  copies num_phases.

        Args:
            policy: the trained model.
            num_phases: signal id -> number of green phases.
        """
        self._policy = policy
        self._num_phases = MappingProxyType(dict(num_phases))

    def choose(self, telemetry: TelemetryRecord, time_in_phase: float) -> int:
        """Return MPLight's best phase among the signal's phases.

        Requires: telemetry.signal_id is a key of num_phases.
        Effects:  none.

        Args:
            telemetry: latest measurements (its mplight_obs is the model input).
            time_in_phase: unused.
        Returns:
            The best phase index.
        Raises:
            KeyError: if the signal is unknown.
        """
        n = min(self._num_phases[telemetry.signal_id], self._policy.num_actions)
        return self._policy.best_phase(telemetry.mplight_obs, num_phases=n)
