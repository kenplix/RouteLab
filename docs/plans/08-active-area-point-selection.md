# Task 08: Active area and start/end point selection

- **Branch:** `feature/active-area-point-selection`
- **Depends on:** task 07
- **Spec references:** 4.2, 4.3, 7.3, 7.4, 7.6 (RS-02, RS-03, RS-04, RS-05, RS-09, RS-10, Clear rules), UI-04,
  UI-05, FR-10, FR-11, FR-12, FR-19, FR-20, AC-06, AC-08, AC-20, AC-23; extra check in section 11
  (viewport change after selecting points)

## Goal

The visible map area continuously defines the active subgraph. The user picks start and end nodes by
clicking on the map, sees colored markers, and can clear the selection. Points that leave the active
area are reset.

## In scope

- Connect `MapView.viewport_changed` to `AppState.set_view_bounds`.
- Extend `RouteSearchModel` with points, active area, and the RS-03, RS-04, RS-05, and RS-10 states.
- Click handling: nearest node of the active area becomes Start or End.
- Markers on the map, sidebar Start and End rows, Clear button.
- Reset of points when a new map is loaded (3.3).
- RS-02 polish: on the first load, the open-file prompt of the empty page is hidden under the loading
  card.
- Touchpad navigation: a horizontal two-finger swipe (or Shift+wheel) pans the map left and right;
  vertical scrolling keeps zooming (7.3).
- Spec 1.7 and the overview: the clarified selection, reset, and notice rules below.

## Out of scope

Running the search and drawing results (task 09). The algorithm radio buttons stay visual only.

## Files

| File                               | Action |
|------------------------------------|--------|
| `app/route_search_model.py`        | modify |
| `app/route_search_view.py`         | modify |
| `tests/test_route_search_model.py` | modify |
| `tests/test_main_window.py`        | modify |
| `app/map_view.py`                  | modify (horizontal scroll pans) |
| `tests/test_map_view.py`           | modify |
| `docs/spec.md`                     | modify (version 1.7: 7.3, 7.4, 7.6, RS-02, RS-09) |
| `docs/plans/00-overview.md`        | modify ("Map clicks") |
| `README.md`                        | modify (map navigation and point selection) |

## Implementation notes

### Model additions

```python
class RsState(Enum):
    NO_MAP, LOADING, MAP_READY, START_SELECTED, READY   # RS-01, RS-02, RS-03, RS-04, RS-05

class RouteSearchModel:
    algorithm: Algorithm               # read-only here, Algorithm.DIJKSTRA; set_algorithm in task 09
    area: ActiveArea | None            # read-only properties
    start: int | None
    end: int | None
    def set_area(self, area: ActiveArea | None) -> None: ...
    def click_node(self, node: int) -> None: ...
    def clear(self) -> None: ...
    def reset_for_new_map(self) -> None: ...
```

- `set_area(area)`:
  - store the area;
  - drop `start` and/or `end` if `not area.contains_node(...)`; a point that stays inside keeps its
    role (dropping only the start keeps the end, it is not promoted to start);
  - if anything was dropped, set the notice "Selected points left the visible area. Select them
    again." (FR-20).
- `click_node(node)` follows spec 7.4 (nodes outside the area are ignored):
  - both points set → new start, end cleared;
  - `node` equal to the selected point → notice "End point must differ from start point.", state kept;
  - otherwise the missing point is filled, start first. This covers the normal start → end sequence
    and the case where only the end survived an area change.
- `clear()`: removes points and notices; keeps the map, area, zoom, and algorithm (7.6).
- `reset_for_new_map()`: same as `clear()` plus forgetting the area (3.3).
- The search result and its invalidation in `set_area`, `click_node`, and `clear` are added in task 09.
- Notices: one optional `(text, kind)` pair shown instead of the status text until the next user action:
  `set_area` (navigation), `click_node`, `clear`, or `start_loading`. Selection notices use
  `kind=warning`. The RS-09 load error from task 07 becomes the same kind of notice with
  `kind=error`, so it no longer stays in the footer after the user continues working.
- Footer:
  - RS-03 "Select start point" (also when only the end is set);
  - RS-04 "Select end point";
  - RS-05 "Ready to find route (<algorithm>)".
  Metrics stay `—`.
- `find_enabled` is `True` only in RS-05: a map, both points, and both points in the area (AC-20).
  Nothing is wired to Find Route yet.
- `clear_enabled`: a map is loaded, nothing is loading, and at least one point is set.

### View wiring

- `map_view.viewport_changed` → `state.set_view_bounds(bounds)`.
- `state.area_changed` → `model.set_area(area)`, then re-render. This keeps the "active area" visible to
  the user: it is exactly the visible map window (7.3).
- `map_view.map_clicked(x, y)` → `node = area.graph.nearest_node(x, y)` → `model.click_node(node)`
  (ignore clicks when there is no area or the area is empty) (7.4, AC-08).
- `state.map_changed` → `model.reset_for_new_map()`.
- Render function (single place, used after every model change):
  - map markers via `map_view.set_markers(xy(start), xy(end))`;
  - sidebar rows: blue and orange dots; hint "(click on map)" when unset, "(selected)" when set, and a
    tooltip with the OSM node id;
  - button enabled states;
  - footer content.
- Clear button: enabled when there is a map and any point exists (results are added in task 09).
- Empty page: the folder icon and texts live in one prompt widget that is hidden while loading, so on
  the first load only the dashed frame and the loading card are visible (RS-02).

### Touchpad panning (`MapView.wheelEvent`)

- Each wheel event goes to its dominant axis, so slight vertical jitter during a horizontal swipe does
  not zoom.
