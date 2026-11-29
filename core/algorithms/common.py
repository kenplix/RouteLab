from dataclasses import dataclass
from enum import StrEnum


class Algorithm(StrEnum):
    DIJKSTRA = "Dijkstra"
    ASTAR = "A*"


@dataclass(frozen=True, slots=True)
class SearchOutcome:
    """Raw output of an algorithm, without timing."""

    found: bool
    path: tuple[int, ...]
    path_edges: tuple[int, ...]
    cost: float | None
    visited: frozenset[int]
    explored_edges: int


@dataclass(frozen=True, slots=True)
class SearchResult:
    algorithm: Algorithm
    start: int
    end: int
    found: bool
    path: tuple[int, ...]
    path_edges: tuple[int, ...]
    length_m: float | None
    visited: frozenset[int]
    visited_nodes: int
    explored_edges: int
    elapsed_ns: int


def reconstruct_path(
    prev: dict[int, tuple[int, int]], start: int, end: int
) -> tuple[tuple[int, ...], tuple[int, ...]]:
    """Walks `prev` (node -> (previous node, edge id)) back from `end` to `start`."""
    nodes = [end]
    edges: list[int] = []
    node = end
    while node != start:
        node, edge_id = prev[node]
        nodes.append(node)
        edges.append(edge_id)
    return tuple(reversed(nodes)), tuple(reversed(edges))
