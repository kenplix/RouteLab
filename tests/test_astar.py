import pytest

from core.algorithms.astar import astar
from core.algorithms.dijkstra import dijkstra

LINE_NODES = {5: (-10.0, 0.0), 1: (0.0, 0.0), 2: (10.0, 0.0), 3: (20.0, 0.0), 4: (30.0, 0.0)}


def test_heuristic_skips_nodes_leading_away(make_graph):
    graph = make_graph(LINE_NODES, [(5, 1), (1, 2), (2, 3), (3, 4)])

    outcome = astar(graph, 1, 3)

    assert outcome.path == (1, 2, 3)
    assert outcome.cost == 20.0
    assert outcome.visited == frozenset({1, 2, 3})
    assert outcome.explored_edges == 4


def test_visits_fewer_nodes_than_dijkstra_on_grid(make_grid):
    grid = make_grid(10)
    start, end = 50, 59  # left and right ends of the middle row

    a_star = astar(grid, start, end)
    reference = dijkstra(grid, start, end)

    assert a_star.cost == pytest.approx(reference.cost)
    assert len(a_star.visited) < len(reference.visited)
