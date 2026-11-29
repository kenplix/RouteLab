import hashlib
import math
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from functools import cached_property
from itertools import pairwise
from pathlib import Path
from typing import Any

import networkx as nx
import osmnx as ox
from pyproj import Transformer

from core.graph import Edge, Graph, Point
from core.osm_loader import MapLoadError, read_osm_graph, validate_osm_file
from core.viewport import Bounds, LonLatBounds

STAGES = (
    "Validating file",
    "Reading OpenStreetMap data",
    "Filtering drivable roads",
    "Simplifying road geometry",
    "Projecting coordinates",
    "Building graph",
)

# OSMnx `drive` network filter, matched exactly (see "Drive profile" in docs/plans/00-overview.md).
_EXCLUDED_TAG_VALUES = {
    "highway": frozenset({
        "abandoned", "bridleway", "bus_guideway", "construction", "corridor", "cycleway", "elevator",
        "escalator", "footway", "no", "path", "pedestrian", "planned", "platform", "proposed",
        "raceway", "razed", "rest_area", "service", "services", "steps", "track",
    }),
    "area": frozenset({"yes"}),
    "access": frozenset({"private"}),
    "motor_vehicle": frozenset({"no"}),
    "motorcar": frozenset({"no"}),
    "service": frozenset({
        "alley", "driveway", "emergency_access", "parking", "parking_aisle", "private",
    }),
}


@dataclass(frozen=True)
class MapData:
    path: Path
    file_name: str
    sha256: str
    crs: str
    graph: Graph
    bounds: Bounds
    """Projected extent of the full graph."""

    @cached_property
    def _to_wgs84(self) -> Transformer:
        return Transformer.from_crs(self.crs, "EPSG:4326", always_xy=True)

    def to_lonlat(self, x: float, y: float) -> Point:
        lon, lat = self._to_wgs84.transform(x, y)
        return lon, lat

    def bounds_to_lonlat(self, bounds: Bounds) -> LonLatBounds:
        return self._to_wgs84.transform_bounds(bounds.min_x, bounds.min_y, bounds.max_x, bounds.max_y)


def is_drivable(attrs: Mapping[str, Any]) -> bool:
    """Tag values may be lists after OSMnx merges ways; any excluded element excludes the edge."""
    if "highway" not in attrs:
        return False
    for key, excluded in _EXCLUDED_TAG_VALUES.items():
        value = attrs.get(key)
        if any(item in excluded for item in (value if isinstance(value, list) else [value])):
            return False
    return True


def load_map(path: str | Path, on_stage: Callable[[str], None] | None = None) -> MapData:
    path = Path(path)
    stages = iter(STAGES)

    def next_stage() -> None:
        stage = next(stages)
        if on_stage is not None:
            on_stage(stage)

    next_stage()
    validate_osm_file(path)
    with path.open("rb") as file:
        sha256 = hashlib.file_digest(file, "sha256").hexdigest()

    next_stage()
    G = read_osm_graph(path)

    next_stage()
    G.remove_edges_from(
        [(u, v, k) for u, v, k, data in G.edges(keys=True, data=True) if not is_drivable(data)]
    )
    G.remove_nodes_from(list(nx.isolates(G)))
    if G.number_of_edges() == 0:
        raise MapLoadError("The file contains no drivable roads.")

    next_stage()
    G = ox.simplify_graph(G)

    next_stage()
    lonlat = {node: (data["x"], data["y"]) for node, data in G.nodes(data=True)}
    G = ox.project_graph(G)

    next_stage()
    graph = _build_graph(ox.convert.to_undirected(G), lonlat)
    xs, ys = zip(*map(graph.xy, graph.node_ids))
    return MapData(
        path=path,
        file_name=path.name,
        sha256=sha256,
        crs=str(G.graph["crs"]),
        graph=graph,
        bounds=Bounds(min(xs), min(ys), max(xs), max(ys)),
    )


def _build_graph(G: nx.MultiGraph, lonlat: Mapping[int, Point]) -> Graph:
    nodes = {node: (float(data["x"]), float(data["y"])) for node, data in G.nodes(data=True)}
    edges = []
    for edge_id, (u, v, key) in enumerate(sorted(G.edges(keys=True))):
        data = G.edges[u, v, key]
        # `to_undirected` always sets `geometry`, drawn from the original `from` node.
        coords = [(float(x), float(y)) for x, y in data["geometry"].coords]
        if data["from"] != u:
            coords.reverse()
        coords[0], coords[-1] = nodes[u], nodes[v]
        length = sum(math.dist(a, b) for a, b in pairwise(coords))
        edges.append(Edge(edge_id, u, v, length, tuple(coords)))
    return Graph(nodes, edges, lonlat)
