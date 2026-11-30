# Task 07: Map loading UI

- **Branch:** `feature/map-loading-ui`
- **Depends on:** task 06
- **Spec references:** 3.2, 3.3, 7.6 (RS-01, RS-02, RS-03, RS-09), 7.8, UI-02, UI-09, FR-01–FR-06,
  FR-09, NFR-04, NFR-05, AC-02, AC-03, AC-04, AC-18

## Goal

The user opens an `.osm` file from the Route Search tab. The file loads in a background thread with a
visible loading state, the map appears and is fitted, and errors are reported without crashing. Loading
another file replaces the active map for both tabs.

## In scope

- `app/workers.py`: a generic background task built on `QObject` and `QThread`.
- `app/route_search_model.py`: a pure Route Search state model, limited to the map-loading part in
  this task (extended in tasks 08 and 09).
- Wire `Open File…`, `MapView`, the workspace `QStackedWidget`, and the footer in `RouteSearchView`.
- Experiments sidebar: show the loaded file name (the full behavior comes in task 11).
- Remove the temporary `python -m app.map_view` hook from task 06, or keep it as a tiny `__main__`
  block.

## Out of scope

Point selection, active area, search (tasks 08 and 09). Experiments logic (tasks 10–12).

## Files

| File                              | Action |
|-----------------------------------|--------|
| `app/workers.py`                  | create |
| `app/route_search_model.py`       | create |
| `app/route_search_view.py`        | modify |
| `app/experiments_view.py`         | modify (file name label follows `map_changed`) |
| `app/main_window.py`              | modify (stop running workers on close) |
| `tests/test_workers.py`           | create |
| `tests/test_route_search_model.py`| create |
| `README.md`                       | modify: "Open File → maps/stanford-small.osm" usage |

## Implementation notes

### `app/workers.py`

```python
class BackgroundTask(QObject):
    progress = Signal(object)        # payload defined by the caller (stage text, (done, total), ...)
    succeeded = Signal(object)
    failed = Signal(str)
    finished = Signal()

    def __init__(self, fn: Callable[[Callable[[object], None]], object]) -> None: ...
    # fn receives a `report(payload)` callback that emits `progress`

def start_task(parent: QObject, fn, on_success, on_error, on_progress=None) -> tuple[QThread, BackgroundTask]: ...
```

- Move the task to a new `QThread`; `thread.started` → `task.run`; `finished` → `thread.quit`,
  `deleteLater` for both objects.
- `run` catches every exception. `MapLoadError` messages are passed as-is; other exceptions become
  "Unexpected error: <type>: <message>" (NFR-05).
- Signals are delivered to the main thread through queued connections. The GUI is touched only in
  slots on the main thread (7.8).
- Keep a reference to running threads in the owner so they are not garbage collected.
  `MainWindow.closeEvent` asks running threads to quit and waits briefly.

### `RouteSearchModel` (pure Python, no Qt)

Holds the source of truth for what the Route Search tab displays:

```python
class RsState(Enum):
    NO_MAP, LOADING, MAP_READY, ...   # extended in tasks 08 and 09

@dataclass(frozen=True)
class FooterContent:
    status: str
    kind: str                           # info | busy | success | error | warning
    metrics: tuple[tuple[str, str], ...]

class RouteSearchModel:
    def start_loading(self, file_name: str) -> None: ...
    def load_succeeded(self, file_name: str) -> None: ...
    def load_failed(self, message: str) -> None: ...
    @property
    def state(self) -> RsState: ...
    @property
    def footer(self) -> FooterContent: ...
    @property
    def find_enabled(self) -> bool: ...
    @property
    def open_enabled(self) -> bool: ...
```

- RS-01 No map: footer "No map loaded", `kind=info`, metrics placeholders shown as `—`.
- RS-02 Loading: footer "Loading map…", `kind=busy`, metrics `—`.
- RS-03 Map ready: footer "Select start point" (spec 7.6 wins over the mockup text).
- RS-09 Load error: footer "Failed to load map: <message>", `kind=error`. The state falls back to
  the previous map if one was loaded, otherwise to no map.
- Metric placeholders: Algorithm, Route Length, Visited Nodes, Explored Edges, Execution Time are always
  present with `—`, so the footer layout and height never change (7.6).

