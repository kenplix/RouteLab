# Task Status

Progress tracker for the tasks in [00-overview.md](00-overview.md).

| #  | Task                                                                         | Branch                                | Status      | MR | Notes |
|----|------------------------------------------------------------------------------|---------------------------------------|-------------|----|-------|
| 01 | [Project scaffold](01-project-scaffold.md)                                   | `chore/project-scaffold`              | Done        | [#1](https://github.com/kenplix/RouteLab/pull/1) |       |
| 02 | [Graph model](02-graph-model.md)                                             | `feature/graph-model`                 | Done        | [#2](https://github.com/kenplix/RouteLab/pull/2) |       |
| 03 | [Shortest-path algorithms](03-shortest-path-algorithms.md)                   | `feature/shortest-path-algorithms`    | Done        | [#3](https://github.com/kenplix/RouteLab/pull/3) | `run_search` lives in `core/algorithms/search.py` (avoids a circular import with `common.py`) |
| 04 | [OSM loading](04-osm-loading.md)                                             | `feature/osm-loading`                 | Done        | [#4](https://github.com/kenplix/RouteLab/pull/4) | Edge geometry is oriented by the `from` attribute that `ox.convert.to_undirected` sets, not by the nearest endpoint |
| 05 | [Main window shell](05-main-window-shell.md)                                 | `feature/main-window-shell`           | Done        | [#5](https://github.com/kenplix/RouteLab/pull/5) | `theme.apply_theme(app)` forces the Fusion style and a light color scheme, so OS dark mode does not break the light theme |
| 06 | [Map view](06-map-view.md)                                                   | `feature/map-view`                    | Done        | [#6](https://github.com/kenplix/RouteLab/pull/6) | `NodeLayer` draws all points with one `drawPoints` call and a round cosmetic pen (no manual device mapping); pen widths are scaled by the device pixel ratio; roads use a 1 device-pixel hairline (wider antialiased pens repaint ~30x slower) |
| 07 | [Map loading UI](07-map-loading-ui.md)                                       | `feature/map-loading-ui`              | Done        | [#7](https://github.com/kenplix/RouteLab/pull/7) | `start_task(fn, on_success, on_error, on_progress)` has no `parent`: a relay `QObject` in the caller's thread delivers callbacks (PySide runs plain lambdas in the emitting thread) and keeps tasks alive; `wait_for_tasks()` is called on close. `RouteSearchModel.start_loading()` takes no file name. The `python -m app.map_view` hook is removed |
| 08 | [Active area and point selection](08-active-area-point-selection.md)         | `feature/active-area-point-selection` | Done        | [#8](https://github.com/kenplix/RouteLab/pull/8) | Selection, reset, and notice rules clarified in spec 1.7 and the plan; the first load hides the empty-page prompt under the loading card; a horizontal touchpad swipe pans the map |
| 09 | [Route search execution](09-route-search-execution.md)                       | `feature/route-search-execution`      | Done        | [#9](https://github.com/kenplix/RouteLab/pull/9) | The experiment lock is part of `RouteSearchModel` (`set_experiment_running`), see the plan |
| 10 | [Experiment engine](10-experiment-engine.md)                                 | `feature/experiment-engine`           | Done        | [#10](https://github.com/kenplix/RouteLab/pull/10) | CSV value format added to spec 1.8 (5.7); implementation details listed in the plan |
| 11 | [Experiments tab](11-experiments-tab.md)                                     | `feature/experiments-tab`             | Done        | [#11](https://github.com/kenplix/RouteLab/pull/11) | Derived stale flag, progress shown once in the footer, flat tinted table headers; minimum pair distance (spec 1.9); line under the tabs and shared "Map File" title; see the plan |
| 12 | [Experiment charts](12-experiment-charts.md)                                 | `feature/experiment-charts`           | Done        |    | Median/Mean is a combo box that also sets the title; the length card has a "Show chart" / "Show summary" toggle; `ChartsPanel.set_summary` skips an unchanged summary, so the toggle state survives re-renders; the summary text is a read-only `QPlainTextEdit` (a wrapped `QLabel` inflated the charts row); `status_pixmap` is public; also in this MR: window size 1100x720 (initial = minimum), 1 GB map file limit, `Total Time` in the Experiments footer, application name `RouteLab` with the author line under the OSM attribution, `data/map.osm` renamed to `maps/stanford-small.osm`, touchpad navigation: swipe pans in all directions, pinch zooms; Route Search searches the whole map and navigation no longer resets points or results, the Start/End rows choose the point to refine (spec 3.1, 4.2, 7.1, 7.3, 7.4, 7.6, 7.7, 8.1) |
| 13 | [QA and docs](13-qa-and-docs.md)                                             | `chore/qa-and-docs`                   | Not started |    |       |

## Statuses

| Status      | Meaning                                                    | Set by          |
|-------------|------------------------------------------------------------|-----------------|
| Not started | Work has not begun                                         | initial value   |
| In progress | A branch exists and work is ongoing                        | developer       |
| In review   | The MR is open                                             | developer       |
| Blocked     | Cannot proceed; the reason goes in Notes                   | developer       |
| Done        | The MR is merged into `main`                               | agent, in the task's own MR |

## Update rules

- The agent implementing a task sets its own row to `Done` as part of the task's changes, so the status
  becomes true exactly when the MR is merged. It also records notable deviations from the plan in Notes.
- The developer fills in the MR link and may set intermediate statuses (`In progress`, `In review`,
  `Blocked`) on `main` as needed.
- Do not edit rows of other tasks, except to add a short note about a dependency.
