# RouteLab Implementation Plan: Overview

This directory decomposes the RouteLab specification ([docs/spec.md](../spec.md)) and the UI mockups
([design/route-search-states.png](../../design/route-search-states.png),
[design/experiments.png](../../design/experiments.png)) into 13 sequential tasks. Each task is a
self-contained plan for one AI agent run and is delivered as exactly one Merge Request.

Tasks must be executed strictly in order: every task assumes all previous tasks are merged into `main`.
Progress is tracked in [STATUS.md](STATUS.md).

## Task list

| #  | Plan                                                                         | Branch                                | Outcome                                                        |
|----|------------------------------------------------------------------------------|---------------------------------------|----------------------------------------------------------------|
| 01 | [01-project-scaffold.md](01-project-scaffold.md)                             | `chore/project-scaffold`              | Packages, dependencies, pytest config, README, empty window    |
| 02 | [02-graph-model.md](02-graph-model.md)                                       | `feature/graph-model`                 | Own graph model, bounds, active-area subgraph                  |
| 03 | [03-shortest-path-algorithms.md](03-shortest-path-algorithms.md)             | `feature/shortest-path-algorithms`    | Dijkstra, A*, metrics, timing, tests                           |
| 04 | [04-osm-loading.md](04-osm-loading.md)                                       | `feature/osm-loading`                 | `.osm` validation, drive filter, projection, `MapData`         |
| 05 | [05-main-window-shell.md](05-main-window-shell.md)                           | `feature/main-window-shell`           | Shared layout, theme, footer, OSM attribution, `AppState`      |
| 06 | [06-map-view.md](06-map-view.md)                                             | `feature/map-view`                    | Road network rendering, pan, zoom, fit, viewport signal        |
| 07 | [07-map-loading-ui.md](07-map-loading-ui.md)                                 | `feature/map-loading-ui`              | Open File, background loading, RS-01/02/03/09                  |
| 08 | [08-active-area-point-selection.md](08-active-area-point-selection.md)       | `feature/active-area-point-selection` | Active area from viewport, start/end selection, Clear, RS-10   |
| 09 | [09-route-search-execution.md](09-route-search-execution.md)                 | `feature/route-search-execution`      | Algorithm choice, Find Route, route rendering, RS-06/07/08     |
| 10 | [10-experiment-engine.md](10-experiment-engine.md)                           | `feature/experiment-engine`           | Pair generation, series runner, statistics, CSV (no Qt)        |
| 11 | [11-experiments-tab.md](11-experiments-tab.md)                               | `feature/experiments-tab`             | Experiments UI, settings, table, export, EX-01..EX-06          |
| 12 | [12-experiment-charts.md](12-experiment-charts.md)                           | `feature/experiment-charts`           | Matplotlib comparison charts                                   |
| 13 | [13-qa-and-docs.md](13-qa-and-docs.md)                                       | `chore/qa-and-docs`                   | Demo run, performance check, edge cases, final docs            |

```mermaid
flowchart LR
    T01[01_scaffold] --> T02[02_graph] --> T03[03_algorithms] --> T04[04_osm_loading]
    T04 --> T05[05_window_shell] --> T06[06_map_view] --> T07[07_map_loading_ui]
    T07 --> T08[08_active_area_points] --> T09[09_route_search]
    T09 --> T10[10_experiment_engine] --> T11[11_experiments_tab] --> T12[12_charts] --> T13[13_qa_docs]
```

## How an agent uses a plan

1. Check out a new branch from up-to-date `main` with the name given in the plan.
2. Read the plan, this overview, and the referenced sections of `docs/spec.md`.
3. Implement only what is in scope. If something in the plan contradicts the specification, the
   specification wins; record the deviation in the MR description.
4. Run every command listed under "Tests and verification" and make sure they pass.
5. Set the task's row in [STATUS.md](STATUS.md) to `Done` and note any deviations from the plan
   (see the update rules there).
6. **Do not run `git commit`, `git push`, or create the MR.** The agent only changes files.
7. Finish by printing the final commit message, MR title, and MR description from the plan, adjusted
   if the delivered scope differs from the plan.

## Global conventions

- **Language.** All code, identifiers, comments, docstrings, UI strings, log messages, README, and docs
  are in English.
- **Python.** The version is pinned in `mise.toml` (currently 3.15.2); the specification requires 3.12+.
  Wheels for PySide6, OSMnx, shapely, pyproj, numpy, and matplotlib exist for this version.
- **Dependencies.** A single `requirements.txt` (runtime and test dependencies). `pyproject.toml`
  contains only pytest configuration.
