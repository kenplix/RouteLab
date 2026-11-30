import pytest

from experiments.pairs import (
    NotEnoughPairsError,
    available_pair_count,
    candidate_nodes,
    generate_pairs,
)


@pytest.fixture
def two_components(make_graph):
    """A 5-node path 10..14 and a 3-node path 0..2."""
    nodes = {n: (n * 10.0, 0.0) for n in [*range(3), *range(10, 15)]}
    edges = [(0, 1), (1, 2), (10, 11), (11, 12), (12, 13), (13, 14)]
    return make_graph(nodes, edges)


def test_candidates_come_from_the_largest_component(two_components):
    assert candidate_nodes(two_components) == [10, 11, 12, 13, 14]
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
