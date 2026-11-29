from heapq import heappop, heappush
from itertools import count
from math import inf

from core.algorithms.common import SearchOutcome, reconstruct_path
from core.graph import Graph


def dijkstra(graph: Graph, start: int, end: int) -> SearchOutcome:
    distance = {start: 0.0}
    prev: dict[int, tuple[int, int]] = {}
    visited: set[int] = set()
    explored_edges = 0
    order = count()
    heap = [(0.0, next(order), start)]

    while heap:
        dist, _, node = heappop(heap)
        if node in visited:
            continue
        visited.add(node)
        if node == end:
            path, path_edges = reconstruct_path(prev, start, end)
            return SearchOutcome(True, path, path_edges, dist, frozenset(visited), explored_edges)

        for neighbor, edge in graph.neighbors(node):
            explored_edges += 1
            if neighbor in visited:
                continue
            candidate = dist + edge.length
            if candidate < distance.get(neighbor, inf):
                distance[neighbor] = candidate
                prev[neighbor] = (node, edge.id)
                heappush(heap, (candidate, next(order), neighbor))

    return SearchOutcome(False, (), (), None, frozenset(visited), explored_edges)