- **No Makefile.** Setup and run are three or four shell commands documented in `README.md`; a
  Makefile would add nothing.
- **README.md** describes, in English, how to set up, run, and test the app. Any task that changes how
  the app is run or tested updates the README in the same MR.
- **Commits.** Conventional commits (`feat`, `fix`, `chore`, `docs`, `refactor`, `test`). One commit
  per task is suggested; its message is given in each plan.
- **Mockups are visual references only.** They are not a tested Qt prototype, and all numbers in them are
  placeholders. Behavior, states, extra statistics, and error handling follow the specification.
  For example, the loading percentage in the RS-02 mockup is not implemented: unknown progress uses an
  indeterminate `QProgressBar`.
- **Testability.** UI state logic lives in plain Python classes (`*Model`) that are unit-tested without
  pytest-qt. Qt widgets only render model state and forward user events. Qt smoke tests run headless
  with `QT_QPA_PLATFORM=offscreen` (set in `tests/conftest.py`).
- **Threads.** Long operations (map loading, route search, experiment series) run in a worker
  `QObject` moved to a `QThread`; results and progress come back through signals; the GUI is updated
  only on the main thread.
- **Code style.** Type hints, dataclasses for value objects, short functions, early returns, no
  speculative abstractions. Comments only for constraints the code cannot express.

## Module layout (target state)

```text
routelab/
├── main.py
├── requirements.txt
├── pyproject.toml              # pytest config only
├── README.md
├── app/
│   ├── main_window.py          # QMainWindow, tabs, worker shutdown
│   ├── state.py                # AppState: shared map + active area + busy flags
│   ├── theme.py                # QSS and color constants
│   ├── widgets.py              # shared tab layout, footer, sidebar sections, attribution
│   ├── workers.py              # generic QThread background task
│   ├── map_view.py             # QGraphicsView road map
│   ├── route_search_model.py   # pure Route Search state machine
│   ├── route_search_view.py    # Route Search tab
│   ├── experiments_model.py    # pure Experiments state machine
│   ├── experiments_view.py     # Experiments tab
│   ├── results_table.py        # QAbstractTableModel for per-pair results
│   └── charts_panel.py         # FigureCanvasQTAgg cards
├── core/
│   ├── graph.py
│   ├── viewport.py
│   ├── osm_loader.py
│   ├── map_processor.py
│   └── algorithms/
│       ├── common.py           # Algorithm, SearchOutcome, SearchResult
│       ├── dijkstra.py
│       ├── astar.py
│       └── search.py           # run_search: validation and timing
├── experiments/
│   ├── pairs.py
│   ├── runner.py
│   ├── metrics.py
│   ├── csv_export.py
│   └── charts.py
├── tests/
│   ├── conftest.py
│   └── fixtures/*.osm
└── maps/
    ├── stanford-small.osm       # committed demo map (OpenStreetMap, ODbL)
    └── cache/                  # git-ignored, reserved
```

## Shared contracts

These names are introduced by early tasks and relied on by later ones. Keep them stable; if a task
must change one, it updates all call sites in the same MR.

- `core.graph.Edge(id, u, v, length, geometry)`: `length` in meters; `geometry` is a tuple of
  projected `(x, y)` points starting at `u` and ending at `v`.
- `core.graph.Graph`: immutable; node ids are OSM node ids (`int`); `neighbors(node)` yields
  `(other_node, edge)`; supports parallel edges.
- `core.viewport.Bounds(min_x, min_y, max_x, max_y)`: projected meters.
- `core.viewport.ActiveArea(graph, bounds, lonlat_bounds)`: frozen snapshot of the active subgraph.
- `core.algorithms.Algorithm` (`DIJKSTRA = "Dijkstra"`, `ASTAR = "A*"`), `SearchResult`,
  `run_search(graph, start, end, algorithm) -> SearchResult`. Types live in `common.py`,
  `run_search` in `search.py`; all three are re-exported from `core.algorithms`.
- `core.map_processor.MapData`: file path and name, SHA-256, CRS, full graph, full bounds,
  `to_lonlat(x, y)`; `load_map(path, on_stage=None) -> MapData`; `core.osm_loader.MapLoadError`.
- `app.state.AppState(QObject)`: signals `map_changed`, `area_changed`, `busy_changed`.
- `experiments.runner.ExperimentConfig`, `ExperimentResult`; `experiments.metrics.summarize`.

## Cross-cutting technical decisions

The normative parts of these decisions are part of the specification since v1.6: drive profile
(3.2.1), edge length (3.5), metrics (5.5), CSV format (5.7), heuristic (6.2), point selection (7.4),
locking (7.6), length tolerance (7.7), pair eligibility (FR-31). The list below adds implementation
details.

