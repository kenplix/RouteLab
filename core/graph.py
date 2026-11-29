from collections.abc import Iterable, Mapping
from dataclasses import dataclass

import numpy as np

Point = tuple[float, float]


@dataclass(frozen=True, slots=True)
class Edge:
    id: int
    u: int
    v: int
    length: float
    """Length in meters."""
    geometry: tuple[Point, ...]
    """Projected (x, y) points, starting at `u` and ending at `v`."""

    def other(self, node: int) -> int:
        if node == self.u:
            return self.v
        if node == self.v:
            return self.u
        raise ValueError(f"Node {node} is not an endpoint of edge {self.id}")


class Graph:
    """Immutable undirected road multigraph keyed by OSM node ids."""

    def __init__(
        self,
        nodes: Mapping[int, Point],
        edges: Iterable[Edge],
        lonlat: Mapping[int, Point] | None = None,
    ) -> None:
        self._xy = dict(nodes)
        self._lonlat = dict(lonlat or {})
        self._edges = tuple(edges)
        self._edges_by_id: dict[int, Edge] = {}

        adjacency: dict[int, list[tuple[int, Edge]]] = {node: [] for node in self._xy}
        for edge in self._edges:
            if edge.u not in self._xy or edge.v not in self._xy:
                raise ValueError(f"Edge {edge.id} references an unknown node")
            if edge.length < 0:
                raise ValueError(f"Edge {edge.id} has a negative length")
            if edge.id in self._edges_by_id:
                raise ValueError(f"Duplicate edge id {edge.id}")
            self._edges_by_id[edge.id] = edge
            adjacency[edge.u].append((edge.v, edge))
            if edge.u != edge.v:
                adjacency[edge.v].append((edge.u, edge))
        self._adjacency = {node: tuple(items) for node, items in adjacency.items()}

        self._node_ids = tuple(sorted(self._xy))
        self._ids = np.array(self._node_ids, dtype=np.int64)
        coords = np.array([self._xy[node] for node in self._node_ids], dtype=float).reshape(-1, 2)
        self._xs = coords[:, 0]
        self._ys = coords[:, 1]

    @property
    def node_ids(self) -> tuple[int, ...]:
        return self._node_ids

    @property
    def edges(self) -> tuple[Edge, ...]:
        return self._edges

    @property
    def node_count(self) -> int:
        return len(self._node_ids)

    @property
    def edge_count(self) -> int:
        return len(self._edges)

    def has_node(self, node: int) -> bool:
        return node in self._xy

    def xy(self, node: int) -> Point:
        return self._xy[node]

    def lonlat(self, node: int) -> Point | None:
        return self._lonlat.get(node)

    def neighbors(self, node: int) -> tuple[tuple[int, Edge], ...]:
        return self._adjacency[node]

    def edge(self, edge_id: int) -> Edge:
        return self._edges_by_id[edge_id]

    def connected_components(self) -> list[frozenset[int]]:
        """Components ordered by size (largest first), then by smallest node id."""
        seen: set[int] = set()
        components: list[frozenset[int]] = []
        for start in self._node_ids:
            if start in seen:
                continue
            seen.add(start)
            stack = [start]
            component = [start]
            while stack:
                for neighbor, _ in self._adjacency[stack.pop()]:
                    if neighbor not in seen:
                        seen.add(neighbor)
                        stack.append(neighbor)
                        component.append(neighbor)
            components.append(frozenset(component))
        # Starts are visited in ascending id order, so a stable sort keeps the id tie-break.
        components.sort(key=len, reverse=True)
        return components

    def nearest_node(self, x: float, y: float) -> int | None:
        if not self._node_ids:
            return None
        distances = (self._xs - x) ** 2 + (self._ys - y) ** 2
        return int(self._ids[np.argmin(distances)])

    def nodes_in_bounds(self, min_x: float, min_y: float, max_x: float, max_y: float) -> list[int]:
        mask = (self._xs >= min_x) & (self._xs <= max_x) & (self._ys >= min_y) & (self._ys <= max_y)
        return self._ids[mask].tolist()

    def subgraph(self, node_ids: Iterable[int]) -> "Graph":
        """Keeps the given nodes and only the edges with both endpoints among them."""
        keep = set(node_ids)
        return Graph(
            nodes={node: self._xy[node] for node in keep},
            edges=(edge for edge in self._edges if edge.u in keep and edge.v in keep),
            lonlat={node: self._lonlat[node] for node in keep if node in self._lonlat},
        )
