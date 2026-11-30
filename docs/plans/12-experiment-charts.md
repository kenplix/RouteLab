# Task 12: Experiment comparison charts

- **Branch:** `feature/experiment-charts`
- **Depends on:** task 11
- **Spec references:** 3.1, 5.1 (FR-02), 5.6, 7.1, 7.3, 7.4, 7.5 (UI-04, UI-12, UI-15, chart colors), 7.6, 7.7 (mean/median
  switch, route length comparison, footer), 4.2, 4.3, 8.1, FR-10–FR-14, FR-27, FR-28, AC-06, AC-08, AC-16, AC-22, AC-33–AC-37

## Goal

Add the charts row under the results table, as in the experiments mockup:

1. execution time comparison with a Median/Mean switch;
2. average visited nodes;
3. route length comparison, as a summary card that can switch to a chart.

All charts use only actual results.

## In scope

- `experiments/charts.py`: pure plotting functions that draw on a Matplotlib `Axes` (no Qt).
- `app/charts_panel.py`: three card widgets with `FigureCanvasQTAgg`, wired into `ExperimentsView`.

Review changes made in the same task (see "Additional changes" below): one window size for both tabs,
a 1 GB map file limit, the total experiment time in the footer, the application name `RouteLab`, and
touchpad navigation (swipe pans, pinch zooms), and Route Search that no longer depends on the viewport
(navigation keeps points and results, points can be anywhere on the map).

## Out of scope

The chart of execution time versus active-subgraph size (optional in 5.6; listed as out of scope in
the overview). Exporting chart images.

## Files

| File                          | Action |
|-------------------------------|--------|
| `experiments/charts.py`       | create |
| `app/charts_panel.py`         | create |
| `app/experiments_view.py`     | modify (replace the charts placeholder) |
| `tests/test_charts.py`        | create |
| `tests/test_charts_panel.py`  | create (headless smoke) |
| `app/main_window.py`          | modify (`WINDOW_SIZE`, application name) |
| `app/branding.py`             | create (macOS menu bar name) |
| `app/experiments_model.py`    | modify (`format_duration`, footer metrics) |
| `core/osm_loader.py`          | modify (`MAX_FILE_SIZE`) |
| `experiments/runner.py`       | modify (`ExperimentResult.duration`) |
| `app/map_view.py`             | modify (touchpad pan and pinch zoom) |
| `app/route_search_model.py`   | modify (whole graph, target point, no area) |
| `app/route_search_view.py`    | modify (clickable point rows, navigation never resets) |
| `app/theme.py`                | modify (active point row style) |
| `docs/spec.md`, `README.md`   | modify |

## Implementation notes

### `experiments/charts.py`

```python
DIJKSTRA_COLOR = "#1a73e8"   # blue
ASTAR_COLOR = "#8b5cf6"      # purple
ALGORITHM_COLORS = {Algorithm.DIJKSTRA: DIJKSTRA_COLOR, Algorithm.ASTAR: ASTAR_COLOR}

def plot_execution_time(ax: Axes, summary: ExperimentSummary, statistic: Literal["median", "mean"]) -> None: ...
def plot_visited_nodes(ax: Axes, summary: ExperimentSummary) -> None: ...
def plot_route_lengths(ax: Axes, summary: ExperimentSummary) -> None: ...
def length_comparison_text(summary: ExperimentSummary) -> tuple[bool, str]: ...
```

- `plot_execution_time`: two bars (Dijkstra, A*) with the median or mean of all runs from
  `AlgorithmSummary`. Value labels on the bars (`"12.6 ms"`), y label "Time (ms)", title set by the
  card rather than the axes.
- `plot_visited_nodes`: two bars with `mean_visited_nodes`, integer value labels, y label
  "Visited Nodes".
- `plot_route_lengths`: per-pair grouped bars (or paired markers) of route length in km for Dijkstra and
  A*, x = Pair #. Highlight inconsistent pairs, if any, with a red outline. For 100 pairs, reduce tick
  density.
- `length_comparison_text`:
  - consistent: `"Both algorithms found routes with the same length for all N pairs (within
    tolerance)."` where N is the actual number of pairs;
  - otherwise: `"Route lengths differ for K of N pairs: #3, #17, …"` (list at most 10).
- Clear the axes first; never plot placeholder data. With `summary is None`, draw nothing and leave the
  empty state to the card.

### `app/charts_panel.py`

- `ChartCard(QFrame)`: title label, optional header control, `FigureCanvasQTAgg(Figure(...,
  layout="constrained"))`. Use a white background matching the theme and small fonts (8–9 pt) so the
  three cards fit in a row.
