# Task 09: Route search execution and results

- **Branch:** `feature/route-search-execution`
- **Depends on:** task 08
- **Spec references:** 5.5, 7.5 (UI-03, UI-05, UI-06, UI-08), 7.6 (RS-05–RS-08, RS-10, locking rules),
  FR-13–FR-18, FR-20, NFR-04, NFR-07, AC-09, AC-11, AC-12, AC-13, AC-20, AC-21, AC-23; extra checks in
  section 11 (no route, isolated nodes)

## Goal

Running the selected algorithm on the active area snapshot, drawing the route and the visited nodes,
and showing the single latest run in the footer. Switching the algorithm clears the result without
auto-running.

## In scope

- Algorithm radio buttons (`QButtonGroup`, Dijkstra by default) wired to the model.
- Find Route runs `run_search` in a background task on the current `ActiveArea` snapshot.
- Input locking while searching.
- Rendering visited nodes (green), route (red), and markers on top.
- Footer states RS-06, RS-07, and RS-08 with metrics.
- Result invalidation on algorithm change, viewport change, click, and Clear.

## Out of scope

Comparing algorithms side by side or keeping a history (FR-18 explicitly forbids both). Experiments.

## Files

| File                               | Action |
|------------------------------------|--------|
| `app/route_search_model.py`        | modify |
| `app/route_search_view.py`         | modify |
| `tests/test_route_search_model.py` | modify |
| `tests/test_route_search_view.py`  | create (headless smoke) |

## Implementation notes

### Model additions

```python
class RsState(Enum):
    ..., SEARCHING, ROUTE_FOUND, NO_ROUTE            # RS-06, RS-07, RS-08

class RouteSearchModel:
    algorithm: Algorithm                # read-only property, default Algorithm.DIJKSTRA
    result: SearchResult | None         # read-only property
    searching: bool                     # read-only property
    busy: bool                          # loading or searching: radios, map navigation, Clear locked
    def set_algorithm(self, algorithm: Algorithm) -> None: ...   # clears result, never runs (AC-13)
    def set_experiment_running(self, running: bool) -> None: ... # locks Open File and Find Route
    def start_search(self) -> tuple[ActiveArea, int, int, Algorithm]: ...   # snapshot for the worker
    def search_succeeded(self, result: SearchResult) -> None: ...
    def search_failed(self, message: str) -> None: ...
```

- The experiment lock lives in the model (`set_experiment_running`), so `open_enabled` and
  `find_enabled` cover every locking rule and are tested without Qt; the view only forwards
  `AppState.busy_changed`.
- `set_area`, `click_node` (inside the area), `clear`, and a real `set_algorithm` change clear the
  result and the notice; `start_search` clears the previous result (RS-06 shows only the points).
- A search error uses the notice mechanism from task 08 (`kind=error`, metrics `—`).

- `start_search` is allowed only when `find_enabled`. It sets `searching` and returns the immutable
  snapshot (area, start, end, algorithm).
- `search_succeeded` ignores stale results whose `(start, end, algorithm)` no longer match. This should
  not happen thanks to locking, but it is cheap safety.
- Footer:

| State                 | Status text                       | Kind    | Metrics                                                              |
|-----------------------|-----------------------------------|---------|----------------------------------------------------------------------|
| RS-06 Searching       | `Searching (<algorithm>)…`        | busy    | all `—` except Algorithm                                             |
| RS-07 Route found     | `Route found`                     | success | Algorithm, Route Length, Visited Nodes, Explored Edges, Execution Time |
| RS-08 No route found  | `No route found`                  | error   | Route Length `—`, other metrics actual                               |
| search error          | `Search failed: <message>`        | error   | `—`                                                                  |

- Formatting helpers (pure, tested):
  - length: `"850 m"` below 1000 m, otherwise `"1.42 km"`;
  - time: `elapsed_ns / 1e6` as `"2.41 ms"` (2 decimals);
  - counts with thousands separators.
- `find_enabled` after a result: true again while both points are still valid (RS-07 and RS-08: Find
  Route enabled). Re-running with another algorithm replaces the result (FR-18).

### View wiring

- Radio `toggled` → `model.set_algorithm(...)` → `map_view.clear_search()` and re-render (RS-10, no
  auto-run).
