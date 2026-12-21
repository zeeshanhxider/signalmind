"""Route: a path through the road network with its expected travel time."""

from __future__ import annotations

from dataclasses import dataclass

from signalmind.model import _checks


@dataclass(frozen=True, slots=True)
class Route:
    """An immutable simple path from ``start`` to ``target``.

    Rep invariant: nodes is a non-empty tuple of non-blank junction ids with no repeats
    (a simple path); edges is a tuple of non-blank SUMO edge ids with
    ``len(edges) == len(nodes) - 1`` (edge i goes from nodes[i] to nodes[i+1]); seconds is
    finite and >= 0.

    Attributes:
        nodes: junctions visited, start first, target last.
        edges: SUMO edges driven, in order.
        seconds: expected travel time.
    """

    nodes: tuple[str, ...]
    edges: tuple[str, ...]
    seconds: float

    def __post_init__(self) -> None:
        """Copy nodes and edges into tuples and check the rep invariant."""
        nodes = _checks.text_tuple("nodes", self.nodes)
        edges = _checks.text_tuple("edges", self.edges, non_empty=False)
        if len(edges) != len(nodes) - 1:
            raise ValueError(
                f"edges must have len(nodes) - 1 = {len(nodes) - 1} entries, got {len(edges)}"
            )
        if len(set(nodes)) != len(nodes):
            raise ValueError(f"a route may not repeat a node: {nodes}")
        object.__setattr__(self, "nodes", nodes)
        object.__setattr__(self, "edges", edges)
        object.__setattr__(self, "seconds", _checks.finite_non_negative("seconds", self.seconds))

    @property
    def start(self) -> str:
        """The first junction."""
        return self.nodes[0]

    @property
    def target(self) -> str:
        """The last junction."""
        return self.nodes[-1]

    @property
    def hops(self) -> int:
        """The number of edges driven."""
        return len(self.edges)