- `ChartsPanel(QWidget)` with a `QHBoxLayout` of three cards:
  1. **Execution Time** with a small `QComboBox` or two toggle buttons `Median` / `Mean`. The title
     follows the choice ("Median Execution Time" / "Mean Execution Time") (7.7).
  2. **Average Visited Nodes**.
  3. **Route Length Comparison**: a `QStackedWidget` with (a) a summary page (green check or red
     warning icon plus `length_comparison_text`) and (b) a chart page (`plot_route_lengths`). A small
     "Show chart" / "Show summary" toggle button switches pages (7.7: may be a switchable chart).
- `set_summary(summary: ExperimentSummary | None)` redraws everything (`canvas.draw_idle()`). `None`
  shows a muted "No results yet" empty state in each card.
- Import the canvas from `matplotlib.backends.backend_qtagg`, which works with PySide6.

### Wiring

- `ExperimentsView` calls `charts_panel.set_summary(summary)` wherever it updates the results table:
  on completion, on clear because of settings changes or a new map, and on error (cleared).
- Stale results (EX-06) keep their charts; the footer already explains the state.
- Layout: the table takes about 55% of the workspace height, the charts row the rest. Use a vertical
  `QSplitter` or stretch factors.

### Implementation details

- The plot functions accept `summary: ExperimentSummary | None` and draw nothing for `None`.
- Every card reserves a control row under the title (Median/Mean combo, "Show chart" toggle) so the
  three plots stay aligned and fit at the minimum window size (960x640).
- `ChartsPanel.set_summary` ignores the summary it already shows; `ExperimentsView._render` runs often.
- The summary text is a read-only `QPlainTextEdit`: a word-wrapped `QLabel` reports a height for width
  that stole space from the table.

## Additional changes

### Window size (spec 7.1, AC-35)

- `WINDOW_SIZE = (1100, 720)` in `app/main_window.py` is both the initial and the minimum size. It was
  chosen by rendering both tabs with the demo map at several sizes: 960x640 clipped the table headers and
  squeezed the charts, 1100x720 is the smallest size with every header, chart and footer metric in full.
- The results table sizes its columns to their content; only the two node id columns take the spare
  width. Equal-width `Stretch` columns needed about 930 px for the table alone.

### Map file size limit (spec 3.1, FR-02, 8.1, AC-33)

- `MAX_FILE_SIZE = 1024**3` in `core/osm_loader.py`; `validate_osm_file` checks it right after the
  empty-file check, before the XML is opened, and raises `MapLoadError` with the file size and the limit.
  The existing error path keeps the previous map.
- A file of exactly 1 GB is accepted.

### Total experiment time (spec 7.7, AC-34)

- `ExperimentResult.duration` is `finished_at - snapshot.started_at`: the whole series including pair
  generation, not the sum of the measured algorithm times.
- `ExperimentsFooter.metrics` carries `("Total Time", ...)` in EX-04 and EX-06 and is empty otherwise;
  `ExperimentsView` passes it to `Footer.set_metrics`, the same place as the Route Search metrics.
- `format_duration`: `NN ms`, `S.S s`, `M min SS s`, `H h MM min`.

### Application name

- `app/branding.py` sets `CFBundleName` and `CFBundleDisplayName` of the main bundle through the
  Objective-C runtime (`ctypes`, no new dependency) before `QApplication` is created, so the macOS menu bar
  shows `RouteLab` instead of the interpreter or script name. It is a no-op on other platforms.
- The window title and `QApplication.applicationName` use `APP_NAME`.
- Limitation: the Dock label comes from the executable (`python`) and changes only when the application
  is packaged as a bundle.

### Touchpad navigation (spec 7.3, replaces the rule from task 08)

- Two-finger swipe pans in any direction: `MapView._pan(dx, dy)` moves both scroll bars by
  `pixelDelta()`, so the map follows the fingers 1:1, diagonally too. It used to zoom on vertical swipes
  and pan only horizontally.
- Pinch zooms: macOS delivers it as `QNativeGestureEvent` (`ZoomNativeGesture`), handled in
  `viewportEvent` with the factor `1 + value` around the pointer. On Windows and Linux touchpads a
  pinch arrives as `Ctrl`+wheel, which zooms by `ZOOM_STEP ** (angle / 120)`.
- A mouse reports no pixel delta, so it keeps the old behavior: the wheel zooms, Shift+wheel pans by
  `WHEEL_PAN_PX` per notch.
- All of it is ignored while navigation is disabled; panning and zooming restart the debounced
  `viewport_changed` as before.
- Not verifiable without a touchpad: the unit tests send synthetic `QWheelEvent` and
  `QNativeGestureEvent`; check the feel on a real touchpad (pinch sensitivity, inertia).

### Route Search independent of the viewport (spec 4.2, 4.3, 7.3, 7.4, 7.6, FR-10-FR-14, AC-36, AC-37)

