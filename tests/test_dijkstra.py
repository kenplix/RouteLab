from core.algorithms.dijkstra import dijkstra

LINE_NODES = {5: (-10.0, 0.0), 1: (0.0, 0.0), 2: (10.0, 0.0), 3: (20.0, 0.0), 4: (30.0, 0.0)}


def test_metrics_and_early_exit(make_graph):
    graph = make_graph(LINE_NODES, [(5, 1), (1, 2), (2, 3), (3, 4)])

    outcome = dijkstra(graph, 1, 3)

    assert outcome.path == (1, 2, 3)
    assert outcome.cost == 20.0
    # Node 5 is as close as node 2, so it is finalized too; node 4 lies beyond the target.
    assert outcome.visited == frozenset({1, 2, 5, 3})
    assert outcome.explored_edges == 5


def test_stale_heap_entries_are_not_counted(make_graph):
    nodes = {1: (0.0, 0.0), 2: (1.0, 0.0), 3: (0.5, 0.5), 4: (90.0, 0.0)}
    # Node 2 is first queued at 10 via the direct edge, then improved to 2 via node 3.
    graph = make_graph(nodes, [(1, 2, 10.0), (1, 3, 1.0), (3, 2, 1.0), (2, 4, 100.0)])

    outcome = dijkstra(graph, 1, 4)

    assert outcome.path == (1, 3, 2, 4)
    assert outcome.cost == 102.0
    assert len(outcome.visited) == 4
    assert outcome.explored_edges == 7