- Vertical: zoom under the cursor, as before.
- Horizontal: move the horizontal scroll bar by `pixelDelta().x()` when the device reports pixels
  (touchpads, so the map follows the fingers 1:1); otherwise by `WHEEL_PAN_PX` (40) per wheel notch of
  120 angle units (mouse Shift+wheel). Qt's default scroll handling is not used because it ignores pixel
  deltas and scrolls by lines.
- The scroll bar change restarts the debounced `viewport_changed`, so the active area follows panning.
- Ignored while navigation is disabled.

## Tests and verification

```bash
pytest tests/test_route_search_model.py
pytest
python main.py
```

Model tests, using a small `Graph` built in the test and areas built with `build_active_area`:

- Click sequence: start, then end, then a third click starts over.
- End equal to start is rejected with a notice; the next valid click clears it.
- Clicks outside the area are ignored.
- `set_area` with an area excluding the end node drops only the end and sets the notice; excluding both
  drops both; the next area change without drops clears the notice.
- Dropping only the start keeps the end; the next click fills the start.
- `clear()` keeps the area and the map.
- `reset_for_new_map()` forgets everything.
- `find_enabled` is true only with two valid points (AC-20); Find, Clear, and Open are disabled while
  loading.
- Footer texts for RS-03, RS-04, RS-05, and RS-10; metrics stay `—`.

Window tests (`test_main_window.py`, clicks sent through `MapView.map_clicked`):

- selecting two points shows both markers, the sidebar hints, and enables Find Route;
- zooming until the end leaves the view resets it with the notice;
- Clear keeps the map and the zoom;
- loading another map resets the points;
- the open-file prompt is hidden during loading and visible again after a failed first load.

Map view tests (`test_map_view.py`, synthetic `QWheelEvent`s):

- vertical scrolling zooms by `ZOOM_STEP`;
- horizontal trackpad scrolling pans by exactly `pixelDelta` pixels and ignores vertical jitter; a mouse
  notch pans by `WHEEL_PAN_PX`; the scale and the vertical extent do not change; `viewport_changed`
  fires once;
- scrolling is ignored while navigation is disabled.

Manual on `maps/stanford-small.osm`:

1. The first load shows only the loading card, without the "No map loaded" text behind it.
2. Swipe horizontally with two fingers: the map moves left and right without zooming; a vertical
   swipe zooms.
3. Click two nodes; the markers are blue and orange.
4. Zoom or swipe so that one marker leaves the view; it is reset with a notice.
5. Clear keeps the zoom.
6. Load another file; the points are reset.

## Definition of done

- The active area always equals the visible map window and is rebuilt after navigation (FR-10).
- Selection, reset, and Clear behave as specified; Find Route is enabled only in RS-05.
- Tests pass.

## Commit message

```text
feat(ui): select start and end points on the active area

- rebuild the active subgraph from the visible map window after navigation
- pick the nearest active-area node on click; blue start and orange end markers
- reset points that leave the active area, keeping the remaining point's role
- fill the missing point on the next click; reject the same node for both points
- Clear removes points but keeps map, zoom and algorithm; reset points on map replacement
- RS-03, RS-04, RS-05 and RS-10 footer states; notices last until the next user action
- hide the empty-page prompt under the loading card on the first load
- pan the map horizontally with a two-finger touchpad swipe or Shift+wheel
- docs: spec 1.7 clarifies navigation, point selection, reset and footer notice rules
```

## MR title

`feat(ui): select start and end points on the active area`

## MR description

```markdown
## Summary
Makes the visible map window the active area of the graph and lets the user pick start and end
nodes on it. Points that leave the visible area are reset; Clear and map replacement reset the
selection.

## Changes
- **Active area:** debounced viewport changes rebuild the active subgraph in `AppState`, so it always
  equals the visible map window
- **Selection:** a click picks the nearest node of the active area; start (blue) and end (orange)
  markers; the sidebar rows show `(selected)` with the OSM node id as a tooltip
- **Rules (spec 7.4):** a third click restarts the selection; the same node cannot be both points;
  if only one point is set, the next click fills the missing one, start first
- **Reset (RS-10):** points outside a new area are dropped with a footer notice; a point that stays
  inside keeps its role
- **Clear:** removes points, keeps the map, zoom and algorithm; a new map resets everything
- **Footer:** RS-03 "Select start point", RS-04 "Select end point", RS-05 "Ready to find route
  (Dijkstra)"; selection notices and load errors are shown until the next user action
- **Loading (RS-02):** on the first load the "No map loaded" prompt is hidden under the loading card
- **Touchpad:** a horizontal two-finger swipe pans the map left and right (1:1 with the fingers),
  Shift+wheel does the same on a mouse; vertical scrolling still zooms
- **Docs:** spec 1.7 (7.3, 7.4, 7.6, RS-02, RS-09), the overview, and the README describe these rules

Find Route becomes enabled with two valid points (AC-20) but is not wired yet; that is task 09.

## How to test
1. `pytest`
2. `python main.py` → Open File → `maps/stanford-small.osm`: only the loading card is visible during the first load
3. Swipe horizontally with two fingers → the map pans left and right; swipe vertically → it zooms
4. Click two nodes → blue and orange markers, footer "Ready to find route (Dijkstra)"
5. Zoom or swipe until one marker leaves the view → it is reset with a notice, the other point stays
6. Press Clear → points removed, zoom unchanged
7. Open `tests/fixtures/grid.osm` → the points are reset

## Spec coverage
4.2, 4.3, 7.3, 7.4, RS-02–RS-05, RS-09, RS-10, UI-04, UI-05, UI-07, FR-07, FR-08, FR-10–FR-12, FR-19,
FR-20, AC-05, AC-06, AC-08, AC-20, AC-23
```