The Current Viewport is now only the study area of Experiments. Route Search is about studying routes
and the algorithms, so exploring the map must not destroy what is being studied.

- **Whole graph.** `RouteSearchModel` holds the loaded `Graph` (`reset_for_new_map(graph)`) instead of
  an `ActiveArea`; `start_search` snapshots the whole graph, and `nearest_node` runs on it. `AppState`
  still builds the `ActiveArea` for every viewport change, but only Experiments listens to it.
- **Navigation resets nothing.** `set_area`, `POINTS_LEFT_AREA` and the "points left the visible area"
  rule are gone. A route, the visited nodes, the points and the footer metrics survive panning and
  zooming; a point outside the visible area stays selected. Footer notices still end with the first
  navigation (`dismiss_notice`).
- **Navigation stays on while searching.** Only loading disables it, since the search runs on an
  immutable graph; point selection, Clear, the algorithm and the rows are locked while searching.
- **Placing points precisely on a big map.** The `Start Point` and `End Point` sidebar rows are
  clickable (`PointRow`) and highlight the point that the next map click sets (`PointRole`,
  `RouteSearchModel.target`). After a click the target moves to the missing point, otherwise it stays, so
  repeated clicks refine one point. With both points set a click moves only the target point (it used
  to start a new selection and clear the end point) and clears the old result. Clear selects the start
  point again. The same node for both points is rejected (`POINTS_EQUAL`).
- Not changed: Experiments still reads the area from `AppState`; the experiment lock on Open File and
  Find Route; points reset only on a new map.

### Maps folder and author line

- `data/` is renamed to `maps/` and the demo map `map.osm` to `maps/stanford-small.osm` (`git mv`, so
  the history follows). All references changed: `DEFAULT_MAP_DIR` (the initial folder of the Open File
  dialog), the slow test, `.gitignore` (`maps/cache/`), the README link, the spec project structure and
  demo scenario, and every plan document. Test labels that used `map.osm` as a file name changed too.
- `AttributionLabel` shows `Author: Oleksandr Tolstoi` (`branding.AUTHOR`) on a second line under the
  OpenStreetMap attribution, so it is in the sidebar of both tabs; spec 3.6 and 7.5 and the README
  mention it.

## Tests and verification

```bash
pytest tests/test_charts.py tests/test_charts_panel.py
pytest
python main.py
```

- `test_charts.py` uses a `matplotlib.figure.Figure` (Agg, no Qt) with a synthetic
  `ExperimentSummary`:
  - bar heights equal the summary median or mean values;
  - bar colors are blue and purple;
  - the visited-nodes heights equal `mean_visited_nodes`;
  - the route length chart has one group per pair;
  - `length_comparison_text` covers the consistent and inconsistent cases and uses the actual pair
    count.
- `test_charts_panel.py` (headless):
  - `set_summary(summary)` and `set_summary(None)` do not raise;
  - the Median/Mean switch changes the card title;
  - the length card toggle switches pages.
- `test_map_view.py`: a touchpad swipe pans horizontally, vertically and diagonally by exactly the pixel
  delta without changing the scale; pinch and `Ctrl`+scroll zoom; the mouse wheel zooms and Shift+wheel
  pans; everything is ignored while navigation is disabled.
- `test_route_search_model.py`: points are not limited to an area, the target point rules (refine start
  or end, the missing point is next, the same node is rejected, Clear), a moved point invalidates the
  result, `dismiss_notice`, no point changes while searching. `test_route_search_view.py`: zooming and
  scrolling keep the points, the route, the visited nodes and the footer; a point can be set outside the
  visible area; the row highlight follows the target; navigation stays enabled while searching.
  `test_main_window.py`: a point outside the visible area stays selected and Find Route stays enabled.
- `test_main_window.py`: both tabs show the author line next to the OpenStreetMap attribution.
- `test_osm_loader.py`: a file over the limit is rejected, a file exactly at the limit is accepted.
- `test_experiments_model.py`: the footer has `Total Time` for a completed and a stale series and no
  metrics otherwise; `format_duration` boundaries. `test_experiments_view.py` checks the footer label.
- `test_main_window.py`: the window opens at its minimum size; no table header is clipped and the table
  has no horizontal scrollbar at that size. `test_branding.py`: the name is safe to set.
- Manual: run an experiment on `maps/stanford-small.osm`, then check that the charts match the table, the switch
  works, and the cards fit at the minimum window size.

## Definition of done

- The three comparison views from spec 5.6 (time, visited nodes, route length) are present and built
  from actual results.
