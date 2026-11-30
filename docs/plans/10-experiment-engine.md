# Task 10: Experiment engine (pairs, runner, statistics, CSV)

- **Branch:** `feature/experiment-engine`
- **Depends on:** task 09
- **Spec references:** 5.4 (FR-23, FR-24, FR-26, FR-27, FR-29, FR-31, FR-32, FR-34), 5.4.1, 5.5, 7.7
  (length tolerance, median per pair), 8.2, NFR-07, AC-15, AC-17, AC-25, AC-26

## Goal

All experiment logic as plain Python, independent of Qt:

- reproducible pair generation;
- a series runner with progress and cancellation;
- per-pair and per-algorithm statistics;
- a frozen metadata snapshot;
- CSV export.

## In scope

- `experiments/pairs.py`, `experiments/runner.py`, `experiments/metrics.py`,
  `experiments/csv_export.py`.
- Unit tests.

## Out of scope

UI (task 11) and charts (task 12).

## Files

| File                          | Action |
|-------------------------------|--------|
| `experiments/pairs.py`        | create |
| `experiments/runner.py`       | create |
| `experiments/metrics.py`      | create |
| `experiments/csv_export.py`   | create |
| `tests/test_pairs.py`         | create |
| `tests/test_runner.py`        | create |
| `tests/test_metrics.py`       | create |
| `tests/test_csv_export.py`    | create |
| `docs/spec.md`                | modify (version 1.8: CSV value format in 5.7) |

## Implementation notes

### Settings (`experiments/runner.py`)

```python
POINT_PAIRS_OPTIONS = (10, 20, 30, 40, 50, 60, 70, 80, 90, 100)
REPEATS_OPTIONS = (1, 5, 10, 15, 20)
SEED_OPTIONS = (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 42)
DEFAULT_POINT_PAIRS, DEFAULT_REPEATS, DEFAULT_SEED = 50, 5, 42

@dataclass(frozen=True)
class ExperimentConfig:
    point_pairs: int = DEFAULT_POINT_PAIRS
    repeats: int = DEFAULT_REPEATS
    seed: int = DEFAULT_SEED
    # __post_init__: each value must be one of the allowed options (FR-33, AC-28)
    @property
    def total_runs(self) -> int:       # 2 × pairs × repeats (FR-34); never shown in the UI
        return 2 * self.point_pairs * self.repeats
```

### Pairs (`experiments/pairs.py`)

```python
class NotEnoughPairsError(ValueError): ...

def candidate_nodes(graph: Graph) -> list[int]: ...       # sorted nodes of the largest component
def available_pair_count(graph: Graph) -> int: ...        # n * (n - 1) // 2
def generate_pairs(graph: Graph, count: int, seed: int) -> list[tuple[int, int]]: ...
```

- Largest component: the first item of `Graph.connected_components()`, which is already ordered by size
  and then by smallest node id.
- `generate_pairs`:
  - raise `NotEnoughPairsError(available)` if `count > available`; never shrink silently (FR-35);
  - `rng = random.Random(seed)`;
  - loop: `a, b = rng.sample(nodes, 2)`; skip if `frozenset((a, b))` was already seen; otherwise
    append `(a, b)`.
  - The same graph, count, and seed always yield the same list (AC-25).

### Runner

```python
@dataclass(frozen=True)
class RunRecord:
    repeat: int            # 1-based
    pair_index: int        # 1-based
    algorithm: Algorithm
    start: int
    end: int
    found: bool
    length_m: float | None
    visited_nodes: int
    explored_edges: int
    elapsed_ns: int

@dataclass(frozen=True)
class ExperimentSnapshot:  # frozen metadata at start (FR-32, 8.2)
    map_file: str
    map_sha256: str
    crs: str
    bounds: Bounds
    lonlat_bounds: tuple[float, float, float, float] | None
    node_count: int
    edge_count: int
    config: ExperimentConfig
    started_at: datetime   # timezone-aware, local time

@dataclass(frozen=True)
class ExperimentResult:
    snapshot: ExperimentSnapshot
    pairs: tuple[tuple[int, int], ...]
    records: tuple[RunRecord, ...]
    finished_at: datetime
    @property
    def executed_runs(self) -> int: ...

class ExperimentCancelled(Exception): ...

def run_experiment(map_data: MapData, area: ActiveArea, config: ExperimentConfig,
                   on_progress: Callable[[int, int], None] | None = None,
                   should_stop: Callable[[], bool] | None = None) -> ExperimentResult: ...
```

