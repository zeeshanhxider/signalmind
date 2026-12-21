"""A plain-text dashboard: one block of status lines, printed periodically by the app."""

from __future__ import annotations

from collections.abc import Iterable, Mapping

from signalmind.model import LogEntry


def render_dashboard(
    *,
    sim_time: float,
    events: int,
    agents_started: int,
    skipped: int,
    held: Mapping[str, str],
    recent: Iterable[LogEntry],
) -> str:
    """Render the current status as text.

    Requires: nothing.
    Effects:  none (pure).

    Args:
        sim_time: simulation time in seconds.
        events: events dispatched so far.
        agents_started: agent runs started so far.
        skipped: firings suppressed by cooldowns.
        held: signal -> emergency vehicle holding it.
        recent: the latest log entries, oldest first.
    Returns:
        A multi-line string.
    """
    held_text = ", ".join(f"{s}({v})" for s, v in sorted(held.items())) or "none"
    lines = [
        f"t={sim_time:5.0f} s | events {events} | agents {agents_started} | "
        f"cooldown-skipped {skipped} | held: {held_text}"
    ]
    for entry in recent:
        where = f" [{entry.signal_id}]" if entry.signal_id else ""
        lines.append(f"   {entry.sim_time:6.0f}s {entry.source}{where}: {entry.message}")
    return "\n".join(lines)
