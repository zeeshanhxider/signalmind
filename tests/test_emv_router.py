"""Blackbox tests for the EMVLight router: recursive find_route and the Dijkstra reference.

Partitions:
- start == target → a one-node route with no edges and 0 s;
- target unreachable → None (both algorithms);
- graphs with cycles → terminates and finds the cheapest simple path;
- correctness: recursive cost == Dijkstra cost on 200 random seeded graphs (2..10 nodes,
  random density, travel times 1..100 s, some edges missing from travel_times);
- live travel times: congestion (a higher travel time) changes the chosen route; an edge
  missing from travel_times uses its free-flow time;
- invalid input: start or target not a node → KeyError; a negative or NaN travel time →
  ValueError;
- the route returned is a valid Route whose seconds equal the sum of its edges' times;
- the real grid4x4 network: both algorithms agree from an entry edge's junction to a
  hospital.
"""

from __future__ import annotations

import math
import random
from pathlib import Path

import pytest

from signalmind.routing import Edge, RoadGraph, dijkstra_route, find_route

GRID = (
    Path(__file__).resolve().parent.parent
    / "vendor/resco/resco_benchmark/environments/grid4x4/grid4x4.net.xml"
)


def diamond() -> RoadGraph:
    #   s -> a -> t   (10 + 10)
    #   s -> b -> t   (15 + 10)
    #   a -> b, b -> a (cycle)
    edges = {
        "sa": Edge("sa", "s", "a", 100.0, 10.0),
        "at": Edge("at", "a", "t", 100.0, 10.0),
        "sb": Edge("sb", "s", "b", 150.0, 10.0),
        "bt": Edge("bt", "b", "t", 100.0, 10.0),
        "ab": Edge("ab", "a", "b", 10.0, 10.0),
        "ba": Edge("ba", "b", "a", 10.0, 10.0),
    }
    return RoadGraph(nodes=frozenset("sabt"), edges=edges, signals={})


def random_graph(rng: random.Random) -> tuple[RoadGraph, dict[str, float]]:
    n = rng.randint(2, 10)
    nodes = [f"n{i}" for i in range(n)]
    density = rng.uniform(0.1, 0.6)
    edges: dict[str, Edge] = {}
    times: dict[str, float] = {}
    for a in nodes:
        for b in nodes:
            if a != b and rng.random() < density:
                eid = f"{a}-{b}"
                edges[eid] = Edge(eid, a, b, length=rng.uniform(10, 500), speed=10.0)
                if rng.random() < 0.8:
                    times[eid] = float(rng.randint(1, 100))
    return RoadGraph(nodes=frozenset(nodes), edges=edges, signals={}), times


def test_start_equals_target() -> None:
    route = find_route(diamond(), {}, "s", "s")
    assert route is not None
    assert (route.nodes, route.edges, route.seconds) == (("s",), (), 0.0)


def test_unreachable_target() -> None:
    graph = diamond()
    assert find_route(graph, {}, "t", "s") is None
    assert dijkstra_route(graph, {}, "t", "s") is None


def test_cycle_terminates_and_finds_cheapest() -> None:
    route = find_route(diamond(), {}, "s", "t")
    assert route is not None
    assert route.nodes == ("s", "a", "t")
    assert route.edges == ("sa", "at")
    assert route.seconds == pytest.approx(20.0)


def test_congestion_changes_route() -> None:
    graph = diamond()
    route = find_route(graph, {"at": 60.0}, "s", "t")
    assert route is not None
    # s->a->b->t = 10 + 1 + 10 = 21 beats s->b->t = 25 and s->a->t = 70
    assert route.nodes == ("s", "a", "b", "t")
    assert route.seconds == pytest.approx(21.0)


def test_invalid_inputs() -> None:
    graph = diamond()
    with pytest.raises(KeyError):
        find_route(graph, {}, "s", "zz")
    with pytest.raises(KeyError):
        dijkstra_route(graph, {}, "zz", "t")
    for bad in (-1.0, math.nan):
        with pytest.raises(ValueError, match="travel time"):
            find_route(graph, {"sa": bad}, "s", "t")
        with pytest.raises(ValueError, match="travel time"):
            dijkstra_route(graph, {"sa": bad}, "s", "t")


def test_recursive_matches_dijkstra_on_200_random_graphs() -> None:
    rng = random.Random(20261221)
    for _ in range(200):
        graph, times = random_graph(rng)
        nodes = sorted(graph.nodes)
        start, target = rng.choice(nodes), rng.choice(nodes)
        rec = find_route(graph, times, start, target)
        ref = dijkstra_route(graph, times, start, target)
        assert (rec is None) == (ref is None)
        if rec is not None and ref is not None:
            assert rec.seconds == pytest.approx(ref.seconds)
            expected = sum(times.get(e, graph.edge(e).free_flow_seconds) for e in rec.edges)
            assert rec.seconds == pytest.approx(expected)
            assert (rec.start, rec.target) == (start, target)


def test_grid4x4_entry_to_hospital() -> None:
    graph = RoadGraph.from_net_xml(GRID)
    rec = find_route(graph, {}, "A0", "top3")
    ref = dijkstra_route(graph, {}, "A0", "top3")
    assert rec is not None and ref is not None
    assert rec.seconds == pytest.approx(ref.seconds)
    assert rec.target == "top3"