- Build the snapshot first, then the pairs. A `NotEnoughPairsError` propagates to the caller.
- Order: for each repeat, for each pair, run Dijkstra and then A* via `run_search(area.graph, ...)`.
  Both algorithms use the same pair list in all repeats (FR-24, FR-31).
- Store only scalar metrics in `RunRecord` and drop `visited` sets, to keep memory flat for up to
  4000 runs.
- Call `on_progress(completed, total)` after each run. Check `should_stop()` before each run and raise
  `ExperimentCancelled` when it returns true. No partial `ExperimentResult` is ever returned (EX-05).
- Timing comes only from `SearchResult.elapsed_ns` (5.5).

### Statistics (`experiments/metrics.py`)

```python
LENGTH_REL_TOL, LENGTH_ABS_TOL = 1e-9, 1e-6   # meters

@dataclass(frozen=True)
class PairAlgorithmStats:
    visited_nodes: int
    explored_edges: int
    median_time_ms: float
    mean_time_ms: float
    length_m: float | None

@dataclass(frozen=True)
class PairSummary:
    pair_index: int
    start: int
    end: int
    by_algorithm: Mapping[Algorithm, PairAlgorithmStats]
    lengths_consistent: bool

@dataclass(frozen=True)
class AlgorithmSummary:
    algorithm: Algorithm
    runs: int
    mean_time_ms: float
    median_time_ms: float
    mean_visited_nodes: float
    median_visited_nodes: float
    mean_explored_edges: float
    found_runs: int

@dataclass(frozen=True)
class ExperimentSummary:
    pairs: tuple[PairSummary, ...]
    by_algorithm: Mapping[Algorithm, AlgorithmSummary]
    all_lengths_consistent: bool
    inconsistent_pairs: tuple[int, ...]

def summarize(result: ExperimentResult) -> ExperimentSummary: ...
def lengths_match(a: float | None, b: float | None) -> bool: ...
```

- Per pair and algorithm: the median and mean time over repeats. Visited and explored counts are
  deterministic across repeats; take them from the first repeat and assert equality in tests.
- Per algorithm: mean and median over **all** runs (FR-27).
- Length consistency per pair: `math.isclose(a, b, rel_tol=LENGTH_REL_TOL, abs_tol=LENGTH_ABS_TOL)`;
  both `None` counts as consistent (7.7).
- Use `statistics.median` and `statistics.fmean`.

### CSV (`experiments/csv_export.py`)

```python
def write_csv(path: Path, result: ExperimentResult, area_is_current: bool) -> None: ...
```

- UTF-8 with `newline=""` and the `csv` module.
- Metadata lines first, each `# key: value`:
  - `app: RouteLab`
  - `map_file`, `map_sha256`, `crs`
  - `bounds_projected` (min_x, min_y, max_x, max_y), `bounds_lonlat`
  - `active_nodes`, `active_edges`
  - `point_pairs`, `repeats`, `random_seed`
  - `planned_runs`, `executed_runs`
  - `started_at`, `finished_at` (ISO 8601)
  - `area_is_current_at_export: yes|no`
  - `data_source: Map data © OpenStreetMap contributors (ODbL)`
  - `length_tolerance` (the relative and absolute tolerances)
- Then a header and one row per run: `repeat, pair_index, algorithm, start_node, end_node, found,
  route_length_m, visited_nodes, explored_edges, execution_time_ns, execution_time_ms`.
- The metadata always comes from the snapshot of the result, never from the current area (FR-32,
  AC-26).
- Value format (spec 5.7, version 1.8): UTF-8 with `\n` line endings for both metadata and rows
  (`csv.writer(..., lineterminator="\n")`); `found` and `area_is_current_at_export` are `yes`/`no`;
  `route_length_m` is empty when no route was found; lengths and times are written at full precision;
  projected bounds with 3 decimals, lon/lat bounds with 7 decimals; timestamps in ISO 8601 with seconds.
