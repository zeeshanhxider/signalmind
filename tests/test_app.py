"""Tests for the command-line app (python -m signalmind) and its dashboard.

Partitions:
- dashboard rendering (pure): time, counters, held signals, latest log lines;
- a broken policy: exit code 2 and every error printed with its line, nothing started;
- a missing policy file: exit code 2;
- --gui with no X display (macOS/Linux): exit code 2 at once with a hint about XQuartz;
- the next dashboard time skips missed periods (no repeated blocks);
- (SUMO) the full system on policies/city.tp for 600 s: exit code 0, MPLight agents ran,
  the ambulance arrived through the EmvAgent, no signal held at the end;
- (SUMO) --controller mplight runs the trained model as the baseline for every signal.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from signalmind.app.__main__ import main
from signalmind.app.dashboard import render_dashboard
from signalmind.model import LogEntry

REPO = Path(__file__).resolve().parent.parent


def test_dashboard_render() -> None:
    text = render_dashboard(
        sim_time=125.0,
        events=320,
        agents_started=12,
        skipped=4,
        held={"B1": "amb1"},
        recent=(LogEntry(120.0, "pressure_agent", "MPLight chose phase 3", "C2"),),
    )
    assert "t=  125 s" in text
    assert "events 320" in text and "agents 12" in text and "cooldown-skipped 4" in text
    assert "B1(amb1)" in text
    assert "MPLight chose phase 3" in text and "C2" in text


def test_broken_policy_exits_2_with_errors(capsys: pytest.CaptureFixture[str]) -> None:
    code = main([str(REPO / "policies" / "broken.tp"), "--quiet"])
    out = capsys.readouterr()
    assert code == 2
    assert "line 4:" in out.err and "line 10:" in out.err


def test_missing_policy_file(capsys: pytest.CaptureFixture[str]) -> None:
    assert main([str(REPO / "policies" / "nope.tp")]) == 2
    assert "nope.tp" in capsys.readouterr().err


@pytest.mark.sumo
def test_full_system_city_policy(capsys: pytest.CaptureFixture[str]) -> None:
    code = main([str(REPO / "policies" / "city.tp"), "--seconds", "600", "--quiet"])
    out = capsys.readouterr().out
    assert code == 0, out
    assert "pressure_agent" in out
    assert "amb1 arrived" in out
    assert "held at end: none" in out


@pytest.mark.sumo
def test_mplight_controller(capsys: pytest.CaptureFixture[str]) -> None:
    empty = REPO / "tests" / "data_empty.tp"
    empty.write_text("# no triggers: baseline only\n")
    try:
        code = main([str(empty), "--seconds", "60", "--controller", "mplight", "--quiet"])
    finally:
        empty.unlink()
    assert code == 0, capsys.readouterr().out


def test_next_dashboard_time_skips_missed_periods() -> None:
    from signalmind.app.__main__ import next_dashboard_time

    assert next_dashboard_time(now=0.0, every=60.0) == 60.0
    assert next_dashboard_time(now=245.0, every=60.0) == 300.0
    assert next_dashboard_time(now=600.0, every=60.0) == 660.0  # no repeated blocks at the end


def test_gui_without_display_fails_fast(
    capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("DISPLAY", raising=False)
    monkeypatch.setattr("sys.platform", "darwin")
    assert main([str(REPO / "policies" / "city.tp"), "--gui"]) == 2
    assert "XQuartz" in capsys.readouterr().err
