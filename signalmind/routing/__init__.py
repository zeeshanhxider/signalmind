"""Road graph and emergency-vehicle routing.

The graph is built from the SUMO network; route search is recursive, with a
Dijkstra reference implementation.
"""

from signalmind.routing.road_graph import Edge, RoadGraph

__all__ = ["Edge", "RoadGraph"]
