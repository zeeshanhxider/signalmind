"""Blackbox tests for the scenario config (config/city.yaml) and its validation.

Partitions:
- the committed config/city.yaml loads, its paths exist, and it is consistent with the
  grid4x4 road graph (hospitals are junctions, ambulance edges exist);
- relative paths are resolved against the YAML file's folder;
- invalid values: missing network file; end_time 0; step_length 0; no hospitals;
  ambulance severity out of range; negative depart; duplicate vehicle ids;
- validate_against(graph): unknown hospital junction; unknown origin edge; ambulance
  hospital not in the hospital list.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import yaml

from signalmind.routing import RoadGraph
from signalmind.sim import AmbulanceSpec, ScenarioConfig, load_scenario

REPO = Path(__file__).resolve().parent.parent
CITY = REPO / "config" / "city.yaml"


def write(tmp_path: Path, **overrides: Any) -> Path:
    data = yaml.safe_load(CITY.read_text())
    root = REPO / "config"
    data["network"] = str((root / data["network"]).resolve())
    data["routes"] = str((root / data["routes"]).resolve())
    data.update(overrides)
    path = tmp_path / "city.yaml"
    path.write_text(yaml.safe_dump(data))
    return path


def test_committed_config_loads_and_matches_the_network() -> None:
    scenario = load_scenario(CITY)
    assert scenario.network.is_file() and scenario.routes.is_file()
    assert scenario.routes.name == "grid4x4_5.rou.xml"  # held-out demand
    assert scenario.step_length == 5
    assert scenario.hospitals
    assert scenario.ambulances
    scenario.validate_against(RoadGraph.from_net_xml(scenario.network))


def test_relative_paths_resolve_against_yaml_folder(tmp_path: Path) -> None:
    (tmp_path / "net.xml").write_text("<net/>")
    (tmp_path / "r.xml").write_text("<routes/>")
    path = write(tmp_path, network="net.xml", routes="r.xml")
    scenario = load_scenario(path)
    assert scenario.network == tmp_path / "net.xml"


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"network": "/no/such/file.net.xml"}, "network"),
        ({"end_time": 0}, "end_time"),
        ({"step_length": 0}, "step_length"),
        ({"hospitals": []}, "hospitals"),
    ],
)
def test_invalid_top_level_values(tmp_path: Path, overrides: dict[str, Any], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        load_scenario(write(tmp_path, **overrides))


def test_ambulance_validation() -> None:
    with pytest.raises(ValueError, match="severity"):
        AmbulanceSpec("amb", depart=0.0, origin_edge="left0A0", severity=9)
    with pytest.raises(ValueError, match="depart"):
        AmbulanceSpec("amb", depart=-1.0, origin_edge="left0A0", severity=2)


def test_duplicate_ambulance_ids_rejected() -> None:
    base = load_scenario(CITY)
    amb = AmbulanceSpec("amb", depart=0.0, origin_edge="left0A0", severity=2)
    with pytest.raises(ValueError, match="duplicate"):
        ScenarioConfig(
            network=base.network,
            routes=base.routes,
            end_time=100.0,
            step_length=5,
            seed=1,
            use_libsumo=True,
            hospitals=base.hospitals,
            ambulances=(amb, amb),
        )


def test_validate_against_graph() -> None:
    base = load_scenario(CITY)
    graph = RoadGraph.from_net_xml(base.network)

    def with_(**kw: Any) -> ScenarioConfig:
        fields = {
            "network": base.network,
            "routes": base.routes,
            "end_time": 100.0,
            "step_length": 5,
            "seed": 1,
            "use_libsumo": True,
            "hospitals": base.hospitals,
            "ambulances": (),
        }
        fields.update(kw)
        return ScenarioConfig(**fields)

    with pytest.raises(ValueError, match="hospital"):
        with_(hospitals=("nowhere",)).validate_against(graph)
    bad_edge = AmbulanceSpec("a", depart=0.0, origin_edge="nope", severity=1)
    with pytest.raises(ValueError, match="origin_edge"):
        with_(ambulances=(bad_edge,)).validate_against(graph)
    bad_h = AmbulanceSpec("a", depart=0.0, origin_edge="left0A0", severity=1, hospital="top0")
    with pytest.raises(ValueError, match="hospital"):
        with_(ambulances=(bad_h,)).validate_against(graph)