### `RouteSearchView` wiring

- `Open File…` → `QFileDialog.getOpenFileName(self, "Open OpenStreetMap file", start_dir,
  "OpenStreetMap XML (*.osm)")`. The start directory is the last used directory, or `maps/` if it
  exists.
- Start loading: model `start_loading` and render; `start_task(load_map(path, on_stage=report))`.
- Workspace `QStackedWidget` pages:
  1. Empty state: dashed border frame, folder icon, "No map loaded", "Open an .osm file to get
     started" (RS-01 mockup).
  2. `MapView`.
  The loading indicator is an overlay card centered on top of the workspace, so the previous map stays
  visible behind it when replacing a file (RS-02 mockup). It shows a title "Loading map…", the current
  stage text from `on_stage`, and an **indeterminate** `QProgressBar` (`setRange(0, 0)`); do not invent
  percentages.
- While loading, disable Open File, Find Route, and Clear.
- Success:
  - `state.set_map(map_data)`;
  - `map_view.set_graph(map_data.graph)` (auto-fit, FR-09);
  - switch to the map page;
  - set the file name label;
  - `state.set_view_bounds(map_view.visible_bounds())`.
- Failure: `QMessageBox.warning` with the message and the footer error state. Keep the previous map, if
  any, untouched (RS-09). `AppState` is not changed on failure.
- Replacing a map (3.3): `AppState.set_map` triggers resets in listeners. The Route Search model clears
  points and results in task 08; the Experiments tab clears results in task 11.

## Tests and verification

```bash
pytest
python main.py   # Open File → maps/stanford-small.osm: loading overlay, then fitted map; try a corrupt file
```

- `test_route_search_model.py`: the transitions NO_MAP → LOADING → MAP_READY; LOADING → error with no
  previous map → NO_MAP plus an error footer; MAP_READY → LOADING → error → MAP_READY (previous map kept);
  footer metric keys are identical in all states; `find_enabled` is always `False` in this task.
- `test_workers.py` (with `qapp`): a task that returns a value emits `succeeded`; a task that raises
  emits `failed` with the message; progress payloads arrive in order. Use `QEventLoop` and a timeout to
  wait.
- Manual: load `maps/stanford-small.osm`, then `tests/fixtures/corrupt.osm` (error dialog, previous map stays), then
  `tests/fixtures/grid.osm` (map replaced). The UI never freezes during loading.

## Definition of done

- RS-01, RS-02, RS-03, and RS-09 behave as specified; loading runs off the GUI thread.
- Invalid files show a clear message and never crash the app.
- The Experiments tab shows the same file name after loading (shared map).
- Tests pass.

## Commit message

```text
feat(ui): load OSM maps in the background from Route Search

- Open File dialog filtered to *.osm
- generic QThread background task with progress, success and error signals
- loading overlay with indeterminate progress and stage text
- RouteSearchModel for RS-01, RS-02, RS-03 and RS-09 footer states
- keep the previous map on load errors; replace shared map on success
```

## MR title

`feat(ui): load OSM maps in the background from Route Search`

## MR description

```markdown
## Summary
Connects the map-loading pipeline to the UI: the user picks an `.osm` file, it is processed in a
background thread, and the fitted road network appears. Errors are reported clearly.

## Changes
- `app/workers.py`: reusable `QObject` + `QThread` task with progress, success and error signals
- `app/route_search_model.py`: pure state model for the RS-01, RS-02, RS-03 and RS-09 footer states
- Route Search: Open File dialog (`*.osm`), empty state page, loading overlay with an indeterminate
  progress bar and stage text, map page with auto-fit
- Load errors: message box and footer error; a previously loaded map is kept
- The shared `AppState` gets the new map; the Experiments tab shows the file name
- README: how to open the demo map

## How to test
1. `pytest`
2. `python main.py` → Open File → `maps/stanford-small.osm`
3. Open `tests/fixtures/corrupt.osm` → error, previous map stays
4. Open `tests/fixtures/grid.osm` → map replaced

## Spec coverage
3.2, 3.3, RS-01, RS-02, RS-03, RS-09, UI-02, UI-09, FR-01–FR-06, FR-09, NFR-04, NFR-05,
AC-02–AC-04, AC-18
```
