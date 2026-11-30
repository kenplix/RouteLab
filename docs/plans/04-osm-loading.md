# Task 04: OSM file loading and map processing

- **Branch:** `feature/osm-loading`
- **Depends on:** task 03
- **Spec references:** 3.1–3.5, 4.1, 8.2 (file name and checksum), section 9 (OSMnx), FR-02, FR-03,
  NFR-02, NFR-05, NFR-09, AC-03, AC-10, AC-18; extra check in section 11 (corrupted `.osm`)

## Goal

Turn a user-selected `.osm` file into a `MapData` object holding RouteLab's own projected graph,
with clear, user-facing errors for invalid input. No Qt here.

## In scope

- `core/osm_loader.py`: file validation, raw OSMnx read, `MapLoadError`.
- `core/map_processor.py`: drive filter, simplification, projection, conversion to `core.graph.Graph`,
  `MapData`, `load_map`.
- Small `.osm` fixtures and tests, plus one `slow` test on `maps/stanford-small.osm`.

## Out of scope

UI and threading (task 07), cache, `.pbf`.

## Files

| File                               | Action |
|------------------------------------|--------|
| `core/osm_loader.py`               | create |
| `core/map_processor.py`            | create |
| `tests/fixtures/grid.osm`          | create |
| `tests/fixtures/parallel_ways.osm` | create |
| `tests/fixtures/no_roads.osm`      | create |
| `tests/fixtures/corrupt.osm`       | create |
| `tests/fixtures/not_osm.osm`       | create |
| `tests/fixtures/empty.osm`         | create |
| `tests/test_osm_loader.py`         | create |
| `tests/test_map_processor.py`      | create |

## Implementation notes

### `core/osm_loader.py`

```python
class MapLoadError(Exception):
    """Error with a message that can be shown to the user as-is."""

def validate_osm_file(path: Path) -> None: ...
def read_osm_graph(path: Path) -> nx.MultiDiGraph: ...
```

`validate_osm_file` raises `MapLoadError` with a specific message for each case:

- the file does not exist or is not a regular file;
- the extension is not `.osm` (case-insensitive);
- the file is not readable (`PermissionError`);
- the file is empty;
- the XML is not well-formed or the root element is not `<osm>`. Check with
  `xml.etree.ElementTree.iterparse(path, events=("start",))` and stop after the first event; the full
  parse happens in OSMnx.

`read_osm_graph`:

- Ensure `"motor_vehicle"` and `"motorcar"` are in `ox.settings.useful_tags_way` (append if missing;
  this is idempotent).
- Call `ox.graph_from_xml(path, simplify=False, retain_all=True)`.
- Wrap any exception from OSMnx or XML parsing in `MapLoadError("The file could not be parsed as
  OpenStreetMap XML.")`, chaining the original exception with `from`.

### `core/map_processor.py`

```python
@dataclass(frozen=True)
class MapData:
    path: Path
    file_name: str
    sha256: str
    crs: str
    graph: Graph
    bounds: Bounds                 # projected extent of the full graph
    def to_lonlat(self, x: float, y: float) -> tuple[float, float]: ...
    def bounds_to_lonlat(self, bounds: Bounds) -> tuple[float, float, float, float]: ...

STAGES = ("Validating file", "Reading OpenStreetMap data", "Filtering drivable roads",
          "Simplifying road geometry", "Projecting coordinates", "Building graph")

def load_map(path: str | Path, on_stage: Callable[[str], None] | None = None) -> MapData: ...
```

Pipeline in `load_map`. Call `on_stage` before each step; it feeds a stage label in the UI, since the
spec forbids invented percentages.

1. `validate_osm_file`, then compute SHA-256 by streaming the file in 1 MiB chunks.
2. `read_osm_graph`.
3. Drive filter: remove every edge whose attributes do not pass `is_drivable(edge_attrs)`, which
   implements the exact rule from the overview ("Drive profile"). Tag values may be lists after OSMnx
   merges; treat a list as excluded if any element is excluded. Then remove isolated nodes. If no edges
   remain, raise `MapLoadError("The file contains no drivable roads.")`.
4. `ox.simplify_graph(G)`.
5. Save `lonlat = {n: (d["x"], d["y"])}` (still WGS84 here).
6. `ox.project_graph(G)` picks a UTM zone automatically; take `crs = str(G.graph["crs"])`.
7. `ox.convert.to_undirected(G)` merges reciprocal edges and keeps true parallel edges.
8. Build `Graph`:
   - Iterate edges in sorted `(u, v, key)` order for determinism and assign sequential edge ids.
   - Geometry: use `data["geometry"]` (a shapely `LineString`, already projected) if present, else a
     straight line between the node coordinates. Orient it so it starts at `u` (reverse if the first
     point is closer to `v`). Force the first and last points to equal the node coordinates exactly.
   - `length` = polyline length in the projected CRS (sum of segment `hypot`). Do not use the OSMnx
     great-circle `length`. This keeps the A* heuristic admissible.
   - Pass `lonlat` to `Graph`.