- **Drive profile.** Mirrors the OSMnx `drive` network filter (OSMnx 2.x `_overpass.py`), applied with
  exact value matching. A way is kept only if it has a `highway` tag and none of these hold:
  - `highway` in {abandoned, bridleway, bus_guideway, construction, corridor, cycleway, elevator,
    escalator, footway, no, path, pedestrian, planned, platform, proposed, raceway, razed, rest_area,
    service, services, steps, track};
  - `area == "yes"`;
  - `access == "private"`;
  - `motor_vehicle == "no"` or `motorcar == "no"`;
  - `service` in {alley, driveway, emergency_access, parking, parking_aisle, private}.
- **Loading pipeline.** `ox.graph_from_xml` parses every way in the file (including buildings), so
  filtering must happen before simplification:
  `graph_from_xml(path, simplify=False, retain_all=True)` with `motor_vehicle` and `motorcar` added
  to `ox.settings.useful_tags_way`, then drop non-drive edges and isolated nodes, then
  `ox.simplify_graph`, remember node lon/lat (`x`/`y` before projection, since `project_graph` does not
  keep them), then `ox.project_graph` (auto UTM), then `ox.convert.to_undirected` (merges reciprocal
  edges, keeps true parallel edges with different geometry), then convert to `core.graph.Graph`.
- **Edge weight.** The length of the edge geometry measured in the projected CRS. Geometry endpoints are
  forced to equal the node coordinates. This makes the straight-line A* heuristic in the same CRS
  admissible and consistent: a straight line is never longer than the polyline.
- **Metrics.**
  - Visited Nodes: number of nodes popped from the priority queue and finalized. Stale heap entries
    are not counted.
  - Explored Edges: number of adjacency entries scanned from finalized nodes.
  - Execution Time: `time.perf_counter_ns()` around the algorithm call only, inside `run_search`.
  - Both algorithms stop when the target is finalized. Heap entries carry an insertion counter for
    deterministic tie-breaking (NFR-07).
- **Active area.** Nodes whose projected coordinates lie inside the visible bounds plus edges whose both
  endpoints are inside (spec 4.3). It is recomputed after a debounced `viewport_changed`. Each
  recomputation creates a new immutable `ActiveArea`, so a running search or experiment keeps its own
  snapshot. The same rule serves Route Search and Experiments.
- **Experiment pairs.** Candidate nodes are the largest connected component of the active subgraph (ties
  go to the component with the smallest node id), sorted by id. A pair is eligible only if its
  straight-line distance is at least `0.25 ×` the diagonal of the candidates' bounding box, so the
  threshold scales with the visible area. The available count is the number of such pairs (counted
  with NumPy, stopping at the largest Point Pairs option). Pairs are drawn with `random.Random(seed)`
  by rejection sampling, skipping close and repeated unordered pairs (FR-31, FR-35).
- **Map clicks.** The first click selects Start and the second selects End. A click when both are set
  starts a new selection: it sets a new Start and clears End and the result. A click selects the nearest
  node of the active area. End equal to Start is rejected with a footer message. A mouse drag is never
  a click. When the area changes, a point outside it is reset and a point inside keeps its role; with
  only one point set, the next click fills the missing one (Start first). Footer notices last until the
  next user action.
- **Locking.**
  - During a route search: Open File, algorithm radios, Find Route, Clear, map pan/zoom, and map
    clicks are disabled.
  - During an experiment series: Open File and Find Route are disabled, so a parallel search does not
    distort timings, and the three settings combo boxes are locked (FR-37).
- **CSV format.** Leading metadata lines `# key: value` (map file, SHA-256, CRS, projected and lon/lat
  bounds, active nodes and edges, Point Pairs, Repeats, Random Seed, planned and executed runs,
  timestamps), followed by one header row and one row per algorithm run.
- **Out of scope.** Converted-map cache, `.pbf` input, chart of time versus active-subgraph size
  (optional in spec 5.6), step-by-step algorithm animation, BFS.

## Before task 01

Commit this plan set together with the spec v1.6 clarifications on `main` (or include them in the
task 01 MR):

```text
docs: clarify spec and add step-by-step implementation plan

- replace the .gitignore template with a minimal Python one
- spec v1.6: drive profile rules, projected edge length, metric
  definitions, point selection, pair eligibility, locking, length
  tolerance, CSV format, target project structure
- decompose docs/spec.md and the design mockups into 13 sequential
  task plans, one per merge request, with a status tracker
```
