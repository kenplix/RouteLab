import math

import pytest

from core.graph import Edge, Graph


def straight_edge(edge_id, u, v, nodes):
    (x1, y1), (x2, y2) = nodes[u], nodes[v]
    return Edge(edge_id, u, v, math.hypot(x2 - x1, y2 - y1), ((x1, y1), (x2, y2)))


NODES = {1: (0.0, 0.0), 2: (10.0, 0.0), 3: (10.0, 10.0), 4: (100.0, 100.0), 5: (110.0, 100.0), 6: (500.0, 500.0)}


@pytest.fixture
def graph():
    edges = [
        straight_edge(0, 1, 2, NODES),
        straight_edge(1, 2, 3, NODES),
        straight_edge(2, 4, 5, NODES),
    ]
    return Graph(NODES, edges)


def test_counts_and_sorted_node_ids(graph):
    assert graph.node_ids == (1, 2, 3, 4, 5, 6)
    assert graph.node_count == 6
    assert graph.edge_count == 3


def test_neighbors_are_symmetric(graph):
    edge = graph.edge(0)

    assert (2, edge) in graph.neighbors(1)
    assert (1, edge) in graph.neighbors(2)
    assert graph.neighbors(6) == ()


def test_parallel_edges_are_kept():
    nodes = {1: (0.0, 0.0), 2: (10.0, 0.0)}
    short = Edge(0, 1, 2, 10.0, ((0.0, 0.0), (10.0, 0.0)))
    curved = Edge(1, 1, 2, 14.0, ((0.0, 0.0), (5.0, 5.0), (10.0, 0.0)))

    graph = Graph(nodes, [short, curved])

    assert graph.edge_count == 2
    assert [edge.id for _, edge in graph.neighbors(1)] == [0, 1]
    assert [edge.id for _, edge in graph.neighbors(2)] == [0, 1]


def test_self_loop_appears_once_in_adjacency():
    nodes = {1: (0.0, 0.0)}
    loop = Edge(0, 1, 1, 5.0, ((0.0, 0.0), (1.0, 1.0), (0.0, 0.0)))

    assert Graph(nodes, [loop]).neighbors(1) == ((1, loop),)


@pytest.mark.parametrize(
    "edge",
    [
        Edge(0, 1, 99, 1.0, ((0.0, 0.0), (1.0, 1.0))),
        Edge(0, 1, 2, -1.0, ((0.0, 0.0), (10.0, 0.0))),
    ],
)
def test_invalid_edge_raises(edge):
    with pytest.raises(ValueError):
        Graph({1: (0.0, 0.0), 2: (10.0, 0.0)}, [edge])


def test_duplicate_edge_id_raises():
    nodes = {1: (0.0, 0.0), 2: (10.0, 0.0)}
    edge = straight_edge(0, 1, 2, nodes)

    with pytest.raises(ValueError):
        Graph(nodes, [edge, edge])


def test_edge_other():
    edge = Edge(0, 1, 2, 1.0, ((0.0, 0.0), (1.0, 0.0)))

    assert edge.other(1) == 2
    assert edge.other(2) == 1
    with pytest.raises(ValueError):
        edge.other(3)


def test_lonlat_lookup():
    graph = Graph({1: (0.0, 0.0), 2: (1.0, 0.0)}, [], lonlat={1: (-122.17, 37.43)})

    assert graph.lonlat(1) == (-122.17, 37.43)
    assert graph.lonlat(2) is None


def test_connected_components_ordering(graph):
    components = graph.connected_components()

    assert components == [frozenset({1, 2, 3}), frozenset({4, 5}), frozenset({6})]


def test_connected_components_tie_breaks_by_smallest_id():
    nodes = {10: (0.0, 0.0), 11: (1.0, 0.0), 3: (5.0, 5.0), 4: (6.0, 5.0)}
    graph = Graph(nodes, [straight_edge(0, 10, 11, nodes), straight_edge(1, 3, 4, nodes)])

    assert graph.connected_components() == [frozenset({3, 4}), frozenset({10, 11})]


def test_nearest_node_exact_hit(graph):
    assert graph.nearest_node(10.0, 10.0) == 3


def test_nearest_node_tie_goes_to_smallest_id(graph):
    assert graph.nearest_node(5.0, 0.0) == 1


def test_nearest_node_empty_graph():
    assert Graph({}, []).nearest_node(0.0, 0.0) is None


def test_nodes_in_bounds_is_inclusive(graph):
    assert graph.nodes_in_bounds(0.0, 0.0, 10.0, 10.0) == [1, 2, 3]
    assert graph.nodes_in_bounds(0.1, 0.0, 9.9, 10.0) == []


def test_subgraph_keeps_only_internal_edges(graph):
    sub = graph.subgraph([1, 2, 4])

    assert sub.node_ids == (1, 2, 4)
    assert [edge.id for edge in sub.edges] == [0]
    assert sub.neighbors(4) == ()


def test_subgraph_preserves_lonlat():
    graph = Graph({1: (0.0, 0.0), 2: (1.0, 0.0)}, [], lonlat={1: (1.0, 2.0), 2: (3.0, 4.0)})

    assert graph.subgraph([2]).lonlat(2) == (3.0, 4.0)
