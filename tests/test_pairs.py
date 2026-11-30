import math

import pytest

from experiments.pairs import (
    MIN_DISTANCE_RATIO,
    NotEnoughPairsError,
    available_pair_count,
    candidate_nodes,
    generate_pairs,
    min_pair_distance,
)


@pytest.fixture
def two_components(make_graph):
    """A 5-node path 10..14 and a 3-node path 0..2."""
    nodes = {n: (n * 10.0, 0.0) for n in [*range(3), *range(10, 15)]}
    edges = [(0, 1), (1, 2), (10, 11), (11, 12), (12, 13), (13, 14)]
    return make_graph(nodes, edges)


def test_candidates_come_from_the_largest_component(two_components):
    assert candidate_nodes(two_components) == [10, 11, 12, 13, 14]
    # Extent 40 m, threshold 10 m: even neighbours (10 m apart) are eligible.
    assert available_pair_count(two_components) == 10


def test_tie_goes_to_the_component_with_the_smallest_id(make_graph):
    graph = make_graph({n: (n * 10.0, 0.0) for n in (5, 6, 1, 2)}, [(5, 6), (1, 2)])
    assert candidate_nodes(graph) == [1, 2]


def test_empty_graph_has_no_pairs(make_graph):
    graph = make_graph({}, [])
    assert candidate_nodes(graph) == []
    assert available_pair_count(graph) == 0
    with pytest.raises(NotEnoughPairsError):
        generate_pairs(graph, 10, seed=42)


def test_same_seed_gives_same_pairs(make_grid):
    graph = make_grid(6)
    assert generate_pairs(graph, 50, seed=42) == generate_pairs(graph, 50, seed=42)
    assert generate_pairs(graph, 50, seed=42) != generate_pairs(graph, 50, seed=7)


def test_pairs_are_unique_distinct_and_eligible(two_components):
    pairs = generate_pairs(two_components, 10, seed=3)
    assert len(pairs) == 10
    assert all(a != b for a, b in pairs)
    assert len({frozenset(pair) for pair in pairs}) == 10
    assert {node for pair in pairs for node in pair} <= {10, 11, 12, 13, 14}


def test_requesting_more_than_available_fails(make_grid):
    graph = make_grid(2)  # 4 nodes, 6 pairs
    with pytest.raises(NotEnoughPairsError) as info:
        generate_pairs(graph, 10, seed=42)
    assert (info.value.requested, info.value.available) == (10, 6)
    assert "6" in str(info.value)


@pytest.fixture
def cluster_and_outlier(make_graph):
    """Path 0-1-2-3 at x = 0, 1, 2, 100: only pairs with node 3 are at least 25 m apart."""
    return make_graph({0: (0, 0), 1: (1, 0), 2: (2, 0), 3: (100, 0)}, [(0, 1), (1, 2), (2, 3)])


def test_min_distance_scales_with_the_extent(cluster_and_outlier, make_grid):
    assert min_pair_distance(cluster_and_outlier) == pytest.approx(25.0)
    small, large = make_grid(5, spacing=10), make_grid(5, spacing=100)
    assert min_pair_distance(large) == pytest.approx(10 * min_pair_distance(small))
    assert min_pair_distance(small) == pytest.approx(MIN_DISTANCE_RATIO * (40 * 2**0.5))


def test_close_pairs_are_not_eligible(cluster_and_outlier):
    assert available_pair_count(cluster_and_outlier) == 3
    pairs = generate_pairs(cluster_and_outlier, 3, seed=42)
    assert all(3 in pair for pair in pairs)
    with pytest.raises(NotEnoughPairsError) as info:
        generate_pairs(cluster_and_outlier, 4, seed=42)
    assert info.value.available == 3


def test_generated_pairs_respect_the_min_distance(make_grid):
    graph = make_grid(8)
    threshold = min_pair_distance(graph)
    for seed in (0, 1, 42):
        pairs = generate_pairs(graph, 100, seed)
        assert min(math.dist(graph.xy(a), graph.xy(b)) for a, b in pairs) >= threshold


def test_count_stops_at_the_limit(make_grid):
    graph = make_grid(8)
    assert available_pair_count(graph) > 100
    assert available_pair_count(graph, limit=100) == 100
