"""Blackbox tests for Edge and RoadGraph.

Partitions:
- Edge: valid / empty id / non-positive length or speed; travel time = length / speed;
- RoadGraph construction: valid / edge endpoint not a node / edge key not its id /
  signal not a node / signal with 0 phases;
- immutability: edges and signals mappings are read-only; mutating the dicts passed in
  does not change the graph;
- queries: out_edges of a node with edges / without; edge_between existing / missing;
  edge lookup of an unknown id raises KeyError;
- from_net_xml on the vendored grid4x4 network: 32 junctions (internal ones skipped),
  80 roads (internal edges skipped), 16 signals with 8 green phases each (yellow phases
  not counted);
- green-phase rule exactly as RESCO: no 'y' and not all 'r'/'s' (a 'u' phase counts,
  an all-red phase does not); only the first tlLogic program of a signal is used.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from signalmind.routing import Edge, RoadGraph

GRID = (
    Path(__file__).resolve().parent.parent
    / "vendor/resco/resco_benchmark/environments/grid4x4/grid4x4.net.xml"
)


def small_graph() -> RoadGraph:
    edges = {
        "ab": Edge("ab", "a", "b", length=100.0, speed=10.0),
        "bc": Edge("bc", "b", "c", length=50.0, speed=10.0),
        "ba": Edge("ba", "b", "a", length=100.0, speed=10.0),
    }
    return RoadGraph(nodes=frozenset("abc"), edges=edges, signals={"b": 4})


def test_edge_validation_and_travel_time() -> None:
    assert Edge("ab", "a", "b", length=100.0, speed=12.5).free_flow_seconds == 8.0
    with pytest.raises(ValueError, match="id"):
        Edge("", "a", "b", length=1.0, speed=1.0)
    with pytest.raises(ValueError, match="length"):
        Edge("ab", "a", "b", length=0.0, speed=1.0)
    with pytest.raises(ValueError, match="speed"):
        Edge("ab", "a", "b", length=1.0, speed=-1.0)


def test_graph_rejects_inconsistent_parts() -> None:
    with pytest.raises(ValueError, match="endpoint"):
        RoadGraph(nodes=frozenset("a"), edges={"ab": Edge("ab", "a", "b", 1.0, 1.0)}, signals={})
    with pytest.raises(ValueError, match="key"):
        RoadGraph(nodes=frozenset("ab"), edges={"x": Edge("ab", "a", "b", 1.0, 1.0)}, signals={})
    with pytest.raises(ValueError, match="signal"):
        RoadGraph(nodes=frozenset("ab"), edges={}, signals={"z": 2})
    with pytest.raises(ValueError, match="phases"):
        RoadGraph(nodes=frozenset("ab"), edges={}, signals={"a": 0})


def test_graph_is_read_only_and_copies_inputs() -> None:
    edges = {"ab": Edge("ab", "a", "b", 1.0, 1.0)}
    signals = {"a": 2}
    graph = RoadGraph(nodes=frozenset("ab"), edges=edges, signals=signals)
    edges.clear()
    signals["b"] = 3
    assert set(graph.edges) == {"ab"}
    assert dict(graph.signals) == {"a": 2}
    with pytest.raises(TypeError):
        graph.edges["x"] = Edge("x", "a", "b", 1.0, 1.0)  # type: ignore[index]
    with pytest.raises(TypeError):
        graph.signals["a"] = 5  # type: ignore[index]


def test_queries() -> None:
    graph = small_graph()
    assert {e.id for e in graph.out_edges("b")} == {"bc", "ba"}
    assert graph.out_edges("c") == ()
    assert graph.edge_between("a", "b") == graph.edge("ab")
    assert graph.edge_between("c", "a") is None
    with pytest.raises(KeyError):
        graph.edge("zz")


def test_from_net_xml_on_grid4x4() -> None:
    graph = RoadGraph.from_net_xml(GRID)
    assert len(graph.nodes) == 32
    assert len(graph.edges) == 80
    assert sorted(graph.signals) == [f"{c}{r}" for c in "ABCD" for r in range(4)]
    assert set(graph.signals.values()) == {8}
    a0b0 = graph.edge("A0B0")
    assert (a0b0.from_node, a0b0.to_node) == ("A0", "B0")
    assert a0b0.length == pytest.approx(272.8)
    assert a0b0.speed == pytest.approx(13.89)


NET = """<net>
  <junction id="a" type="dead_end"/>
  <junction id="b" type="traffic_light"/>
  <junction id=":b_0" type="internal"/>
  <edge id=":b_0" function="internal"><lane id=":b_0_0" length="5" speed="10"/></edge>
  <edge id="ab" from="a" to="b"><lane id="ab_0" length="100" speed="10"/></edge>
  <tlLogic id="b" type="static" programID="0" offset="0">
    <phase duration="10" state="GGrr"/>
    <phase duration="3" state="yyrr"/>
    <phase duration="2" state="rrrr"/>
    <phase duration="2" state="rruu"/>
    <phase duration="10" state="rrGG"/>
  </tlLogic>
  <tlLogic id="b" type="static" programID="1" offset="0">
    <phase duration="10" state="GGrr"/>
  </tlLogic>
</net>
"""


def test_green_phases_counted_like_resco_first_program_only(tmp_path: Path) -> None:
    # RESCO: a green phase has no 'y' and is not all 'r'/'s' (so 'rruu' counts);
    # only the first program of a signal is read.
    path = tmp_path / "tiny.net.xml"
    path.write_text(NET)
    graph = RoadGraph.from_net_xml(path)
    assert dict(graph.signals) == {"b": 3}
    assert set(graph.edges) == {"ab"}
    assert graph.nodes == frozenset({"a", "b"})
