"""Whitebox tests: the three race proofs from CLAUDE.md, plus SharedEventLog.

1. Counter: an unlocked read-modify-write counter loses updates under 8 threads with a tiny
   switch interval; LockedCounter never does. (The unsafe counter yields between its read and
   its write, the window that ``+=`` also has; CPython 3.12 rarely switches threads inside a
   bare ``+=``, but nothing guarantees it, so the window is made explicit to show the race
   reliably.)
2. Cooldown: a separate check-then-set lets several of 100 simultaneous events fire (the
   test forces the interleaving with a barrier between check and set, so the bug shows
   every run); CooldownTracker.try_acquire (check and set in one critical section) cannot be
   split that way and fires exactly once.
3. Ambulance vs MPLight on one signal: PressureAgent-style SetPhase calls race with an
   EmvAgent-style Preempt; because CityGrid does the hold check and the change under one
   lock, once the Preempt is accepted no SetPhase is ever accepted and the signal ends on
   the ambulance's phase — in every trial.
SharedEventLog: concurrent appends are all kept; snapshot() is an immutable EventLog.
"""

from __future__ import annotations

import sys
import threading
import time
from collections.abc import Callable, Iterator

import pytest

from signalmind.adt import CityGrid
from signalmind.model import LogEntry, Preempt, SetPhase
from signalmind.routing import Edge, RoadGraph
from signalmind.runtime import CommandBus, CooldownTracker, LockedCounter, SharedEventLog


@pytest.fixture
def tiny_switch_interval() -> Iterator[None]:
    old = sys.getswitchinterval()
    sys.setswitchinterval(1e-6)
    try:
        yield
    finally:
        sys.setswitchinterval(old)


def hammer(n_threads: int, target: Callable[[], None]) -> None:
    barrier = threading.Barrier(n_threads)

    def body() -> None:
        barrier.wait()
        target()

    threads = [threading.Thread(target=body) for _ in range(n_threads)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()


class UnsafeCounter:
    """Read-modify-write with no lock (what NOT to do)."""

    def __init__(self) -> None:
        self.value = 0

    def increment(self) -> None:
        current = self.value  # read
        time.sleep(0)  # a thread switch can happen here, as it can inside `+=`
        self.value = current + 1  # write: may overwrite another thread's update


def test_race_1_unlocked_counter_loses_updates(tiny_switch_interval: None) -> None:
    unsafe, safe = UnsafeCounter(), LockedCounter()

    def work() -> None:
        for _ in range(2000):
            unsafe.increment()
            safe.increment()

    hammer(8, work)
    assert safe.value == 8 * 2000
    assert unsafe.value < 8 * 2000


def test_race_2_cooldown_check_then_set(tiny_switch_interval: None) -> None:
    last_fired: dict[str, float] = {}
    racy_fires = LockedCounter()
    between = threading.Barrier(100, timeout=10)

    def racy() -> None:  # separate check and set: every thread can pass the check
        allowed = "t" not in last_fired or 10.0 - last_fired["t"] >= 5.0
        between.wait()  # force the bad interleaving: all checks happen before any set
        if allowed:
            last_fired["t"] = 10.0
            racy_fires.increment()

    tracker = CooldownTracker()
    atomic_fires = LockedCounter()

    def atomic() -> None:
        if tracker.try_acquire(("t", "B1"), now=10.0, cooldown=5.0):
            atomic_fires.increment()

    hammer(100, racy)
    hammer(100, atomic)
    assert racy_fires.value == 100
    assert atomic_fires.value == 1


def test_cooldown_semantics() -> None:
    tracker = CooldownTracker()
    assert tracker.try_acquire(("t", "A"), now=0.0, cooldown=2.0)
    assert not tracker.try_acquire(("t", "A"), now=1.9, cooldown=2.0)
    assert tracker.try_acquire(("t", "B"), now=1.9, cooldown=2.0)  # per key
    assert tracker.try_acquire(("t", "A"), now=2.0, cooldown=2.0)  # boundary: exactly 2 s later
    assert tracker.try_acquire(("u", "A"), now=2.0, cooldown=0.0)
    assert tracker.try_acquire(("u", "A"), now=2.0, cooldown=0.0)  # no cooldown: always


def one_race(graph: RoadGraph) -> tuple[list[int], tuple[int, str | None]]:
    """One trial: 3 SetPhase threads race 1 Preempt thread on signal A."""
    grid = CityGrid(graph, hospitals=(), commands=CommandBus())
    preempted = threading.Event()
    accepted_after_hold: list[int] = []

    def pressure_agent() -> None:
        for i in range(300):
            held_before = preempted.is_set()
            accepted = grid.apply_command("A", SetPhase(i % 4, 5.0), "pressure_agent")
            if accepted and held_before:
                accepted_after_hold.append(i)

    def emv_agent() -> None:
        assert grid.apply_command("A", Preempt(6, "amb1"), "emv_agent")
        preempted.set()

    threads = [threading.Thread(target=pressure_agent) for _ in range(3)]
    threads.append(threading.Thread(target=emv_agent))
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    state = grid.state("A")
    return accepted_after_hold, (state.phase, state.held_by)


def test_race_3_ambulance_always_wins(tiny_switch_interval: None) -> None:
    graph = RoadGraph(
        nodes=frozenset({"A", "B"}), edges={"AB": Edge("AB", "A", "B", 1.0, 1.0)}, signals={"A": 8}
    )
    for _trial in range(30):
        accepted_after_hold, final = one_race(graph)
        assert accepted_after_hold == []
        assert final == (6, "amb1")


def test_shared_event_log(tiny_switch_interval: None) -> None:
    log = SharedEventLog()

    def write() -> None:
        for i in range(200):
            log.append(LogEntry(float(i), "agent", f"entry {i}"))

    hammer(8, write)
    snap = log.snapshot()
    assert len(snap) == 1600 == len(log)
    log.append(LogEntry(0.0, "agent", "later"))
    assert len(snap) == 1600  # the snapshot does not change
    assert [e.message for e in log.tail(2)][-1] == "later"
