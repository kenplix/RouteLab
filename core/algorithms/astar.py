from heapq import heappop, heappush
from itertools import count
from math import hypot, inf

from core.algorithms.common import SearchOutcome, reconstruct_path
from core.graph import Graph


def astar(graph: Graph, start: int, end: int) -> SearchOutcome:
    target_x, target_y = graph.xy(end)

    def heuristic(node: int) -> float:
        x, y = graph.xy(node)
        return hypot(x - target_x, y - target_y)

    cost_so_far = {start: 0.0}
    prev: dict[int, tuple[int, int]] = {}
    visited: set[int] = set()
    explored_edges = 0
    order = count()
    heap = [(heuristic(start), next(order), start)]

    while heap:
        _, _, node = heappop(heap)
        if node in visited:
            continue
        visited.add(node)
        cost = cost_so_far[node]
        if node == end:
            path, path_edges = reconstruct_path(prev, start, end)
            return SearchOutcome(True, path, path_edges, cost, frozenset(visited), explored_edges)

        # Edge weights are projected polyline lengths, so the heuristic is consistent and
        # finalized nodes never need to be reopened.
        for neighbor, edge in graph.neighbors(node):
            explored_edges += 1
            if neighbor in visited:
                continue
            candidate = cost + edge.length
            if candidate < cost_so_far.get(neighbor, inf):
                cost_so_far[neighbor] = candidate
                prev[neighbor] = (node, edge.id)
                heappush(heap, (candidate + heuristic(neighbor), next(order), neighbor))

    return SearchOutcome(False, (), (), None, frozenset(visited), explored_edges)
