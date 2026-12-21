"""Evaluate SignalMind and write docs/RESULTS.md.

Usage::

    python scripts/evaluate.py                 # full hour per run, writes docs/RESULTS.md
    python scripts/evaluate.py --seconds 300 --out /tmp/results.md   # quick check

Fairness rule (CLAUDE.md): every run uses the same SUMO seed and the held-out demand file
grid4x4_5.rou.xml, which the model never saw in training.

Part 1, controllers: fixed time vs max pressure vs MPLight (the trained model on every
signal), no agents. Metrics from SUMO's tripinfo (background vehicles that finished):
average delay (timeLoss), waiting time and trip time; plus the average queue (halted
vehicles per signal per control step, from telemetry).

Part 2, ambulances: five ambulances from different edges, with and without the EmvAgent
(fixed-time baseline in both, so only the agent differs). Metric: each ambulance's trip
time from tripinfo, plus the background delay, to show the cost to other traffic.
"""

from __future__ import annotations

import argparse
import dataclasses
import statistics
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parent.parent

AMBULANCES = [  # (id, depart s, origin edge, severity): spread over the hour, all four sides
    ("amb_w", 300.0, "left1A1", 3),
    ("amb_s", 900.0, "bottom2C0", 4),
    ("amb_n", 1500.0, "top0A3", 3),
    ("amb_e", 2100.0, "right2D2", 5),
    ("amb_w2", 2700.0, "left3A3", 2),
]
NO_TRIGGERS = "# baseline only\n"
EMV_ONLY = 'trigger "ambulance" on emergency_dispatch at any run emv_agent();\n'


def parse_tripinfo(path: Path, ambulances: set[str]) -> dict[str, Any]:
    """Average delay/wait/duration of finished background trips, and each ambulance's trip."""
    delays, waits, durations, amb = [], [], [], {}
    for trip in ET.parse(path).getroot().iter("tripinfo"):
        if float(trip.get("arrival", "-1")) < 0:
            continue  # did not finish within the run
        vid = trip.attrib["id"]
        if vid in ambulances:
            amb[vid] = float(trip.attrib["duration"])
            continue
        delays.append(float(trip.attrib["timeLoss"]))
        waits.append(float(trip.attrib["waitingTime"]))
        durations.append(float(trip.attrib["duration"]))
    return {
        "finished": len(durations),
        "delay": statistics.fmean(delays) if delays else float("nan"),
        "wait": statistics.fmean(waits) if waits else float("nan"),
        "trip": statistics.fmean(durations) if durations else float("nan"),
        "ambulances": amb,
    }


def run_case(
    seconds: float, controller: str, policy_text: str, with_ambulances: bool
) -> dict[str, Any]:
    """Run one configuration of the full system and collect its metrics."""
    from signalmind.app.system import SignalMindSystem
    from signalmind.dsl import load_policy
    from signalmind.model import EventType, TrafficEvent
    from signalmind.sim import AmbulanceSpec, load_scenario

    scenario = load_scenario(REPO / "config" / "city.yaml")
    ambulances = tuple(
        AmbulanceSpec(vid, depart, edge, sev) for vid, depart, edge, sev in AMBULANCES
        if depart < seconds - 60
    ) if with_ambulances else ()  # fmt: skip
    scenario = dataclasses.replace(scenario, end_time=seconds, ambulances=ambulances)
    loaded = load_policy(policy_text)
    assert loaded.program is not None, loaded.errors
    queues: list[int] = []

    def observe(event: TrafficEvent) -> None:
        if event.type is EventType.TRAFFIC_UPDATE and event.telemetry is not None:
            queues.append(sum(event.telemetry.queue_by_direction))

    with tempfile.TemporaryDirectory() as tmp:
        tripinfo = Path(tmp) / "tripinfo.xml"
        system = SignalMindSystem(scenario, loaded.program, controller=controller,
                                  tripinfo=tripinfo, on_event=observe)  # fmt: skip
        started = time.monotonic()
        system.start()
        system.join()
        if system.error is not None:
            raise RuntimeError(f"{controller} run failed: {system.error!r}")
        result = parse_tripinfo(tripinfo, {a.vehicle_id for a in ambulances})
    result["queue"] = statistics.fmean(queues) if queues else float("nan")
    result["wall"] = time.monotonic() - started
    result["held_at_end"] = dict(system.held_at_end())
    result["log"] = [e.message for e in system.log.snapshot() if e.source == "emv_agent"]
    print(f"  {controller:11s} {'+EMV' if 'emv' in policy_text else '    '} "
          f"{result['wall']:.0f}s wall, delay {result['delay']:.1f}s", flush=True)  # fmt: skip
    return result


def pct(new: float, base: float) -> str:
    """Percentage change from base to new, signed."""
    return f"{(new - base) / base * 100:+.1f}%"


