# Task 06: Map view (rendering and navigation)

- **Branch:** `feature/map-view`
- **Depends on:** task 05
- **Spec references:** 3.5, 7.2, 7.3, 7.5 (UI-06, UI-07, graph colors paragraph), FR-04, FR-07–FR-10,
  NFR-04, AC-04, AC-05

## Goal

A reusable `MapView` widget that draws the road network of a `Graph`, supports pan, zoom, and fit,
reports the visible projected bounds, and exposes overlay layers for markers, visited nodes, and the
route. The view holds no route-search logic.

## In scope

- `app/map_view.py`: `MapView(QGraphicsView)` and its scene and overlay items.
- Zoom `+`, `−`, and Fit Map tool buttons floating at the top right of the view (as in the mockups).
- A debounced `viewport_changed(Bounds)` signal.
- A `map_clicked(x, y)` signal in projected coordinates (a click without a drag).
- A temporary developer hook so the view can be seen before task 07: `python -m app.map_view
  maps/stanford-small.osm` opens a window with the map. Remove it in task 07 or keep it as a tiny `__main__`
  block.

## Out of scope

File dialog and loading UI (task 07), node selection logic (task 08), search (task 09).

## Files

| File                    | Action |
|-------------------------|--------|
| `app/map_view.py`       | create |
| `tests/test_map_view.py`| create |

## Implementation notes

### Coordinates

- Scene coordinates are `(x, -y)` of projected meters, so north is up. Keep the conversion in two helpers
  (`to_scene`, `from_scene`) and nowhere else.
- `visible_bounds() -> Bounds`: `mapToScene(viewport().rect()).boundingRect()` converted back to
  projected coordinates.

### Rendering (performance matters on `maps/stanford-small.osm`)

- Roads: a single `QGraphicsPathItem` whose `QPainterPath` contains every edge polyline. Use a gray
  **cosmetic** pen (about 1.2 px) so the width does not scale with zoom. Z value 0.
- Nodes: white fill and dark border, about 6 px diameter on screen. Implement a single custom
  `QGraphicsItem` (`NodeLayer`) that paints all points in device space. In `paint()`, map each scene
  point through `painter.worldTransform()`, then reset the transform and draw fixed-size circles; cull
  to the exposed rect. One item avoids thousands of `QGraphicsEllipseItem`s. Z value 1.
- Reuse `NodeLayer` with different colors for visited nodes (green, Z 2) and endpoint markers (start
  blue and end orange, slightly larger, Z 4).
- Route: a `QGraphicsPathItem` built from the geometry of the given edge ids, red cosmetic pen about
  3 px, Z 3. Endpoint markers are drawn above the route (7.5).
- Antialiasing on. Viewport update mode `SmartViewportUpdate`.

### Public API

```python
class MapView(QGraphicsView):
    viewport_changed = Signal(object)        # Bounds, debounced
    map_clicked = Signal(float, float)       # projected x, y

    def set_graph(self, graph: Graph | None) -> None: ...   # rebuild scene; None clears; fits after set
    def fit_map(self) -> None: ...                           # initial extent of the loaded graph (7.3)
    def zoom_in(self) -> None: ...
    def zoom_out(self) -> None: ...
    def visible_bounds(self) -> Bounds | None: ...
    def set_markers(self, start: tuple[float, float] | None, end: tuple[float, float] | None) -> None: ...
    def show_search(self, visited_xy: Sequence[tuple[float, float]], route_edges: Sequence[Edge]) -> None: ...
    def clear_search(self) -> None: ...
    def set_navigation_enabled(self, enabled: bool) -> None: ...  # pan, zoom, buttons, clicks
```

### Navigation

- Pan: left-button drag with `ScrollHandDrag`, or manual translation. Hide scrollbars.
- Wheel zoom anchored under the mouse (`AnchorUnderMouse`), factor about 1.2 per step.
- Clamp zoom between "fit scale / 4" and "about 0.05 m per pixel" so the user cannot get lost.
- Fit Map: `fitInView(graph extent with about 5% margin, Qt.KeepAspectRatio)`. It runs automatically after
  `set_graph` (FR-09) and on the Fit button.
- Click versus drag: record the press position; on release, emit `map_clicked` only if the cursor moved
  less than about 4 px.
- `viewport_changed`: a single-shot `QTimer` (about 200 ms) restarted on every scroll, zoom, resize,
  and fit; on timeout it emits `visible_bounds()`. Do not emit while no graph is set.
- The view never modifies the `Graph`; navigation only changes the transform (7.3).

### Tool buttons

Three `QToolButton`s (`+`, `−`, fit icon) in a small vertical frame anchored to the top-right corner.
Reposition them in `resizeEvent`. They are children of the view, so they float over the map. They are
disabled when no graph is set.

## Tests and verification

```bash
pytest tests/test_map_view.py
python -m app.map_view maps/stanford-small.osm   # manual check: pan, wheel zoom, +/−/fit, smooth rendering
```

Headless tests with `qapp`, using the graph from `tests/fixtures/grid.osm` via `load_map`:

- After `set_graph`, `visible_bounds()` contains the full graph bounds (fit).
- `zoom_in()` shrinks `visible_bounds()`; `fit_map()` restores bounds that contain the full extent.
- `viewport_changed` is emitted once after several rapid zoom calls (wait via `QTest.qWait` or by
  processing events past the debounce interval).
- `to_scene` and `from_scene` round-trip.
- `set_graph(None)` clears the scene and disables the tool buttons.

Manual: on `maps/stanford-small.osm`, panning and zooming feel smooth; record approximate node and edge counts and
the scene build time in the MR description.

## Definition of done

- The road network renders with gray roads and white-with-dark-border nodes, constant on-screen sizes.
- Pan, wheel zoom, `+`, `−`, and Fit work; `viewport_changed` is debounced.
- Tests pass.

## Commit message

```text
feat(ui): render road network with pan, zoom and fit

- QGraphicsView map with single-path road layer and custom node layer
- cosmetic pens and fixed-size node markers independent of zoom
- wheel zoom under cursor, drag panning, +/-/fit tool buttons
- debounced viewport_changed signal with projected bounds
- overlay layers for markers, visited nodes and route
```

## MR title

`feat(ui): render road network with pan, zoom and fit`

## MR description

```markdown
## Summary
Adds `MapView`, the vector map widget for the Route Search tab: it draws roads and nodes,
supports navigation, and reports the visible area that defines the active subgraph.

## Changes
- Road layer as a single `QPainterPath` with a cosmetic pen; nodes drawn by one custom item
  with fixed screen size
- Overlay layers: visited nodes (green), route (red), start (blue) and end (orange) markers on top
- Navigation: drag pan, wheel zoom under the cursor with limits, `+`/`−`/Fit tool buttons,
  auto-fit after loading
- `viewport_changed(Bounds)` (debounced) and `map_clicked(x, y)` (click without drag)
- Developer entry point `python -m app.map_view <file.osm>`

## How to test
1. `pytest tests/test_map_view.py`
2. `python -m app.map_view maps/stanford-small.osm`: pan, zoom, fit

## Performance notes
<fill in: node and edge counts of maps/stanford-small.osm, scene build time, subjective smoothness>

## Spec coverage
3.5, 7.2, 7.3, UI-06, UI-07, FR-04, FR-07–FR-10, AC-04, AC-05
```
