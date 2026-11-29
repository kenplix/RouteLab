import random

import networkx as nx
import pytest

from core.algorithms import Algorithm, run_search
from core.graph import Edge, Graph

ALGORITHMS = list(Algorithm)

DIAMOND_NODES = {1: (0.0, 0.0), 2: (10.0, 10.0), 3: (10.0, -10.0), 4: (20.0, 0.0), 9: (100.0, 100.0)}


@pytest.fixture
def diamond(make_graph):
    # 1 -> 2 -> 4 costs 40, 1 -> 3 -> 4 costs 30; node 9 is isolated.
    # Every length is at least the straight-line distance (~14.1), as with real map data.
    return make_graph(DIAMOND_NODES, [(1, 2, 20.0), (2, 4, 20.0), (1, 3, 15.0), (3, 4, 15.0)])


@pytest.mark.parametrize("algorithm", ALGORITHMS)
def test_finds_known_shortest_path(diamond, algorithm):
    result = run_search(diamond, 1, 4, algorithm)

    assert result.found
    assert result.path == (1, 3, 4)
    assert result.path_edges == (2, 3)
    assert result.length_m == pytest.approx(30.0)


@pytest.mark.parametrize("algorithm", ALGORITHMS)
def test_more_hops_beat_fewer_hops(make_graph, algorithm):
    nodes = {1: (0.0, 0.0), 2: (10.0, 0.0), 3: (20.0, 0.0), 4: (30.0, 0.0)}
    graph = make_graph(nodes, [(1, 4, 100.0), (1, 2), (2, 3), (3, 4)])

    result = run_search(graph, 1, 4, algorithm)

    assert result.path == (1, 2, 3, 4)
    assert result.length_m == pytest.approx(30.0)


@pytest.mark.parametrize("algorithm", ALGORITHMS)
def test_cheaper_parallel_edge_is_used(algorithm):
    nodes = {1: (0.0, 0.0), 2: (10.0, 0.0)}
    long_edge = Edge(0, 1, 2, 18.0, ((0.0, 0.0), (5.0, 8.0), (10.0, 0.0)))
    short_edge = Edge(1, 1, 2, 10.0, ((0.0, 0.0), (10.0, 0.0)))

    result = run_search(Graph(nodes, [long_edge, short_edge]), 1, 2, algorithm)

    assert result.path_edges == (1,)
    assert result.length_m == pytest.approx(10.0)


@pytest.mark.parametrize("algorithm", ALGORITHMS)
def test_same_start_and_end(diamond, algorithm):
    result = run_search(diamond, 2, 2, algorithm)

    assert result.found
    assert result.path == (2,)
    assert result.path_edges == ()
    assert result.length_m == 0.0
    assert result.visited == frozenset({2})
    assert result.explored_edges == 0


@pytest.mark.parametrize("algorithm", ALGORITHMS)
@pytest.mark.parametrize(("start", "end"), [(1, 9), (9, 1)])
def test_no_route_to_isolated_node(diamond, algorithm, start, end):
    result = run_search(diamond, start, end, algorithm)

    assert not result.found
    assert result.path == ()
    assert result.path_edges == ()
    assert result.length_m is None
    assert result.visited_nodes >= 1
    assert result.visited_nodes == len(result.visited)


@pytest.mark.parametrize("algorithm", ALGORITHMS)
def test_no_route_between_components_reports_metrics(make_graph, algorithm):
    nodes = {1: (0.0, 0.0), 2: (10.0, 0.0), 3: (50.0, 0.0), 4: (60.0, 0.0)}
    graph = make_graph(nodes, [(1, 2), (3, 4)])

    result = run_search(graph, 1, 4, algorithm)

    assert not result.found
    assert result.visited == frozenset({1, 2})
    assert result.explored_edges == 2


@pytest.mark.parametrize("algorithm", ALGORITHMS)
def test_unknown_node_raises(diamond, algorithm):
    with pytest.raises(ValueError):
        run_search(diamond, 1, 404, algorithm)


@pytest.mark.parametrize("algorithm", ALGORITHMS)
def test_search_is_symmetric(make_grid, algorithm):
    grid = make_grid(6)

    forward = run_search(grid, 0, 35, algorithm)
    backward = run_search(grid, 35, 0, algorithm)

    assert forward.length_m == pytest.approx(backward.length_m)
    assert len(forward.path) == len(backward.path)


@pytest.mark.parametrize("algorithm", ALGORITHMS)
def test_search_is_deterministic(make_grid, algorithm):
    grid = make_grid(8)

    first = run_search(grid, 3, 60, algorithm)
    second = run_search(grid, 3, 60, algorithm)

    assert (first.path, first.path_edges, first.visited, first.explored_edges) == (
        second.path,
        second.path_edges,
        second.visited,
        second.explored_edges,
    )


@pytest.mark.parametrize("algorithm", ALGORITHMS)
def test_result_fields(diamond, algorithm):
    result = run_search(diamond, 1, 4, algorithm)

    assert result.algorithm is algorithm
    assert (result.start, result.end) == (1, 4)
    assert result.visited_nodes == len(result.visited)
    assert isinstance(result.elapsed_ns, int)
    assert result.elapsed_ns > 0


def random_geometric_graph(rng: random.Random, node_count: int = 30) -> Graph:
    nodes = {n: (rng.uniform(0, 1000), rng.uniform(0, 1000)) for n in range(node_count)}
    edges = []
    for u in nodes:
        for v in rng.sample(range(node_count), 2):
            if u == v:
                continue
            (x1, y1), (x2, y2) = nodes[u], nodes[v]
            straight = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5
            copies = 2 if rng.random() < 0.2 else 1
            for _ in range(copies):
                edges.append(Edge(len(edges), u, v, straight * rng.uniform(1.0, 1.5), ((x1, y1), (x2, y2))))
    return Graph(nodes, edges)


def to_networkx(graph: Graph) -> nx.MultiGraph:
    result = nx.MultiGraph()
    result.add_nodes_from(graph.node_ids)
    for edge in graph.edges:
        result.add_edge(edge.u, edge.v, weight=edge.length)
    return result


@pytest.mark.parametrize("seed", range(50))
def test_optimal_against_networkx_oracle(seed):
    rng = random.Random(seed)
    graph = random_geometric_graph(rng)
    oracle = to_networkx(graph)

    for start, end in (rng.sample(graph.node_ids, 2) for _ in range(5)):
        try:
            expected = nx.dijkstra_path_length(oracle, start, end, weight="weight")
        except nx.NetworkXNoPath:
            expected = None
        for algorithm in ALGORITHMS:
            result = run_search(graph, start, end, algorithm)
            if expected is None:
                assert not result.found
            else:
                assert result.length_m == pytest.approx(expected, abs=1e-6)