9. `bounds` from min/max node coordinates; `to_lonlat` uses a `pyproj.Transformer` from `crs` to
   EPSG:4326 with `always_xy=True`, created once.

Also set `ox.settings.log_console = False` and `ox.settings.use_cache = False` (no network, NFR-09).

### Fixtures

Hand-written OSM XML near real coordinates (for example around lat 37.43, lon -122.17) so that UTM
projection is meaningful:

- `grid.osm`: a 3x3 grid of `residential` and `tertiary` ways sharing nodes; one `oneway=yes` way; one
  `footway`, one `service` way, one `highway=residential` + `access=private` way, and one building
  polygon (`building=yes`, no highway). Only the drivable grid must survive.
- `parallel_ways.osm`: two different `residential` ways connecting the same two end nodes with
  different intermediate shapes. After simplification both edges must remain.
- `no_roads.osm`: only footways and buildings.
- `corrupt.osm`: truncated XML.
- `not_osm.osm`: well-formed XML with a different root element.
- `empty.osm`: zero bytes.

## Tests and verification

```bash
pytest -m "not slow"
pytest -m slow     # loads maps/stanford-small.osm, may take several seconds
```

- `test_osm_loader.py`: each invalid fixture and a missing path, a wrong extension (copy a fixture to
  `tmp_path` as `.txt`), and an unreadable file (chmod 000 in `tmp_path`, skipped on Windows). Each
  raises `MapLoadError` with a non-empty message.
- `test_map_processor.py`:
  - `grid.osm`: the footway, service, private, and building ways are excluded; the node count matches
    the drivable intersections and dead ends after simplification; the oneway street is traversable both
    ways (AC-10).
  - Every edge geometry starts and ends exactly at its node coordinates; every `length` is at least the
    straight-line distance between its endpoints.
  - `parallel_ways.osm`: two parallel edges with different lengths.
  - `no_roads.osm` raises "no drivable roads".
  - `sha256` matches `hashlib.sha256(file_bytes)`; `file_name` is the base name.
  - `on_stage` receives the stages in order.
  - `to_lonlat` round-trips a node to approximately its original lon/lat (1e-6 degrees).
  - `run_search` with both algorithms on the loaded grid returns equal costs.
- `@pytest.mark.slow` test on `maps/stanford-small.osm`: loads successfully, has more than 100 nodes, and the
  largest component holds the majority of nodes. Log the load time.

## Definition of done

- `load_map("maps/stanford-small.osm")` returns a `MapData` with a non-empty graph.
- Invalid files never raise anything except `MapLoadError`.
- Tests pass.

## Commit message

```text
feat(core): load OSM files into a projected drive graph

- validate .osm files and report user-facing MapLoadError messages
- read OSM XML with OSMnx and apply the OSMnx drive profile filter
- simplify, project to UTM and convert to the RouteLab graph
- use projected geometry length as edge weight for an admissible A* heuristic
- add OSM fixtures and loader tests
```

## MR title

`feat(core): load OSM files into a projected drive graph`

## MR description

```markdown
## Summary
Implements the map-loading pipeline: a local `.osm` file becomes a `MapData` object with
RouteLab's own projected, undirected drive graph.

## Changes
- `core/osm_loader.py`: file checks (exists, extension, readable, non-empty, `<osm>` root),
  OSMnx XML reading, `MapLoadError` with user-facing messages
- `core/map_processor.py`: OSMnx `drive` filter (exact rules in docs/plans/00-overview.md),
  simplification, UTM projection, undirected conversion that keeps parallel edges, edge geometry
  and projected length, SHA-256, CRS, lon/lat transformer, stage callbacks
- Fixtures: grid, parallel ways, no roads, corrupt, non-OSM XML, empty file
- Tests, including a `slow` test on `maps/stanford-small.osm`

## How to test
- `pytest -m "not slow"`
- `pytest -m slow`

## Notes
Edge weights use the polyline length in the projected CRS instead of the OSMnx great-circle
length. This makes the straight-line heuristic of A* admissible by construction.

## Spec coverage
3.1–3.5, 4.1, 8.2, FR-02, FR-03, NFR-02, NFR-05, NFR-09, AC-03, AC-10, AC-18
```
