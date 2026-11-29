# Task 05: Main window shell, theme, and shared state

- **Branch:** `feature/main-window-shell`
- **Depends on:** task 04
- **Spec references:** 3.3, 3.6, 7.1, 7.5 (layout paragraph, UI-01, UI-08, UI-14, UI-15), 7.6 and
  7.7 (footer constant height), FR-21, NFR-03, NFR-08, AC-07

## Goal

Build the visual skeleton shared by both tabs, the light theme, and a single `AppState` that both
tabs read. After this task, both tabs show the final layout with placeholder content.

## In scope

- `app/theme.py`: QSS and color constants.
- `app/widgets.py`: reusable `TabLayout`, `SidebarSection`, `Footer`, `AttributionLabel`.
- `app/state.py`: `AppState(QObject)`.
- `app/route_search_view.py` and `app/experiments_view.py` as layout-only views.
- `MainWindow` owns one `AppState` and passes it to both views.

## Out of scope

Map rendering, loading, algorithms, experiments logic. Buttons exist but are disabled or not
connected.

## Files

| File                          | Action |
|-------------------------------|--------|
| `app/theme.py`                | create |
| `app/widgets.py`              | create |
| `app/state.py`                | create |
| `app/route_search_view.py`    | create |
| `app/experiments_view.py`     | create |
| `app/main_window.py`          | modify |
| `tests/test_main_window.py`   | modify |
| `tests/test_app_state.py`     | create |

## Implementation notes

### Layout (identical in both tabs)

```text
+-------------------------------------------------------------+
| [Route Search] [Experiments]                                 |
+---------------+---------------------------------------------+
| Sidebar       | Workspace                                    |
| fixed width   | (map / results)                              |
| ~240 px       | stretches                                    |
| ...           |                                              |
| attribution   |                                              |
+---------------+---------------------------------------------+
| Footer: full width, fixed height (~56 px)                    |
+-------------------------------------------------------------+
```

- `TabLayout(QWidget)`: `QVBoxLayout` holding (`QHBoxLayout`: sidebar `QFrame` with a fixed width,
  workspace `QFrame` with stretch) plus a `Footer`. Use Qt layouts only, never absolute coordinates.
- `SidebarSection(title)`: bold title `QLabel` and a content `QVBoxLayout`, matching the mockup's
  "Map", "Algorithm", "Map File", "Active Area", and "Experiment Settings" sections.
- `AttributionLabel`: `QLabel("Map data © OpenStreetMap contributors")` with a small muted font, a link
  to <https://www.openstreetmap.org/copyright>, and `setOpenExternalLinks(True)`. It is placed at the
  bottom of each sidebar, so it is visible in both tabs (3.6).
- `Footer(QFrame)`: `setFixedHeight(...)`, `QHBoxLayout` with a status icon `QLabel`, a status text
  `QLabel`, a stretch, and a right-aligned metrics area. API: `set_status(text, kind)` where `kind` is
  one of `info`, `busy`, `success`, `error`, `warning`; `set_metrics(list[tuple[str, str]])`;
  `set_progress(value | None)` with an embedded `QProgressBar`, hidden when `None`. Icons come from
  `QStyle` standard pixmaps or simple drawn circles; no external assets are required.

### Theme (`app/theme.py`)

- Light neutral background, white cards, thin `#d0d5dd`-like borders, 6–8 px radius, blue accent
  (`#1a73e8`-like) for primary buttons and the selected tab, disabled states clearly greyed.
- Color constants used by later tasks: `ROAD`, `NODE_FILL`, `NODE_BORDER`, `VISITED`, `ROUTE`,
  `START`, `END` (gray, white, dark, green, red, blue, orange per spec 7.2).
- `APP_STYLESHEET: str` applied once in `run()` via `app.setStyleSheet`. Use object names
  (`setObjectName("primaryButton")`) for variants instead of inline styles.

### Views (layout only for now)