def write_report(out: Path, seconds: float, ctrl: dict[str, dict[str, Any]],
                 without: dict[str, Any], with_emv: dict[str, Any]) -> None:  # fmt: skip
    """Write the Markdown results."""
    from signalmind.sim import load_scenario

    seed = load_scenario(REPO / "config" / "city.yaml").seed
    f, m, p = ctrl["fixed"], ctrl["maxpressure"], ctrl["mplight"]
    lines = [
        "# Results",
        "",
        f"Generated by `scripts/evaluate.py` on {datetime.now(UTC):%Y-%m-%d %H:%M} UTC.",
        f"Every run: grid4x4 (16 signals), held-out demand file `grid4x4_5.rou.xml`, SUMO seed "
        f"{seed}, {seconds:.0f} simulated seconds, 5 s control steps, libsumo.",
        "",
        "## 1. Signal controllers (no agents)",
        "",
        "| Controller | Avg delay (s) | Avg waiting (s) | Avg trip time (s) "
        "| Avg queue (veh/signal) | Trips finished |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for name, label in (("fixed", "Fixed time (10 s/phase)"), ("maxpressure", "Max pressure"),
                        ("mplight", "MPLight (trained, 100 episodes)")):  # fmt: skip
        r = ctrl[name]
        lines.append(f"| {label} | {r['delay']:.1f} | {r['wait']:.1f} | {r['trip']:.1f} | "
                     f"{r['queue']:.2f} | {r['finished']} |")  # fmt: skip
    best = min(ctrl, key=lambda k: ctrl[k]["delay"])
    vs_fixed, vs_mp = pct(p["delay"], f["delay"]), pct(p["delay"], m["delay"])
    lines += [
        "",
        f"**Interpretation:** MPLight changes average delay by {vs_fixed} versus fixed time "
        f"and by {vs_mp} versus max pressure; the lowest delay here is **{best}**.",
        "",
        "## 2. Ambulances with and without the EmvAgent",
        "",
        "Fixed-time baseline in both runs, so the only difference is the EmvAgent (dynamic "
        "re-routing + green-wave pre-emption).",
        "",
        "| Ambulance | Origin | Trip without EmvAgent (s) | Trip with EmvAgent (s) | Change |",
        "|---|---|---:|---:|---:|",
    ]
    a0, a1 = without["ambulances"], with_emv["ambulances"]
    bg_change = pct(with_emv["delay"], without["delay"])
    pairs = []
    for vid, depart, edge, _ in AMBULANCES:
        if vid in a0 or vid in a1:
            t0, t1 = a0.get(vid), a1.get(vid)
            change = pct(t1, t0) if t0 and t1 else "n/a"
            lines.append(f"| {vid} (t={depart:.0f}s) | {edge} | "
                         f"{f'{t0:.0f}' if t0 else 'did not arrive'} | "
                         f"{f'{t1:.0f}' if t1 else 'did not arrive'} | {change} |")  # fmt: skip
            if t0 and t1:
                pairs.append((t0, t1))
    if pairs:
        m0 = statistics.fmean(t for t, _ in pairs)
        m1 = statistics.fmean(t for _, t in pairs)
        lines.append(f"| **mean** | | **{m0:.0f}** | **{m1:.0f}** | **{pct(m1, m0)}** |")
    lines += [
        "",
        f"Background traffic in the same runs: average delay {without['delay']:.1f} s "
        f"without and {with_emv['delay']:.1f} s with the EmvAgent ({bg_change}).",
        "",
        "**Interpretation:** "
        + (
            f"the EmvAgent changes mean ambulance trip time by {pct(m1, m0)}"
            if pairs
            else "no ambulance pair finished in this run"
        )  # fmt: skip
        + ", at the background-delay cost shown above. Signals held at the end of the run: "
        + (", ".join(with_emv["held_at_end"]) or "none")
        + ".",
        "",
        "## Known limitations",
        "",
        "- Training is not reproducible run to run: RESCO ignores its `seed` option and starts "
        "SUMO with `--random`, so retraining gives a slightly different model.",
        "- Evaluation uses one held-out demand file and one seed; the numbers are a single "
        "sample, not an average over seeds.",
        "- MPLight was trained for 100 short episodes (about 6 minutes); longer training may "
        "change its ranking.",
        "- The EmvAgent reacts once per 5 s control step and the simulator does not wait for it, "
        "so a pre-emption can arrive a step late, and ambulance trip times vary by a few "
        "seconds between runs.",
        "",
    ]
    out.write_text("\n".join(lines))


def main(argv: list[str] | None = None) -> int:
    """Run every configuration and write the report. Returns the exit code."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--seconds", type=float, default=3600.0)
    parser.add_argument("--out", type=Path, default=REPO / "docs" / "RESULTS.md")
    args = parser.parse_args(argv)
    print("controllers:")
    ctrl = {c: run_case(args.seconds, c, NO_TRIGGERS, with_ambulances=False)
            for c in ("fixed", "maxpressure", "mplight")}  # fmt: skip
    print("ambulances:")
    without = run_case(args.seconds, "fixed", NO_TRIGGERS, with_ambulances=True)
    with_emv = run_case(args.seconds, "fixed", EMV_ONLY, with_ambulances=True)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    write_report(args.out, args.seconds, ctrl, without, with_emv)
    print(f"wrote {args.out}")
    for line in with_emv["log"]:
        print("  " + line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
