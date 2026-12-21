"""EMVLight dynamic routing: the fastest route for an emergency vehicle from live travel times.

``find_route`` is the one the EmvAgent uses: a recursive depth-first branch-and-bound
search. ``dijkstra_route`` is the reference implementation from the algorithm family
EMVLight (Su et al., AAAI 2022) builds on; tests check that both find routes of equal cost.
"""

from __future__ import annotations

import heapq
import itertools
import math
from collections.abc import Mapping
from dataclasses import dataclass

from signalmind.model import Route
from signalmind.routing.road_graph import Edge, RoadGraph


def _edge_times(graph: RoadGraph, travel_times: Mapping[str, float]) -> dict[str, float]:
    """Return a travel time for every edge: the live one if given, else free flow."""
    times: dict[str, float] = {}
    for edge_id, edge in graph.edges.items():
        t = float(travel_times.get(edge_id, edge.free_flow_seconds))
        if not math.isfinite(t) or t < 0:
            raise ValueError(f"travel time of {edge_id} must be finite and >= 0, got {t}")
        times[edge_id] = t
    return times


def _check_nodes(graph: RoadGraph, start: str, target: str) -> None:
    for node in (start, target):
        if node not in graph.nodes:
            raise KeyError(node)


@dataclass(slots=True)
class _Best:
    """Mutable holder for the best route found so far (shared by the recursive calls)."""

    seconds: float = math.inf
    nodes: tuple[str, ...] = ()
    edges: tuple[str, ...] = ()


def find_route(
    graph: RoadGraph, travel_times: Mapping[str, float], start: str, target: str
) -> Route | None:
    """Find the fastest route from start to target by recursive branch-and-bound search.

    Requires: start and target are nodes of graph; every value in travel_times is finite and
              >= 0 (seconds); keys not in graph are ignored.
    Effects:  none.

    Each edge costs its travel time from travel_times, or its free-flow time if missing.
    The search explores simple paths depth-first, cheapest edge first, and prunes a branch
    as soon as its cost reaches the best complete route found so far.

    Termination: every recursive call adds its node to ``visited`` and only recurses into
    nodes not yet in ``visited``. visited ⊆ graph.nodes, which is finite, so the recursion
    depth is at most |V| and each call makes finitely many calls; the search ends.
    Correctness: with non-negative costs, a fastest route can be taken to be a simple path,
    every simple path is either explored or pruned, and a branch is pruned only when its
    cost is already >= a complete route's cost, so no cheaper route is lost.

    Args:
        graph: the road network.
        travel_times: live travel time per edge id.
        start: junction where the vehicle is.
        target: destination junction.
    Returns:
        A fastest Route, or None if target cannot be reached.
    Raises:
        KeyError: if start or target is not a node.
        ValueError: if a travel time is negative or not finite.
    """
    _check_nodes(graph, start, target)
    times = _edge_times(graph, travel_times)
    best = _Best()
    _search(graph, times, start, target, {start}, [start], [], 0.0, best)
    if best.seconds == math.inf:
        return None
    return Route(nodes=best.nodes, edges=best.edges, seconds=best.seconds)


def _search(
    graph: RoadGraph,
    times: Mapping[str, float],
    current: str,
    target: str,
    visited: set[str],
    path: list[str],
    path_edges: list[str],
    cost: float,
    best: _Best,
) -> None:
    """Explore every simple path that extends ``path`` (which ends at current) to target.

    Requires: path is a simple path from the start to current using path_edges, of total
              time cost; visited == set(path); best holds the best complete route so far.
    Effects:  best becomes the cheaper of itself and the cheapest completion of path;
              visited, path and path_edges are restored before returning.
    """
    if cost >= best.seconds:  # base case 1: cannot beat the best route found so far
        return
    if current == target:  # base case 2: reached the target with a cheaper route
        best.seconds, best.nodes, best.edges = cost, tuple(path), tuple(path_edges)
        return
    nexts: list[Edge] = sorted(
        (e for e in graph.out_edges(current) if e.to_node not in visited),
        key=lambda e: times[e.id],
    )
    for edge in nexts:  # recursive case: try each unvisited neighbour, cheapest first
        visited.add(edge.to_node)
        path.append(edge.to_node)
        path_edges.append(edge.id)
        _search(graph, times, edge.to_node, target, visited, path, path_edges,
                cost + times[edge.id], best)  # fmt: skip
        path_edges.pop()
        path.pop()
        visited.remove(edge.to_node)


def dijkstra_route(
    graph: RoadGraph, travel_times: Mapping[str, float], start: str, target: str
) -> Route | None:
    """Find the fastest route with Dijkstra's algorithm (reference implementation).

    Requires: the same as find_route.
    Effects:  none.

    Args:
        graph: the road network.
        travel_times: live travel time per edge id.
        start: junction where the vehicle is.
        target: destination junction.
    Returns:
        A fastest Route, or None if target cannot be reached.
    Raises:
        KeyError: if start or target is not a node.
        ValueError: if a travel time is negative or not finite.
    """
    _check_nodes(graph, start, target)
    times = _edge_times(graph, travel_times)
    dist: dict[str, float] = {start: 0.0}
    came_from: dict[str, Edge] = {}
    done: set[str] = set()
    tie = itertools.count()
    heap: list[tuple[float, int, str]] = [(0.0, next(tie), start)]
    while heap:
        d, _, node = heapq.heappop(heap)
        if node in done:
            continue
        done.add(node)
        if node == target:
            break
        for edge in graph.out_edges(node):
            nd = d + times[edge.id]
            if nd < dist.get(edge.to_node, math.inf):
                dist[edge.to_node] = nd
                came_from[edge.to_node] = edge
                heapq.heappush(heap, (nd, next(tie), edge.to_node))
    if target not in done:
        return None
    nodes, edges = [target], []
    while nodes[-1] != start:
        edge = came_from[nodes[-1]]
        edges.append(edge.id)
        nodes.append(edge.from_node)
    return Route(nodes=tuple(reversed(nodes)), edges=tuple(reversed(edges)), seconds=dist[target])
