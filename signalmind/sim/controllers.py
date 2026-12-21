"""Baseline controllers for signals that no agent is currently driving.

``--controller fixed`` and ``--controller maxpressure`` select these; they are also the
baselines for docs/RESULTS.md. Both are pure functions of the latest telemetry, so the
simulator thread can call them without locks.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from types import MappingProxyType
from typing import Protocol

from signalmind.model import TelemetryRecord


class BaselineController(Protocol):
    """Chooses the next green phase of one signal from its latest telemetry."""

    def choose(self, telemetry: TelemetryRecord, time_in_phase: float) -> int:
        """Return the phase the signal should show next.

        Requires: telemetry is the signal's latest record; time_in_phase >= 0.
        Effects:  none.

        Args:
            telemetry: latest measurements of the signal.
            time_in_phase: seconds since the current green phase started.
        Returns:
            A valid phase index for that signal.
        """
        ...


class FixedTimeController:
    """Cycles through the green phases in order, each for ``green_seconds``.

    Mirrors grid4x4's own SUMO program (10 s green per phase, yellow added by the signal
    wrapper on each switch). Immutable after construction.
    """

    def __init__(self, num_phases: Mapping[str, int], green_seconds: float = 10.0) -> None:
        """Create the controller.

        Requires: every value of num_phases >= 1; green_seconds > 0.
        Effects:  copies num_phases.

        Args:
            num_phases: signal id -> number of green phases.
            green_seconds: green time per phase.
        Raises:
            ValueError: if green_seconds <= 0 or a signal has no phase.
        """
        if green_seconds <= 0:
            raise ValueError(f"green_seconds must be > 0, got {green_seconds}")
        if any(n < 1 for n in num_phases.values()):
            raise ValueError("every signal needs >= 1 green phase")
        self._num_phases = MappingProxyType(dict(num_phases))
        self._green = float(green_seconds)

    def choose(self, telemetry: TelemetryRecord, time_in_phase: float) -> int:
        """Keep the current phase until green_seconds have passed, then move to the next.

        Requires: telemetry.signal_id was given to the constructor.
        Effects:  none.

        Args:
            telemetry: latest measurements of the signal.
            time_in_phase: seconds since the current green phase started.
        Returns:
            The current phase, or the next one (wrapping to 0 after the last).
        Raises:
            KeyError: if the signal is unknown.
        """
        n = self._num_phases[telemetry.signal_id]
        if time_in_phase < self._green:
            return telemetry.current_phase
        return (telemetry.current_phase + 1) % n


class MaxPressureController:
    """Max-pressure control: pick the phase whose two movements have the most pressure.

    Uses the MPLight observation (current phase, then one pressure per movement), so it
    sees exactly the inputs the trained model sees. Phase i serves the two movements in
    ``phase_pairs[i]``. Ties keep the current phase if it is among the best, otherwise the
    lowest index wins. Immutable after construction.
    """

    def __init__(self, phase_pairs: Sequence[Sequence[str]], directions: Mapping[str, int]) -> None:
        """Create the controller.

        Requires: every movement named in phase_pairs is a key of directions.
        Effects:  copies its arguments.

        Args:
            phase_pairs: for each phase, the two movements it serves (e.g. ["S-S", "N-N"]).
            directions: movement name -> index in the observation's pressure part.
        Raises:
            KeyError: if a movement is not in directions.
        """
        self._pairs = tuple((directions[a], directions[b]) for a, b in phase_pairs)
        self._obs_len = 1 + len(directions)

    def choose(self, telemetry: TelemetryRecord, time_in_phase: float) -> int:
        """Return the phase with the highest summed movement pressure.

        Requires: telemetry.mplight_obs has 1 + len(directions) entries.
        Effects:  none.

        Args:
            telemetry: latest measurements of the signal.
            time_in_phase: unused (max-pressure decides every step).
        Returns:
            The best phase index.
        Raises:
            ValueError: if the observation has the wrong length.
        """
        obs = telemetry.mplight_obs
        if len(obs) != self._obs_len:
            raise ValueError(f"mplight_obs must have {self._obs_len} entries, got {len(obs)}")
        pressure = obs[1:]
        scores = [pressure[a] + pressure[b] for a, b in self._pairs]
        best = max(scores)
        current = telemetry.current_phase
        if current < len(scores) and scores[current] == best:
            return current
        return scores.index(best)