- `RouteSearchView(state)`:
  - Sidebar "Map": a read-only file name label (`No file`) and an `Open File…` button.
  - Sidebar "Algorithm": `Dijkstra` and `A*` radio buttons in an exclusive `QButtonGroup`
    (Dijkstra checked).
  - Start Point and End Point rows, each with a colored dot and a hint `(click on map)`.
  - `Find Route` (primary, disabled) and `Clear` (disabled) buttons.
  - Workspace: placeholder `QLabel`.
- `ExperimentsView(state)`:
  - Sidebar "Map File" with a read-only name.
  - "Active Area (Current Viewport)" with Nodes and Edges labels showing `—`.
  - "Experiment Settings" with three `QComboBox` placeholders (populated in task 11).
  - `Run Experiment` (primary, disabled) and `Export CSV` (disabled) buttons.
  - Workspace: placeholder "Results" title.
- Both footers show "No map loaded".

### `AppState(QObject)` (`app/state.py`)

```python
class AppState(QObject):
    map_changed = Signal(object)    # MapData | None
    area_changed = Signal(object)   # ActiveArea | None
    busy_changed = Signal()

    map_data: MapData | None
    active_area: ActiveArea | None
    search_running: bool
    experiment_running: bool

    def set_map(self, map_data: MapData | None) -> None: ...
    def set_view_bounds(self, bounds: Bounds | None) -> None: ...   # builds ActiveArea, emits area_changed
    def set_search_running(self, running: bool) -> None: ...
    def set_experiment_running(self, running: bool) -> None: ...
```

- `set_map` replaces the active map, resets `active_area` to `None`, and emits `map_changed` and then
  `area_changed` (3.3: dependent state is reset by listeners).
- `set_view_bounds` calls `core.viewport.build_active_area(map_data.graph, bounds,
  map_data.bounds_to_lonlat(bounds))`. It is the only place that builds the active area (FR-22, AC-07).
- Busy setters emit `busy_changed` only when the value changes.

## Tests and verification

```bash
pytest
python main.py   # both tabs show the final layout, the footer has the same height in both tabs
```

- `test_app_state.py` (uses `qapp`): `set_map` with a `MapData` from `tests/fixtures/grid.osm` emits
  `map_changed` and `area_changed`; `set_view_bounds` produces an area with the expected counts;
  `set_map(None)` clears everything; busy signals fire only on change.
- `test_main_window.py`: both tabs exist; both share the same `AppState` instance; the attribution text
  is present in both tabs (search child `QLabel`s); the footer heights are equal and fixed.

## Definition of done

- Visual structure matches the mockups (sidebar left, workspace right, full-width footer), with the
  same sidebar width, margins, fonts, and footer in both tabs.
- OSM attribution is visible in both tabs.
- Tests pass.

## Commit message

```text
feat(ui): add main window shell, theme and shared app state

- shared tab layout with fixed-width sidebar and constant-height footer
- light theme with blue accent via Qt style sheets
- OSM attribution visible in both tabs
- AppState holds the single active map and active area for both tabs
```

## MR title

`feat(ui): add main window shell, theme and shared app state`

## MR description

```markdown
## Summary
Adds the common UI skeleton for both tabs and the shared application state that keeps
one active map and one active area.

## Changes
- `app/widgets.py`: `TabLayout`, `SidebarSection`, `Footer` (fixed height, status, metrics,
  optional progress bar), `AttributionLabel`
- `app/theme.py`: style sheet and map colors from spec 7.2
- `app/state.py`: `AppState` with `map_changed`, `area_changed`, `busy_changed`; the single place
  that builds the active area
- Layout-only `RouteSearchView` and `ExperimentsView` that match the mockups
- Tests for state and window structure

## How to test
1. `pytest`
2. `python main.py` and switch between tabs: same sidebar width, same footer height, attribution visible

## Spec coverage
3.3, 3.6, 7.1, 7.5 (UI-01, UI-08, UI-14, UI-15), FR-21, NFR-03, AC-07
```
