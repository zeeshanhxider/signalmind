"""RoadGraph: the immutable road network, built once from a SUMO ``.net.xml`` file."""

from __future__ import annotations

import math
import xml.etree.ElementTree as ET
from collections.abc import Mapping
from dataclasses import dataclass, field
from os import PathLike
from types import MappingProxyType


@dataclass(frozen=True, slots=True)
class Edge:
    """One directed road between two junctions.

    Rep invariant: id, from_node, to_node are non-blank; length and speed are finite and > 0.

    Attributes:
        id: SUMO edge id, e.g. ``"A0B0"``.
        from_node: junction the road leaves.
        to_node: junction the road enters.
        length: metres.
        speed: speed limit in m/s.
    """

    id: str
    from_node: str
    to_node: str
    length: float
    speed: float

    def __post_init__(self) -> None:
        """Check the rep invariant; raise ValueError naming the bad field."""
        for name in ("id", "from_node", "to_node"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} must be a non-empty string, got {value!r}")
        for name in ("length", "speed"):
            value = getattr(self, name)
            if not math.isfinite(value) or value <= 0:
                raise ValueError(f"{name} must be finite and > 0, got {value!r}")

    @property
    def free_flow_seconds(self) -> float:
        """Travel time at the speed limit with no traffic: length / speed."""
        return self.length / self.speed


