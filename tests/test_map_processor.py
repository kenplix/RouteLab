import hashlib
import logging
import math
import time
from itertools import combinations
from pathlib import Path

import pytest

from core.algorithms import Algorithm, run_search
from core.map_processor import STAGES, is_drivable, load_map
from core.osm_loader import MapLoadError

FIXTURES = Path(__file__).parent / "fixtures"
DEMO_MAP = Path(__file__).parent.parent / "maps" / "stanford-small.osm"
GRID_LONLAT = {
    2: (-122.1710, 37.4300), 3: (-122.1700, 37.4300), 4: (-122.1720, 37.4310),
    5: (-122.1710, 37.4310), 6: (-122.1700, 37.4310), 7: (-122.1720, 37.4320),
    8: (-122.1710, 37.4320), 9: (-122.1700, 37.4320), 10: (-122.1690, 37.4300),
}


@pytest.fixture(scope="module")
def grid():
    return load_map(FIXTURES / "grid.osm")


@pytest.fixture(scope="module")
def parallel():
    return load_map(FIXTURES / "parallel_ways.osm")


@pytest.mark.parametrize(
    ("attrs", "expected"),
    [
        ({"highway": "residential"}, True),
        ({"highway": "residential", "access": "yes", "service": "driveway2"}, True),
        ({"highway": ["residential", "tertiary"]}, True),
        ({}, False),
        ({"building": "yes"}, False),
        ({"highway": "footway"}, False),
        ({"highway": "service"}, False),
        ({"highway": ["residential", "track"]}, False),
        ({"highway": "residential", "area": "yes"}, False),
        ({"highway": "residential", "access": "private"}, False),
        ({"highway": "residential", "access": ["yes", "private"]}, False),
        ({"highway": "residential", "motor_vehicle": "no"}, False),
        ({"highway": "residential", "motorcar": "no"}, False),
        ({"highway": "unclassified", "service": "parking_aisle"}, False),
    ],
)
def test_is_drivable(attrs, expected):
    assert is_drivable(attrs) is expected


def test_grid_keeps_only_drivable_roads(grid):
    # Corner node 1 is a pass-through after simplification; 10 is a dead end.
    assert set(grid.graph.node_ids) == set(GRID_LONLAT)
    assert grid.graph.edge_count == 12
    assert len(grid.graph.connected_components()) == 1


def test_oneway_street_is_traversable_both_ways(grid):
    for start, end in [(9, 7), (7, 9)]:
        result = run_search(grid.graph, start, end, Algorithm.DIJKSTRA)
        assert result.path == (start, 8, end)


@pytest.mark.parametrize("name", ["grid", "parallel"])
def test_edge_geometry_and_length(name, request):
    graph = request.getfixturevalue(name).graph
    for edge in graph.edges:
        assert edge.geometry[0] == graph.xy(edge.u)
        assert edge.geometry[-1] == graph.xy(edge.v)
        assert edge.length >= math.dist(graph.xy(edge.u), graph.xy(edge.v)) - 1e-9


def test_parallel_ways_are_kept(parallel):
    graph = parallel.graph
    assert set(graph.node_ids) == {0, 1, 2, 3}
    between = [edge for edge in graph.edges if {edge.u, edge.v} == {1, 2}]
    assert len(between) == 2
    assert between[0].length != pytest.approx(between[1].length)


def test_no_roads_raises():
    with pytest.raises(MapLoadError, match="no drivable roads"):
        load_map(FIXTURES / "no_roads.osm")


@pytest.mark.parametrize("name", ["empty.osm", "corrupt.osm", "not_osm.osm", "missing.osm"])
def test_invalid_files_raise_only_map_load_error(name):
    with pytest.raises(MapLoadError):
        load_map(FIXTURES / name)


def test_file_identity(grid):
    path = FIXTURES / "grid.osm"
    assert grid.path == path
    assert grid.file_name == "grid.osm"
    assert grid.sha256 == hashlib.sha256(path.read_bytes()).hexdigest()
    assert grid.crs == "EPSG:32610"


def test_stages_are_reported_in_order():
    stages = []
    load_map(str(FIXTURES / "grid.osm"), on_stage=stages.append)
    assert stages == list(STAGES)


def test_lonlat_round_trip(grid):
    for node, (lon, lat) in GRID_LONLAT.items():
        assert grid.graph.lonlat(node) == pytest.approx((lon, lat), abs=1e-6)
        assert grid.to_lonlat(*grid.graph.xy(node)) == pytest.approx((lon, lat), abs=1e-6)


def test_bounds_cover_graph(grid):
    for node in grid.graph.node_ids:
        assert grid.bounds.contains(*grid.graph.xy(node))
    min_lon, min_lat, max_lon, max_lat = grid.bounds_to_lonlat(grid.bounds)
    assert (min_lon, min_lat) == pytest.approx((-122.1720, 37.4300), abs=1e-4)
    assert (max_lon, max_lat) == pytest.approx((-122.1690, 37.4320), abs=1e-4)


def test_algorithms_agree_on_loaded_graph(grid):
    for start, end in combinations(grid.graph.node_ids, 2):
        dijkstra = run_search(grid.graph, start, end, Algorithm.DIJKSTRA)
        astar = run_search(grid.graph, start, end, Algorithm.ASTAR)
        assert astar.length_m == pytest.approx(dijkstra.length_m)


@pytest.mark.slow
def test_demo_map_loads():
    started = time.perf_counter()
    data = load_map(DEMO_MAP)
    logging.getLogger(__name__).info("Loaded %s in %.2f s", DEMO_MAP.name, time.perf_counter() - started)

    assert data.graph.node_count > 100
    assert len(data.graph.connected_components()[0]) > data.graph.node_count / 2
