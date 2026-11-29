from time import perf_counter_ns

from core.algorithms.astar import astar
from core.algorithms.common import Algorithm, SearchResult
from core.algorithms.dijkstra import dijkstra
from core.graph import Graph

_IMPLEMENTATIONS = {Algorithm.DIJKSTRA: dijkstra, Algorithm.ASTAR: astar}


def run_search(graph: Graph, start: int, end: int, algorithm: Algorithm) -> SearchResult:
    for node in (start, end):
        if not graph.has_node(node):
            raise ValueError(f"Node {node} is not in the graph")
    implementation = _IMPLEMENTATIONS[algorithm]

    started = perf_counter_ns()
    outcome = implementation(graph, start, end)
    elapsed_ns = perf_counter_ns() - started

    return SearchResult(
        algorithm=algorithm,
        start=start,
        end=end,
        found=outcome.found,
        path=outcome.path,
        path_edges=outcome.path_edges,
        length_m=outcome.cost,
        visited=outcome.visited,
        visited_nodes=len(outcome.visited),
        explored_edges=outcome.explored_edges,
        elapsed_ns=elapsed_ns,
    )
