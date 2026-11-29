# Task 03: Dijkstra and A* with metrics

- **Branch:** `feature/shortest-path-algorithms`
- **Depends on:** task 02
- **Spec references:** 5.5, 6.1–6.3, 8.2, NFR-06, NFR-07, AC-09, AC-19; extra checks in section 11
  (same start and end, isolated nodes, no route, parallel edges)

## Goal

Hand-written Dijkstra and A* over `core.graph.Graph`, returning the path, its cost, and execution
metrics, with timing that covers only the algorithm.

## In scope

- `core/algorithms/common.py`: `Algorithm`, `SearchResult`, `run_search`, shared path reconstruction.
- `core/algorithms/dijkstra.py`, `core/algorithms/astar.py`.
- Tests, using NetworkX only as an oracle inside tests.

## Out of scope

UI, experiments, OSM loading. No use of NetworkX or OSMnx shortest-path functions in application
code (6.3).

## Files

| File                                | Action |
|-------------------------------------|--------|
| `core/algorithms/__init__.py`       | modify: re-export `Algorithm`, `SearchResult`, `run_search` |
| `core/algorithms/common.py`         | create |
| `core/algorithms/dijkstra.py`       | create |
| `core/algorithms/astar.py`          | create |
| `tests/test_dijkstra.py`            | create |
| `tests/test_astar.py`               | create |
| `tests/test_run_search.py`          | create |

## Implementation notes

### Types

```python
class Algorithm(StrEnum):
    DIJKSTRA = "Dijkstra"
    ASTAR = "A*"

@dataclass(frozen=True, slots=True)
class SearchOutcome:            # returned by the raw algorithm functions
    found: bool
    path: tuple[int, ...]       # node ids, start..end; empty if not found
    path_edges: tuple[int, ...] # edge ids along the path (needed to draw the right parallel edge)
    cost: float | None          # meters; None if not found
    visited: frozenset[int]     # finalized nodes (for highlighting)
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
    visited_nodes: int          # len(visited)
    explored_edges: int
    elapsed_ns: int
```

### `run_search(graph, start, end, algorithm) -> SearchResult`

- Validate that `start` and `end` are in `graph`; otherwise raise `ValueError` with a clear message.
  Validation happens outside the timed region.
- Timing: `t0 = time.perf_counter_ns()`, call `dijkstra(...)` or `astar(...)`,
  `elapsed = time.perf_counter_ns() - t0`. Nothing else goes inside the timed block (5.5, 8.2).

### Algorithm rules (shared by both)

- Binary heap (`heapq`) with lazy deletion. Heap entries are `(priority, counter, node)` with a
  monotonically increasing `counter`, which gives deterministic tie-breaking (NFR-07).
- When a node is popped: skip it if it is already finalized (stale entry, not counted); otherwise
  finalize it and add it to `visited`. Stop as soon as `end` is finalized.
- For each `(neighbor, edge)` of a finalized node: `explored_edges += 1`, then relax using
  `edge.length`. Track `prev[node] = (prev_node, edge_id)` so the path is reconstructed with the exact
  parallel edge used.
- `start == end`: found, path `(start,)`, cost `0.0`, `visited == {start}`, `explored_edges == 0`.
- No route: `found=False`, empty path, `cost=None`, actual `visited` and `explored_edges` (RS-08 shows
  them).

### A*

- `h(n) = math.hypot(x_n - x_end, y_n - y_end)` in projected meters.
- Priority `f = g + h`. With weights equal to projected polyline lengths (task 04) the heuristic is
  admissible and consistent, so a finalized node is never reopened.
- Precompute nothing outside the timed call that Dijkstra would not also get; both algorithms take only
  `(graph, start, end)`.

## Tests and verification

```bash
pytest tests/test_dijkstra.py tests/test_astar.py tests/test_run_search.py
pytest
```

Test cases (parametrize over both algorithms where possible):

- Small hand-made graph with a known shortest path and cost.
- A shorter path that has more hops beats a longer path with fewer hops.
- Parallel edges: the cheaper of two parallel edges is chosen and its id appears in `path_edges`.
- Same start and end.
- Isolated node, or a target in another component: `found=False`, `length_m is None`, metrics
  are still populated.
- Unknown node id: `run_search` raises `ValueError`.
- Undirected behavior: the path A→B equals the path B→A reversed, and the costs are equal (AC-10).
- Oracle: on 50 seeded random geometric graphs (nodes at random coordinates, edges weighted by
  Euclidean length times a factor ≥ 1, some parallel edges), Dijkstra and A* costs equal
  `networkx.dijkstra_path_length` within `1e-6` (AC-09, NFR-06).
- A* finalizes no more nodes than Dijkstra on a grid graph with a far target (sanity check, not a
  strict guarantee in general).
- Determinism: repeated runs give identical paths and metrics (`elapsed_ns` excluded).
- `elapsed_ns > 0` and is an `int`.

## Definition of done

- Both algorithms are self-implemented and pass all tests, including the NetworkX oracle.
- Application modules do not import NetworkX.

## Commit message

```text
feat(core): implement Dijkstra and A* with search metrics

- heap-based Dijkstra and A* with deterministic tie-breaking
- straight-line heuristic in projected meters for A*
- visited nodes, explored edges and perf_counter_ns timing
- tests for edge cases and optimality against a NetworkX oracle
```

## MR title

`feat(core): implement Dijkstra and A* with search metrics`

## MR description

```markdown
## Summary
Adds hand-written Dijkstra and A* algorithms over the RouteLab graph, a common
`run_search` entry point, and execution metrics.

## Changes
- `core/algorithms/common.py`: `Algorithm`, `SearchResult`, `run_search` (times only the algorithm call
  with `perf_counter_ns`)
- `core/algorithms/dijkstra.py`, `core/algorithms/astar.py`: lazy-deletion heap, early exit at the
  target, parallel-edge-aware path reconstruction
- Metrics: visited (finalized) nodes, explored edges, route length, path
- Tests: same start and end, isolated node, no route, parallel edges, symmetry, determinism,
  optimality against NetworkX on random graphs (test-only dependency)

## How to test
`pytest tests/test_dijkstra.py tests/test_astar.py tests/test_run_search.py`

## Spec coverage
5.5, 6.1–6.3, 8.2, NFR-06, NFR-07, AC-09, AC-19
```