- Mean and median time are both reachable via the switch.
- The footer shows the total time of a completed series.
- Files over 1 GB are rejected with a message; the previous map stays.
- The window opens at its minimum size, 1100x720, and nothing is clipped in either tab.
- The menu bar shows `RouteLab` on macOS.
- The demo map lives in `maps/stanford-small.osm`, and the sidebar names the author.
- On a touchpad, swiping pans in all directions and pinching zooms.
- In Route Search, navigating never resets the points, the route or the explored nodes, and points can be
  placed anywhere on the map and refined through the `Start Point` / `End Point` rows.
- The spec, README and this plan describe the above. Tests pass.

## Commit message

```text
feat: add experiment charts and improve Route Search navigation

- add execution time (median/mean), average visited nodes and route length
  comparison charts under the results table
- show the total experiment time in the Experiments footer
- reject map files larger than 1 GB before reading them
- open the window at its minimum size, 1100x720, and size the results
  table columns to their content so no header is clipped
- name the application RouteLab in the macOS menu bar and show the author
  under the OpenStreetMap attribution
- rename data/ to maps/ and map.osm to stanford-small.osm
- navigate the map with a touchpad: two-finger swipe pans in every
  direction, pinch zooms
- keep Route Search points, route and explored nodes while navigating,
  search the whole map, and let the Start/End rows choose the point to
  refine
- update the spec, README and task plan
```

## MR title

`feat: add experiment charts and improve Route Search navigation`

## MR description

```markdown
## Summary
Adds the comparison charts to the Experiments tab, drawn only from actual results, and fixes the
issues found while reviewing the tab: clipped content at the minimum window size, no map size limit,
no total experiment time, and a default application name.

## Changes
- **Charts**
  - `experiments/charts.py`: Qt-free plotting functions on Matplotlib `Axes`; Dijkstra blue, A* purple;
    the length comparison text uses the actual pair count and lists at most 10 differing pairs
  - `app/charts_panel.py`: three cards with `FigureCanvasQTAgg`: execution time with a Median/Mean
    switch, average visited nodes, and route length comparison as a summary that switches to a per-pair
    chart (differing pairs outlined in red); "No results yet" empty state
  - `ExperimentsView`: charts update and clear together with the results table; stale results keep them
- **Total experiment time**: the footer shows `Total Time` for completed and stale results
  (`ExperimentResult.duration`, `format_duration`)
- **Window size**: the initial and the minimum size are both 1100x720 (`WINDOW_SIZE`); the results table
  columns fit their content instead of sharing the width equally
- **Map size limit**: `.osm` files larger than 1 GB are rejected in `validate_osm_file` before any data
  is read; the previous map stays loaded
- **Application name**: `RouteLab` in the window title and, on macOS, in the menu bar
  (`app/branding.py`, no new dependency); the Dock label still shows the interpreter until the app is
  packaged as a bundle
- **Touchpad navigation**: a two-finger swipe pans in any direction (it used to zoom vertically); a pinch
  zooms (`QNativeGestureEvent` on macOS, `Ctrl`+wheel on Windows/Linux); the mouse wheel still zooms
- **Route Search without the viewport**: it searches the whole map; panning and zooming no longer reset
  the points, the route or the explored nodes; points can be set anywhere; the `Start Point` /
  `End Point` rows choose the point to refine, so a far-away point can be placed exactly (spec 4.2,
  7.3, 7.4, 7.6). The Current Viewport remains the study area of Experiments
- **Maps folder and author**: `data/map.osm` is now `maps/stanford-small.osm` (code, tests,
  `.gitignore`, README, spec and plans updated); the sidebar of both tabs names the author under the
  OpenStreetMap attribution
- **Docs**: spec 3.1, 3.6, 4.2, 4.3, 5.1, 7.1, 7.3, 7.4, 7.5, 7.6, 7.7, 8.1 and AC-33-AC-37; README; this plan

## How to test
1. `pytest`
2. `python main.py`: the window opens at 1100x720 and cannot be made smaller
3. Load `maps/stanford-small.osm`, open Experiments, run an experiment: the charts match the table, Median/Mean
   changes the title and the bars, "Show chart" switches the length card, and the footer shows
   `Total Time`
4. Open a `.osm` file larger than 1 GB: an error mentions the limit and the current map stays
5. On macOS the menu bar shows `RouteLab`
6. Route Search: find a route, then zoom in on it and pan: the route, the explored nodes and the
   points stay; zoom out, place the start, move to a far corner, place the end, click the Start Point
   row and refine the start; Find Route searches the whole map
7. On a touchpad: swipe up/down/left/right/diagonally pans the map, pinch and spread zoom out and in

## Spec coverage
3.1, 4.2, 4.3, 5.1 (FR-02), 5.6, 7.1, 7.3, 7.4, 7.5 (UI-04, UI-12, UI-15), 7.6, 7.7, 8.1; FR-07, FR-08, FR-10-FR-14, FR-27, FR-28, AC-06, AC-08, AC-16, AC-22, AC-33-AC-37
```