- Find Route:
  1. take the snapshot from the model;
  2. `state.set_search_running(True)`;
  3. lock inputs: Open File, radios, Find Route, Clear, and `map_view.set_navigation_enabled(False)`;
  4. `start_task(lambda report: run_search(area.graph, start, end, algorithm))`.
- On success:
  - `map_view.show_search(visited_xy, route_edges)`, where the visited nodes are
    `result.visited`, the route edges come from `result.path_edges` resolved through
    `area.graph.edge(...)`, and the markers stay on top;
  - unlock;
  - `state.set_search_running(False)`.
- On failure: footer error, unlock.
- Any result invalidation in the model (`set_area`, `click_node`, `clear`, `set_algorithm`) calls
  `map_view.clear_search()` in the render step.
- While `state.experiment_running` is true, Find Route and Open File are disabled so timings of the
  experiment series are not disturbed (overview, "Locking"). `busy_changed` →
  `model.set_experiment_running(state.experiment_running)` → re-render. Panning and zooming stay
  available.
- The result is drawn from `model.area.graph`: any area change clears the result, so the current area
  is always the searched snapshot.
- The footer height must not change between states (already guaranteed by `Footer`).

## Tests and verification

```bash
pytest
python main.py
```

- Model tests:
  - `set_algorithm` clears the result and keeps the points (AC-13);
  - `start_search` is rejected without two points (AC-20);
  - success leads to RS-07 with all four metrics plus the algorithm;
  - a result with `found=False` leads to RS-08 with `—` length and real visited and explored counts
    (AC-21);
  - `set_area` after a result clears it and keeps the in-area points (RS-10);
  - formatting helpers.
- `test_route_search_view.py` (headless):
  - load `tests/fixtures/grid.osm` synchronously into the view (call the success slot directly with
    `load_map(...)`);
  - simulate two `map_clicked` signals at node coordinates;
  - trigger Find Route and wait for completion with an event loop and timeout;
  - assert the footer shows "Route found";
  - switch the radio to A* and assert the footer metrics reset to `—`;
  - inputs are locked while searching; Dijkstra and A* give the same length; Clear removes the result;
    a running experiment disables Find Route and Open File but not map navigation.
- More model tests: stale results are ignored, search errors, re-running with another algorithm
  replaces the result, the experiment lock.
- Manual on `maps/stanford-small.osm`:
  1. Dijkstra then A* on the same pair (the route is identical and A* usually visits fewer nodes);
  2. pick two points in disconnected parts (zoom so that the area splits) and check RS-08;
  3. verify that the footer never changes height.

## Definition of done

- RS-05 to RS-08 and RS-10 match spec 7.6; no automatic run on algorithm change.
- The search runs on an immutable snapshot with inputs locked; the UI stays responsive.
- The route is red, visited nodes green, markers above the route.
- Tests pass.

## Commit message

```text
feat(ui): run route search and visualize results

- Dijkstra/A* radio buttons; switching clears the result without auto-run
- background search on an immutable active-area snapshot with input locking
- draw visited nodes in green and the route in red under endpoint markers
- footer shows the latest run: status, algorithm, length, visited nodes,
  explored edges and execution time
- handle no-route results and search errors
- disable Find Route and Open File while an experiment series runs
```

## MR title

`feat(ui): run route search and visualize results`

## MR description

```markdown
## Summary
Completes the Route Search tab: the selected algorithm runs on the current active area, and the
route, visited nodes and metrics of the latest run are shown.

## Changes
- Algorithm radio group (Dijkstra default); switching clears the previous result, no auto-run
- Find Route runs `run_search` in a background thread on an immutable `ActiveArea` snapshot;
  map navigation, clicks, Open File, radios and Clear are locked meanwhile
- Visualization: green visited nodes, red route (uses exact parallel edges), markers on top
- Footer: RS-06 Searching, RS-07 Route found (all metrics), RS-08 No route found (length `—`,
  actual visited and explored counts), search errors
- Find Route and Open File disabled while an experiment series is running (lock rules live in the
  pure `RouteSearchModel` and are unit-tested)

## How to test
1. `pytest`
2. `python main.py`, load `maps/stanford-small.osm`, select two points, run Dijkstra, switch to A*, run again
3. Zoom so the area splits into components, pick points in different parts → "No route found"

## Spec coverage
5.5, UI-03, UI-05, UI-06, UI-08, RS-05–RS-08, RS-10, FR-13–FR-18, FR-20, AC-09, AC-11–AC-13,
AC-20, AC-21, AC-23
```
