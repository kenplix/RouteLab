import math

import pytest

from core.graph import Edge, Graph
from core.viewport import ActiveArea, Bounds, build_active_area

NODES = {1: (0.0, 0.0), 2: (10.0, 0.0), 3: (10.0, 10.0), 4: (50.0, 0.0)}


def straight_edge(edge_id, u, v):
    (x1, y1), (x2, y2) = NODES[u], NODES[v]
    return Edge(edge_id, u, v, math.hypot(x2 - x1, y2 - y1), ((x1, y1), (x2, y2)))


@pytest.fixture
def graph():
    bulging = Edge(2, 1, 3, 40.0, ((0.0, 0.0), (-30.0, 5.0), (10.0, 10.0)))
    return Graph(NODES, [straight_edge(0, 1, 2), straight_edge(1, 2, 4), bulging], lonlat={1: (1.0, 2.0)})


def test_bounds_validation_and_geometry():
    bounds = Bounds(0.0, 0.0, 20.0, 10.0)

    assert bounds.width == 20.0
    assert bounds.height == 10.0
    assert bounds.contains(20.0, 10.0)
    assert not bounds.contains(20.1, 5.0)
    with pytest.raises(ValueError):
        Bounds(1.0, 0.0, 0.0, 1.0)


def test_build_active_area_applies_spec_rule(graph):
    area = build_active_area(graph, Bounds(-1.0, -1.0, 20.0, 20.0), lonlat_bounds=(0.0, 0.0, 1.0, 1.0))

    assert isinstance(area, ActiveArea)
    assert area.graph.node_ids == (1, 2, 3)
    # Edge 1 crosses the border (node 4 is outside); edge 2 bulges outside but both ends are inside.
    assert [edge.id for edge in area.graph.edges] == [0, 2]
    assert (area.node_count, area.edge_count) == (3, 2)
    assert area.contains_node(3)
    assert not area.contains_node(4)
    assert area.lonlat_bounds == (0.0, 0.0, 1.0, 1.0)
    assert area.graph.lonlat(1) == (1.0, 2.0)


def test_build_active_area_does_not_modify_source_graph(graph):
    build_active_area(graph, Bounds(-1.0, -1.0, 5.0, 5.0))

    assert graph.node_count == 4
    assert graph.edge_count == 3


def test_build_active_area_is_deterministic(graph):
    bounds = Bounds(-1.0, -1.0, 60.0, 20.0)
    first = build_active_area(graph, bounds)
    second = build_active_area(graph, bounds)

    assert first.graph.node_ids == second.graph.node_ids
    assert [e.id for e in first.graph.edges] == [e.id for e in second.graph.edges]


def test_empty_area(graph):
    area = build_active_area(graph, Bounds(1000.0, 1000.0, 2000.0, 2000.0))

    assert (area.node_count, area.edge_count) == (0, 0)
    assert area.graph.nearest_node(0.0, 0.0) is None
