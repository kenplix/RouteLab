# Task 02: Graph model and active-area subgraph

- **Branch:** `feature/graph-model`
- **Depends on:** task 01
- **Spec references:** 3.4, 3.5, 4.1–4.3, 7.3 (graph is not modified by navigation), section 3.2
  step 7 (spatial data for fast node lookup), NFR-07, NFR-08, AC-06, AC-10

## Goal

Provide the application's own immutable road-graph model and the single rule that turns a projected
bounding box into an active subgraph. No Qt and no OSMnx here.

## In scope

- `core/graph.py`: `Edge`, `Graph`.
- `core/viewport.py`: `Bounds`, `ActiveArea`, `build_active_area`.
- Unit tests for both.

## Out of scope

Algorithms (task 03), OSM parsing (task 04), any UI.

## Files

| File                     | Action |
|--------------------------|--------|
| `core/graph.py`          | create |
| `core/viewport.py`       | create |
| `tests/test_graph.py`    | create |
| `tests/test_viewport.py` | create |

## Implementation notes

### `core/graph.py`

```python
@dataclass(frozen=True, slots=True)
class Edge:
    id: int
    u: int
    v: int
    length: float                                # meters
    geometry: tuple[tuple[float, float], ...]    # projected (x, y), starts at u, ends at v

    def other(self, node: int) -> int: ...
```

`Graph`:

- Constructor: `Graph(nodes: Mapping[int, tuple[float, float]], edges: Iterable[Edge],
  lonlat: Mapping[int, tuple[float, float]] | None = None)`. Validate that both edge endpoints exist
  (raise `ValueError` otherwise) and that `length >= 0`.
- Undirected: each edge is reachable from both endpoints. Parallel edges between the same pair are
  kept as distinct `Edge` objects. Self-loops are kept; algorithms ignore them naturally.
- Adjacency: `dict[int, tuple[tuple[int, Edge], ...]]`, built once in edge order, so iteration order is
  deterministic.
- Public API (keep it small):
  - `node_ids` (tuple, sorted), `edges` (tuple), `node_count`, `edge_count`
  - `has_node(node)`, `xy(node)`, `lonlat(node)` (returns `None` when unknown)
  - `neighbors(node) -> tuple[tuple[int, Edge], ...]`
  - `edge(edge_id) -> Edge`
  - `connected_components() -> list[frozenset[int]]`: iterative BFS/DFS with no recursion, sorted by
    size descending and then by smallest node id ascending
  - `nearest_node(x, y) -> int | None`: NumPy vectorized squared distance over cached coordinate
    arrays; `None` for an empty graph; ties go to the smallest node id
  - `nodes_in_bounds(min_x, min_y, max_x, max_y) -> list[int]`: NumPy boolean mask, inclusive borders
  - `subgraph(node_ids: Iterable[int]) -> Graph`: keeps the given nodes and only edges with **both**
    endpoints in the set, preserving edge ids and order
- Cache NumPy arrays (`_ids`, `_xs`, `_ys`) lazily or in the constructor.
- The graph is never mutated after construction (no public setters).

### `core/viewport.py`

```python
@dataclass(frozen=True, slots=True)
class Bounds:
    min_x: float
    min_y: float
    max_x: float
    max_y: float
    # validation in __post_init__: min <= max
    def contains(self, x: float, y: float) -> bool: ...
    @property
    def width(self) -> float: ...
    @property
    def height(self) -> float: ...

@dataclass(frozen=True, slots=True)
class ActiveArea:
    graph: Graph
    bounds: Bounds
    lonlat_bounds: tuple[float, float, float, float] | None = None  # (min_lon, min_lat, max_lon, max_lat)
    @property
    def node_count(self) -> int: ...
    @property
    def edge_count(self) -> int: ...
    def contains_node(self, node: int) -> bool: ...

def build_active_area(graph: Graph, bounds: Bounds, lonlat_bounds=None) -> ActiveArea:
    """Spec 4.3: nodes inside bounds plus edges with both endpoints inside."""
```

Implement the spec 4.3 rule in exactly one place (`build_active_area`), because Route Search and
Experiments must share it.

## Tests and verification

```bash
pytest tests/test_graph.py tests/test_viewport.py
pytest
```

Test cases:

- Building a graph; neighbors are symmetric for undirected edges (AC-10).
- Two parallel edges between the same nodes are both present and have different ids.
- An edge with an unknown endpoint raises `ValueError`.
- `connected_components` on a graph with two components and an isolated node; check the ordering rule.
- `nearest_node`: exact hit, tie-break, empty graph.
- `nodes_in_bounds`: borders are inclusive.
- `build_active_area`: nodes outside are dropped, edges crossing the border are dropped, and an edge
  with both ends inside but geometry bulging outside is kept.
- The original graph is unchanged after building a subgraph (7.3).
- Determinism: building the same subgraph twice yields identical `node_ids` and edge id order.

## Definition of done

- All new tests pass; no Qt or OSMnx imports in `core/graph.py` and `core/viewport.py`.
- The public API matches the shared contracts in the overview.

## Commit message

```text
feat(core): add road graph model and active-area subgraph

- immutable undirected multigraph with edge geometry and lengths
- connected components, nearest-node and bounding-box queries
- single active-area rule shared by route search and experiments
- unit tests for graph and viewport logic
```

## MR title

`feat(core): add road graph model and active-area subgraph`

## MR description

```markdown
## Summary
Adds RouteLab's own graph model and the rule that turns the visible map area into the
active subgraph used by both tabs.

## Changes
- `core/graph.py`: immutable undirected multigraph (`Edge`, `Graph`) with parallel edges,
  edge geometry, connected components, NumPy-based nearest-node and bounds queries
- `core/viewport.py`: `Bounds`, `ActiveArea`, `build_active_area` (spec 4.3: nodes inside
  the bounds, edges with both endpoints inside)
- Unit tests

## How to test
`pytest tests/test_graph.py tests/test_viewport.py`

## Spec coverage
3.4, 3.5, 4.1–4.3, NFR-07, NFR-08, AC-06, AC-10
```
