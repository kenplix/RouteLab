# Task 11: Experiments tab (settings, run, table, export)

- **Branch:** `feature/experiments-tab`
- **Depends on:** task 10
- **Spec references:** 3.3, 5.4 (FR-21–FR-27, FR-29–FR-37), 5.4.1, 7.5 (UI-10, UI-11, UI-13, UI-14,
  UI-15), 7.7 (EX-01–EX-06), 7.8, AC-14–AC-17, AC-22, AC-24, AC-26–AC-32; extra check in section 11
  (viewport change after an experiment)

## Goal

A working Experiments tab on the shared map and active area:

- read-only map and area info;
- the three closed-list settings;
- running a series in the background with percentage progress;
- a per-pair results table;
- CSV export;
- all EX states.

Charts follow in task 12; reserve their space in the layout.

## In scope

- `app/experiments_model.py`: pure state model.
- `app/results_table.py`: `QAbstractTableModel`.
- `app/experiments_view.py`: full wiring.
- Disabling Open File and Find Route in Route Search while a series runs.
- Minimum pair distance (spec 1.9, FR-31): pairs must be at least `0.25 ×` the diagonal of the
  candidates' extent apart, so results differ between large, medium, and small visible areas.
- UI polish: a line under the tab bar and the same `Map File` section title in both tabs.

## Out of scope

Charts (task 12). Any map or minimap in this tab (FR-30, AC-24).

## Files

