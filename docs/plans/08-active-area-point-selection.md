# Task 08: Active area and start/end point selection

- **Branch:** `feature/active-area-point-selection`
- **Depends on:** task 07
- **Spec references:** 4.2, 4.3, 7.3, 7.4, 7.6 (RS-03, RS-04, RS-05, RS-10, Clear rules), UI-04,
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

## Out of scope

Running the search and drawing results (task 09). The algorithm radio buttons stay visual only.

## Files

| File                               | Action |
|------------------------------------|--------|
| `app/route_search_model.py`        | modify |
| `app/route_search_view.py`         | modify |
| `tests/test_route_search_model.py` | modify |

## Implementation notes

### Model additions

```python
class RouteSearchModel:
    start: int | None
    end: int | None
    def set_area(self, area: ActiveArea | None) -> None: ...
    def click_node(self, node: int) -> None: ...
    def clear(self) -> None: ...
    def reset_for_new_map(self) -> None: ...
```

- `set_area(area)`:
  - store the area;
  - drop `start` and/or `end` if `not area.contains_node(...)`; if anything was dropped, set a one-time
    notice "Selected points left the visible area. Select them again." (FR-20);
  - invalidate any search result (prepared for task 09; RS-10).
- `click_node(node)` follows the rules from the overview:
  - no start → start;
  - start and no end → end, unless `node == start`, which shows the notice "End point must differ
    from start point." and keeps the state (FR-20);
  - both set → new start, end cleared.
  Any click invalidates the result.
- `clear()`: removes points, result, and notices; keeps the map, zoom, and algorithm (7.6).
- `reset_for_new_map()`: same as `clear()` plus forgetting the area (3.3).
- Footer:
  - RS-03 "Select start point";
  - RS-04 "Select end point";
  - RS-05 "Ready to find route (<algorithm>)";
  - a notice, when present, replaces the status text with `kind=warning` until the next action.
  Metrics stay `—`.
- `find_enabled` is `True` only in RS-05: a map, both points, and both points in the area (AC-20).
  Nothing is wired to Find Route yet.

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
- Clear button: enabled when there is a map and any point or result exists.

## Tests and verification

```bash
pytest tests/test_route_search_model.py
pytest
python main.py
```

Model tests, using a small `Graph` built in the test and areas built with `build_active_area`:

- Click sequence: start, then end, then a third click starts over.
- End equal to start is rejected with a notice.
- `set_area` with an area excluding the end node drops only the end and sets the notice; excluding both
  drops both.
- `clear()` keeps the area.
- `reset_for_new_map()` forgets everything.
- `find_enabled` is true only with two valid points (AC-20).
- Footer texts for RS-03, RS-04, RS-05, and RS-10.

Manual on `data/map.osm`:

1. Click two nodes; the markers are blue and orange.
2. Zoom in so that one marker leaves the view; it is reset with a notice.
3. Clear keeps the zoom.
4. Load another file; the points are reset.

## Definition of done

- The active area always equals the visible map window and is rebuilt after navigation (FR-10).
- Selection, reset, and Clear behave as specified; Find Route is enabled only in RS-05.
- Tests pass.

## Commit message

```text
feat(ui): select start and end points on the active area

- rebuild the active subgraph from the visible map window after navigation
- pick the nearest active-area node on click; blue start and orange end markers
- reset points that leave the active area and on map replacement
- Clear removes points and results but keeps map, zoom and algorithm
- RS-03, RS-04, RS-05 and RS-10 footer states in RouteSearchModel
```

## MR title

`feat(ui): select start and end points on the active area`

## MR description

```markdown
## Summary
Makes the visible map window the active area of the graph and lets the user pick start and end
nodes on it.

## Changes
- Debounced viewport changes rebuild the active subgraph in `AppState`
- Click → nearest node of the active area; start (blue) and end (orange) markers; third click
  restarts the selection; end equal to start is rejected
- Points outside a new active area are reset with a notice
- Clear button; reset on map replacement
- `RouteSearchModel`: RS-03, RS-04, RS-05, RS-10 states; Find Route enabled only with two valid points

## How to test
1. `pytest`
2. `python main.py`, load `data/map.osm`, select points, zoom or pan a point out of view, press Clear

## Spec coverage
4.2, 4.3, 7.3, 7.4, RS-03–RS-05, RS-10, UI-04, UI-05, FR-10–FR-12, FR-19, FR-20, AC-06, AC-08, AC-20
```
