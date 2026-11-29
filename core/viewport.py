from dataclasses import dataclass

from core.graph import Graph

LonLatBounds = tuple[float, float, float, float]
"""(min_lon, min_lat, max_lon, max_lat)."""


@dataclass(frozen=True, slots=True)
class Bounds:
    """Axis-aligned rectangle in projected meters."""

    min_x: float
    min_y: float
    max_x: float
    max_y: float

    def __post_init__(self) -> None:
        if self.min_x > self.max_x or self.min_y > self.max_y:
            raise ValueError(f"Invalid bounds: {self}")

    @property
    def width(self) -> float:
        return self.max_x - self.min_x

    @property
    def height(self) -> float:
        return self.max_y - self.min_y

    def contains(self, x: float, y: float) -> bool:
        return self.min_x <= x <= self.max_x and self.min_y <= y <= self.max_y


@dataclass(frozen=True, slots=True)
class ActiveArea:
    """Immutable snapshot of the subgraph inside the visible map area."""

    graph: Graph
    bounds: Bounds
    lonlat_bounds: LonLatBounds | None = None

    @property
    def node_count(self) -> int:
        return self.graph.node_count

    @property
    def edge_count(self) -> int:
        return self.graph.edge_count

    def contains_node(self, node: int) -> bool:
        return self.graph.has_node(node)


def build_active_area(
    graph: Graph, bounds: Bounds, lonlat_bounds: LonLatBounds | None = None
) -> ActiveArea:
    """Spec 4.3: nodes inside the bounds plus edges with both endpoints inside."""
    nodes = graph.nodes_in_bounds(bounds.min_x, bounds.min_y, bounds.max_x, bounds.max_y)
    return ActiveArea(graph.subgraph(nodes), bounds, lonlat_bounds)