| File                             | Action |
|----------------------------------|--------|
| `app/experiments_model.py`       | create |
| `app/results_table.py`           | create |
| `app/experiments_view.py`        | modify |
| `app/main_window.py`             | modify (stop a running series on close; tab widget without document mode) |
| `app/route_search_view.py`       | modify (`Map File` section title) |
| `app/theme.py`                   | modify (tab bar inset; the pane's top border is the line under the tabs) |
| `experiments/pairs.py`           | modify (minimum pair distance) |
| `experiments/runner.py`          | modify (`min_pair_distance_m` in the snapshot) |
| `experiments/csv_export.py`      | modify (`min_pair_distance_m` and rule in the metadata) |
| `tests/test_experiments_model.py`| create |
| `tests/test_results_table.py`    | create |
| `tests/test_experiments_view.py` | create (headless smoke) |
| `tests/test_main_window.py`      | modify (new EX-01 footer text, shared section title) |
| `tests/test_pairs.py`, `tests/test_runner.py`, `tests/test_csv_export.py`, `tests/test_metrics.py` | modify |
| `docs/spec.md`                   | modify (version 1.9: FR-31, 5.7, 7.5 layout) |
| `docs/plans/00-overview.md`      | modify ("Experiment pairs") |
| `README.md`                      | modify: short "Running experiments" section |

`app/route_search_view.py` needs no change: task 09 already disables Open File and Find Route through
`RouteSearchModel.set_experiment_running`.

### Decisions made during implementation

- `stale` is derived, not stored: results are stale when the current area is missing or its bounds
  differ from `result.snapshot.bounds`. This also covers an area change during a run, and returning to
  exactly the snapshot area makes the results current again.
- The footer type is `ExperimentsFooter(status, kind, progress)`, because the Experiments footer has a
  progress percentage instead of metrics.
- EX-03 status text is `Running experiment…`; the percentage is shown once, by the footer progress bar
  and its `37%` label, not repeated in the status text.
- `progress(completed, total)` returns whether the integer percentage changed, so the view repaints the
  footer at most 101 times per series.
- Selecting the value that is already set does not clear the results.
- Results table: flat two-line headers (`Dijkstra\nVisited Nodes`, …) with light blue and purple header
  tints instead of a custom two-row header; median times with 3 decimals, because times on small maps
  are fractions of a millisecond.
- A failed series is reported only in the footer (EX-05); export write errors use a `QMessageBox`.
- Export adds `.csv` when the chosen name has no extension; the dialog starts in the last export
  folder (home folder at first).

### Minimum pair distance (spec 1.9, FR-31)

Uniform pairs include many neighbours with routes of 2–5 visited nodes, which add noise and hide the
effect of the area size. `experiments/pairs.py` now requires a straight-line distance of at least
`MIN_DISTANCE_RATIO = 0.25` times the diagonal of the candidates' bounding box:

- `min_pair_distance(graph)` returns the threshold in meters. The candidates' extent is used, not the
  viewport, because a zoomed-out viewport is mostly empty and would leave almost no eligible pairs.
- `available_pair_count(graph, limit=None)` counts eligible pairs row by row with NumPy and stops at
  `limit`; `ExperimentsModel` passes the largest Point Pairs option (100), which keeps it fast on large
  areas.
- `generate_pairs` keeps `random.Random(seed)` rejection sampling and also skips close pairs; it stays
  deterministic (AC-25).
- `ExperimentSnapshot.min_pair_distance_m` and the CSV keys `min_pair_distance_m` and
  `min_pair_distance_rule` record the threshold.

Measured on `maps/stanford-small.osm` (50 pairs, seed 42; areas scaled around the center):

| Area   | Eligible pairs | Mean visited, Dijkstra / A* | A*/Dijkstra | Min Dijkstra visited |
|--------|----------------|-----------------------------|-------------|----------------------|
| Full   | 56%            | 178 / 83                    | 0.47        | 71 (was 5)           |
| 60%    | 72%            | 114 / 61                    | 0.54        | 28 (was 4)           |
| 35%    | 66%            | 18 / 11                     | 0.63        | 5 (was 4)            |

A ratio of 0.5 left only 8–27% of the pairs (31 pairs on the small area), so 0.25 was chosen.

### UI polish

- The tab widget no longer uses document mode, so the pane's `border-top` from the style sheet draws
  the line under the tab bar (as in the mockups); `QTabWidget::tab-bar { left: 12px; }` aligns the tabs
  with the sidebar.
- Both tabs title the file section `Map File` (spec UI-02 and UI-14 use this name).

## Implementation notes

### `ExperimentsModel` (pure Python)

```python
class ExState(Enum):
    NO_MAP, READY, RUNNING, COMPLETED, ERROR    # "stale" is a flag on COMPLETED (EX-06)

class ExperimentsModel:
    config: ExperimentConfig
    def set_map(self, map_data: MapData | None) -> None: ...       # 3.3: reset results
    def set_area(self, area: ActiveArea | None) -> None: ...       # updates sizes, availability, stale flag
    def set_point_pairs(self, value: int) -> None: ...             # FR-37: clears results
    def set_repeats(self, value: int) -> None: ...
    def set_seed(self, value: int) -> None: ...
    def start_run(self) -> tuple[MapData, ActiveArea, ExperimentConfig]: ...
    def progress(self, completed: int, total: int) -> None: ...
    def run_succeeded(self, result: ExperimentResult) -> None: ...
    def run_failed(self, message: str) -> None: ...
    # derived
    available_pairs: int
    disabled_pair_options: frozenset[int]     # options > available_pairs (FR-35)
    run_enabled: bool
    export_enabled: bool
    settings_enabled: bool                    # False while RUNNING (FR-37)
    stale: bool                               # COMPLETED and current bounds != snapshot bounds
    footer: FooterContent
```

Rules:

- Area size and availability:
  - `set_area` stores the area and computes `available_pairs` with
    `experiments.pairs.available_pair_count(area.graph)`. The UI shows the node and edge counts of the
    current area, not of the snapshot (FR-30, EX-06).
  - `run_enabled` requires a map, an area, `config.point_pairs <= available_pairs`, and a state other
    than RUNNING (FR-35, AC-31).
- Settings changes:
  - A setting change while COMPLETED or ERROR clears the result and returns to READY; export becomes
    disabled (FR-37, AC-32).
  - Setting changes are refused while RUNNING.
- Stale results: `set_area` while COMPLETED marks the results stale when the bounds differ from
  `result.snapshot.bounds`. Results and metadata stay unchanged and nothing is recomputed (FR-32,
  EX-06, AC-26). If the area changes during RUNNING, the result is marked stale as soon as it arrives.
- `set_map` (new file): reset to READY or NO_MAP and drop results (3.3).
- `run_failed` → ERROR; no partial results are kept (EX-05).
- Footer: no numeric settings and no total run count, ever (FR-36, AC-30).

| Situation                                   | Status text                                                                                       | Kind    | Progress |
|---------------------------------------------|---------------------------------------------------------------------------------------------------|---------|----------|
| EX-01 no map                                | `No map loaded. Open an .osm file in the Route Search tab.`                                       | info    | hidden   |
| EX-02 ready                                 | `Ready to run experiment`                                                                         | info    | hidden   |
| ready but fewer than 10 pairs               | `Not enough point pairs in the active area. Zoom out in Route Search to expand it.`              | warning | hidden   |
| ready but the selected Point Pairs is too high | `Selected Point Pairs is not available for the current area. Choose a smaller value.`          | warning | hidden   |
| EX-03 running                               | `Running experiment…` (the progress bar label shows `37%`)                                       | busy    | 0–100    |
| EX-04 completed                             | `Experiment Completed`                                                                            | success | hidden   |
| EX-05 error                                 | `Experiment failed: <message>`                                                                    | error   | hidden   |
| EX-06 stale                                 | `Results refer to the previous map area. Run the experiment again for the current area.`          | warning | hidden   |

- The percentage is `floor(100 * completed / total)` from actual completed runs (EX-03).

### `ResultsTableModel` (`app/results_table.py`)

- Built from `ExperimentSummary.pairs`.
- Columns:

| # | Column                          |
|---|---------------------------------|
| 0 | Pair #                          |
| 1 | Start Node                      |
| 2 | End Node                        |
| 3 | Distance (km)                   |
| 4 | Dijkstra Visited Nodes          |
| 5 | Dijkstra Median Time (ms)       |
| 6 | A* Visited Nodes                |
| 7 | A* Median Time (ms)             |

- The Distance column uses the Dijkstra length with 2 decimals, or `—` if not found. Add a tooltip
  when the pair's lengths are inconsistent.
- Right-align numbers; header group colors are optional. A two-row grouped header (Dijkstra / A*) as in
  the mockup is nice-to-have: implement it only if it stays simple, for example by painting header
  sections with a custom `QHeaderView`. Otherwise use the flat titles above.
- `set_summary(summary | None)` resets the model.

### `ExperimentsView` wiring

- Sidebar:
  - "Map File": read-only name, `—` when there is no map;
  - "Active Area (Current Viewport)": Nodes and Edges with thousands separators, updated on
    `area_changed`;
  - "Experiment Settings": three `QComboBox`es with `setEditable(False)` (FR-33), filled from the
    option tuples with defaults 50, 5, 42 (AC-28).
- Disable unavailable Point Pairs items: `combo.model().item(i).setEnabled(False)` for values in
  `disabled_pair_options`. If the current value becomes invalid, keep it selected (never change it
  silently, FR-35) and block Run through the model.
- Buttons:
  - Run Experiment (primary): `model.start_run()`, then `state.set_experiment_running(True)`, then
    `start_task(...)` calling `run_experiment(..., on_progress=report, should_stop=stop_event.is_set)`.
    The progress payloads are `(completed, total)`.
  - Export CSV: `QFileDialog.getSaveFileName(self, "Export results", default_name, "CSV files
    (*.csv)")` with a default name like `routelab_<map-stem>_<yyyymmdd-hhmmss>.csv`. It calls
    `write_csv(path, result, area_is_current=not model.stale)`. Write errors are shown in a
    `QMessageBox`.
- Workspace:
  - "Results" title;
  - `QTableView` (alternating rows, stretch last section);
  - below it, a placeholder `QWidget` for the charts row of task 12;
  - an empty table in EX-01 and EX-02.
- Throttle the progress UI: update only when the integer percentage changes.
- Route Search: listen to `state.busy_changed`. While `experiment_running` is true, disable Open File
  and Find Route. Pan, zoom, and clicks stay allowed, because the series uses its own snapshot (FR-32).
- `MainWindow.closeEvent`: set the stop event and wait for the thread to finish (bounded wait).

## Tests and verification

```bash
pytest
python main.py
```

- `test_experiments_model.py` (pure, using `tests/fixtures/grid.osm` via `load_map` or a hand-built
  graph):
  - EX-01 → EX-02 when a map and area arrive;
  - availability: a small area disables options above `available_pairs`, and fewer than 10 pairs shows
    the warning and blocks Run;
  - RUNNING locks settings and export;
  - progress percentages;
  - success → COMPLETED with export enabled;
  - changing a setting afterwards clears results and disables export (AC-32);
  - an area change after completion sets stale and keeps the snapshot (AC-26);
  - a new map resets;
  - failure → ERROR with no result;
  - footer texts never contain the numeric setting values (AC-30).
- `test_results_table.py`: row and column counts, formatting, `—` for missing lengths.
- `test_pairs.py`: the threshold scales with the extent; close pairs are not eligible and generated
  pairs respect the threshold; counting stops at the limit. `test_runner.py` and
  `test_csv_export.py` check the threshold in the snapshot and the CSV metadata.
- `test_main_window.py`: both tabs title the file section `Map File`.
- `test_experiments_view.py` (headless):
  - combo boxes are not editable and hold exactly the allowed values with the right defaults (AC-28);
  - with a grid map loaded and an area set, Run with Point Pairs=10 and Repeats=1 completes (wait with
    an event loop and timeout) and the table has 10 rows;
  - Export writes a file to `tmp_path` (call the export method with a path, bypassing the dialog).
- Manual on `maps/stanford-small.osm`:
  1. run the defaults and watch the percentage progress;
  2. export a CSV and inspect the metadata;
  3. pan the map in Route Search; the results are marked stale and the area sizes update;
  4. change Repeats; the results clear.

## Definition of done

- EX-01 to EX-06 behave per spec 7.7; settings appear only in the sidebar.
- The series runs in the background; Route Search inputs that affect timing are locked during the run.
- CSV export works and keeps the original metadata.
- Tests pass.

## Commit message

```text
feat(ui): add Experiments tab with series runs, results table and CSV export

- read-only map file and active area sizes from the shared state
- non-editable Point Pairs, Repeats and Random Seed combo boxes with defaults
- disable unavailable pair counts and block runs without enough pairs
- background series with percentage progress and locked inputs
- per-pair results table with median times and visited nodes
- CSV export; stale marking after area change; reset on settings change
- stop a running series when the window closes
- require a minimum pair distance of 0.25 × the area diagonal, recorded in the CSV
- add the line under the tab bar and use the "Map File" title in both tabs
- docs: spec 1.9 defines the minimum pair distance
```

## MR title

`feat(ui): add Experiments tab with series runs, results table and CSV export`

## MR description

```markdown
## Summary
Implements the Experiments tab on top of the experiment engine: it uses the active area of
Route Search, runs Dijkstra and A* series in the background, and shows per-pair results with
CSV export.

## Changes
- `app/experiments_model.py`: pure state model for EX-01–EX-06, pair availability, settings
  locking and reset; stale results are derived from the current area and the snapshot bounds
- `app/results_table.py`: per-pair table (start/end node, distance, visited nodes and median time per
  algorithm) with tinted Dijkstra and A* headers and a tooltip for inconsistent lengths
- `app/experiments_view.py`: read-only Map File and Active Area, three non-editable combo boxes with
  unavailable Point Pairs disabled, Run Experiment with percentage progress in the footer, Export CSV
- Route Search keeps Open File and Find Route disabled while a series runs (existing lock from task 09)
- Clean shutdown of a running series on window close
- Pair selection (spec 1.9, FR-31): the two nodes of a pair are at least 0.25 × the diagonal of the
  reachable part of the visible area apart, so trivially close pairs are gone and results differ
  between zoom levels; the threshold is in the series snapshot and the CSV metadata
- UI: a line under the tab bar as in the mockups; both tabs title the file section "Map File"
- README: running experiments

The footer never shows the numeric settings or the total run count (FR-36). On `maps/stanford-small.osm` the
default series (500 runs) finishes in well under a second.

## How to test
1. `pytest`
2. `python main.py`, load `maps/stanford-small.osm`, open Experiments, run with defaults, export CSV
3. Pan the map → results are marked as stale and the area sizes update; export → metadata keeps the
   original area and says `area_is_current_at_export: no`
4. Change a setting → results cleared, Export disabled
5. Zoom in Route Search and rerun → shorter distances in the table; the CSV contains
   `min_pair_distance_m` for the new area
6. Both tabs show a line under the tab bar and the "Map File" section title

## Spec coverage
3.3, FR-21–FR-27, FR-29–FR-37, 5.4.1, 5.7, 7.5 (layout), UI-02, UI-10, UI-11, UI-13–UI-15,
EX-01–EX-06, AC-14–AC-17, AC-22, AC-24–AC-32
```