- `metadata(result, area_is_current) -> list[tuple[str, str]]` is public so that the Experiments tab
  can reuse it if needed; `write_csv` only serializes it.

### Implementation details added during the task

- `ALGORITHMS = (Algorithm.DIJKSTRA, Algorithm.ASTAR)` in `runner.py` defines the run order and is
  reused by `metrics.py`.
- `NotEnoughPairsError(requested, available)` keeps both numbers as attributes, so the UI can show
  them (FR-35) without parsing the message.
- `ExperimentResult.records` is excluded from `repr` (up to 4000 records).
- Performance on `maps/stanford-small.osm` (280 nodes): 500 runs ≈ 0.03 s, 4000 runs ≈ 0.2 s.

## Tests and verification

```bash
pytest tests/test_pairs.py tests/test_runner.py tests/test_metrics.py tests/test_csv_export.py
pytest
```

- Pairs:
  - same seed gives the same list; a different seed gives a different list;
  - no duplicate unordered pairs; no `(a, a)`;
  - all nodes come from the largest component;
  - `NotEnoughPairsError` when requesting more than available (for example, a 4-node component has
    6 pairs, so requesting 10 fails);
  - the pair count of a component with exactly 5 nodes is 10.
- Config: invalid values raise; `total_runs` defaults to 500 and its range is 20..4000 (FR-34).
- Runner on a small grid graph:
  - the record count equals `total_runs`;
  - Dijkstra and A* alternate on the same pairs;
  - progress reaches `(total, total)`;
  - `should_stop` triggers `ExperimentCancelled`;
  - the snapshot fields equal the area at start.
- Metrics: synthetic records produce known medians and means; inconsistent lengths are detected;
  tolerance edge cases.
- CSV: round-trip by reading back with `csv` while skipping `#` lines. Check the row count, header, and
  metadata values; metadata does not change if a different area is passed later.

## Definition of done

- No Qt imports in `experiments/`.
- Deterministic pair generation (AC-25); statistics and CSV are correct; tests pass.

## Commit message

```text
feat(experiments): add experiment engine with statistics and CSV export

- reproducible seeded pair generation from the largest connected component
- series runner over Dijkstra and A* with progress and cancellation
- frozen snapshot of map, area and settings for each series
- per-pair and per-algorithm mean/median statistics with length tolerance
- CSV export with metadata header and raw per-run rows
- docs: spec 1.8 defines the CSV value format
```

## MR title

`feat(experiments): add experiment engine with statistics and CSV export`

## MR description

```markdown
## Summary
Implements the non-UI part of the Experiments module: pair generation, series execution,
statistics and CSV export.

## Changes
- `experiments/pairs.py`: unique unordered pairs from the largest component, `random.Random(seed)`,
  explicit `NotEnoughPairsError`
- `experiments/runner.py`: allowed settings (5.4.1), `ExperimentConfig.total_runs = 2 × pairs × repeats`,
  `run_experiment` with progress and cancellation, frozen `ExperimentSnapshot`
- `experiments/metrics.py`: median/mean time per pair and per algorithm, visited and explored
  counts, route length consistency within tolerance
- `experiments/csv_export.py`: `# key: value` metadata (file, SHA-256, bounds, sizes, settings,
  planned and executed runs) followed by raw per-run rows
- `docs/spec.md` 1.8: CSV value format (`yes`/`no`, empty length for missing routes, `\n` endings)

No Qt imports in `experiments/`. On `maps/stanford-small.osm`, 500 runs take about 0.03 s and 4000 runs about
0.2 s; Dijkstra and A* route lengths match for every pair.

## How to test
`pytest tests/test_pairs.py tests/test_runner.py tests/test_metrics.py tests/test_csv_export.py`

## Spec coverage
FR-23, FR-24, FR-26, FR-27, FR-29, FR-31, FR-32, FR-34, 5.4.1, 5.5, 8.2, NFR-07, AC-15, AC-17,
AC-25, AC-26
```