@dataclass(frozen=True, slots=True, eq=False)
class RoadGraph:
    """The road network: junctions, directed roads, and which junctions are signals.

    Immutable: the mappings are read-only views over private copies, so the graph can be
    shared between threads without a lock.

    Rep invariant: every edge's endpoints are in nodes; each edge is stored under its own
    id; every signal is a node and has >= 1 green phase.

    Abstraction function: the directed multigraph (nodes, edges) of a SUMO network, where
    ``signals[s] = n`` means junction s is controlled by a traffic light with n green phases.

    Attributes:
        nodes: junction ids (internal junctions excluded).
        edges: edge id -> Edge (internal edges excluded).
        signals: traffic-light id -> number of green phases.
        movements: traffic-light id -> for each green phase, the (from_edge, to_edge) moves it
            shows green. Optional (empty for hand-built graphs); filled by from_net_xml.
            When present for a signal, it has exactly one entry per green phase.
    """

    nodes: frozenset[str]
    edges: Mapping[str, Edge]
    signals: Mapping[str, int]
    movements: Mapping[str, tuple[frozenset[tuple[str, str]], ...]] = field(default_factory=dict)
    _out: Mapping[str, tuple[Edge, ...]] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        """Copy the inputs into read-only views and check the rep invariant.

        Raises:
            ValueError: if an edge endpoint or a signal is not a node, an edge is stored
                under another key, or a signal has no green phase.
        """
        nodes = frozenset(self.nodes)
        edges = dict(self.edges)
        signals = dict(self.signals)
        out: dict[str, list[Edge]] = {n: [] for n in nodes}
        for key, edge in edges.items():
            if key != edge.id:
                raise ValueError(f"edge stored under key {key!r} but its id is {edge.id!r}")
            for end in (edge.from_node, edge.to_node):
                if end not in nodes:
                    raise ValueError(f"edge {edge.id} has endpoint {end!r} that is not a node")
            out[edge.from_node].append(edge)
        for signal, phases in signals.items():
            if signal not in nodes:
                raise ValueError(f"signal {signal!r} is not a node")
            if phases < 1:
                raise ValueError(f"signal {signal!r} must have >= 1 green phases, got {phases}")
        movements = {s: tuple(frozenset(m) for m in per) for s, per in self.movements.items()}
        for signal, per_phase in movements.items():
            if signal not in signals or len(per_phase) != signals[signal]:
                raise ValueError(f"movements of {signal!r} must have one entry per green phase")
        object.__setattr__(self, "movements", MappingProxyType(movements))
        object.__setattr__(self, "nodes", nodes)
        object.__setattr__(self, "edges", MappingProxyType(edges))
        object.__setattr__(self, "signals", MappingProxyType(signals))
        object.__setattr__(self, "_out", MappingProxyType({n: tuple(es) for n, es in out.items()}))

    @classmethod
    def from_net_xml(cls, path: str | PathLike[str]) -> RoadGraph:
        """Build the graph from a SUMO network file.

        Requires: path is a readable SUMO ``.net.xml`` whose traffic-light ids are junction ids
                  (true for grid4x4).
        Effects:  reads the file.

        Junctions and edges marked internal are skipped. An edge's length and speed are its
        first lane's. A signal's green phases are counted exactly as RESCO's ``Signal`` does:
        phases of its *first* ``tlLogic`` program that contain no ``y`` and are not entirely
        ``r``/``s``.

        Args:
            path: the network file.
        Returns:
            The road graph.
        Raises:
            OSError: if the file cannot be read.
            ValueError: if the network breaks the rep invariant.
        """
        root = ET.parse(path).getroot()
        nodes = frozenset(
            j.attrib["id"] for j in root.iter("junction") if j.get("type") != "internal"
        )
        edges: dict[str, Edge] = {}
        for e in root.iter("edge"):
            if e.get("function") is not None:  # internal, crossing, walkingarea
                continue
            lane = e.find("lane")
            if lane is None:
                continue
            edges[e.attrib["id"]] = Edge(
                id=e.attrib["id"],
                from_node=e.attrib["from"],
                to_node=e.attrib["to"],
                length=float(lane.attrib["length"]),
                speed=float(lane.attrib["speed"]),
            )
        links: dict[str, list[tuple[int, str, str]]] = {}
        for c in root.iter("connection"):
            if c.get("tl") is not None and c.get("linkIndex") is not None:
                links.setdefault(c.attrib["tl"], []).append(
                    (int(c.attrib["linkIndex"]), c.attrib["from"], c.attrib["to"])
                )
        signals: dict[str, int] = {}
        movements: dict[str, tuple[frozenset[tuple[str, str]], ...]] = {}
        for tl in root.iter("tlLogic"):
            tl_id = tl.attrib["id"]
            if tl_id in signals:  # RESCO reads only the first program
                continue
            states = [p.attrib["state"] for p in tl.iter("phase")]
            greens = [s for s in states if "y" not in s and s.count("r") + s.count("s") != len(s)]
            signals[tl_id] = len(greens)
            movements[tl_id] = tuple(
                frozenset((f, t) for i, f, t in links.get(tl_id, ()) if i < len(s) and s[i] in "Gg")
                for s in greens
            )
        return cls(nodes=nodes, edges=edges, signals=signals, movements=movements)

    def phase_for(self, signal: str, from_edge: str, to_edge: str) -> int | None:
        """Return a green phase of a signal that lets traffic go from one edge to another.

        Requires: nothing.
        Effects:  none.

        Args:
            signal: traffic-light id.
            from_edge: the edge entering the junction.
            to_edge: the edge leaving it.
        Returns:
            The lowest such phase index, or None if the signal or the movement is unknown.
        """
        for index, moves in enumerate(self.movements.get(signal, ())):
            if (from_edge, to_edge) in moves:
                return index
        return None

    def edge(self, edge_id: str) -> Edge:
        """Return the edge with this id.

        Requires: nothing.
        Effects:  none.

        Args:
            edge_id: SUMO edge id.
        Returns:
            The edge.
        Raises:
            KeyError: if there is no such edge.
        """
        return self.edges[edge_id]

    def out_edges(self, node: str) -> tuple[Edge, ...]:
        """Return the roads leaving a junction.

        Requires: nothing.
        Effects:  none.

        Args:
            node: junction id.
        Returns:
            The edges whose from_node is node (empty for an unknown node or a dead end).
        """
        return self._out.get(node, ())

    def edge_between(self, from_node: str, to_node: str) -> Edge | None:
        """Return a road from one junction straight to another, if there is one.

        Requires: nothing.
        Effects:  none.

        Args:
            from_node: start junction.
            to_node: end junction.
        Returns:
            The first such edge, or None.
        """
        for edge in self.out_edges(from_node):
            if edge.to_node == to_node:
                return edge
        return None
