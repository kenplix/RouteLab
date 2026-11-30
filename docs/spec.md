# RouteLab — Requirements Specification

**Version:** 1.9  
**Status:** Requirements approval prior to development  
**Application type:** Local desktop application  
**Implementation language:** Python 3

## 1. Project Purpose

RouteLab is a desktop application for visualizing and studying shortest-path algorithms on real automotive road networks.

The application allows users to load local OpenStreetMap (`.osm`) files, display the road network, select start and end points, run Dijkstra's and A\* algorithms, and conduct comparative experiments within a selected area of the loaded map.

The project is intended for the research work of a female 10th-grade student within the Junior Academy of Sciences of Ukraine (MAN).

### 1.1. Main Objective

Study the efficiency of Dijkstra's and A\* algorithms when finding shortest routes on real automotive road networks of different sizes.

### 1.2. Research Hypothesis

Using heuristic information about the distance to the destination enables A\* to find shortest routes while exploring fewer vertices than Dijkstra's algorithm, preserving the optimality of the result.

The hypothesis is tested experimentally. It must not be assumed in advance that A\* always runs faster than Dijkstra's algorithm.

## 2. Adopted Design Decisions

| Area | Adopted decision |
|:---|:---|
| Geographic area | Not fixed; the user loads their own data |
| Road network type | Automotive (`drive`), matching the OSMnx `drive` network filter (Section 3.2.1) |
| Data source | OpenStreetMap |
| Input format | Local `.osm` files |
| Number of maps | One active map in the application at any given time |
| Data preparation | Automatically during map loading |
| Internal representation | Graph in application memory; an internal cache/converted format is permitted |
| Map display | Roads and graph nodes only |
| Map panning | Supported |
| Map zooming | Supported |
| Main algorithms | Dijkstra and A\* |
| BFS | Completely excluded |
| Travel direction | All loaded road segments are treated as bidirectional |
| Experiment module | Separate tab |
| Shared map | `Route Search` and `Experiments` use the same loaded map; the current viewport defines the study area of `Experiments` only |
| Operating mode | Local, with no mandatory internet connection after obtaining the file |

## 3. Loading and Preparing Map Data

### 3.1. Input Data

The user shall be able to select a local file with the `.osm` extension containing OpenStreetMap data in XML format.

The file size shall not exceed 1 GB (1024³ bytes). A larger file is rejected during validation, before any data is read, with a message that states the limit; the previously loaded map, if any, stays.

The application shall not require preprocessed JSON files or a fixed set of maps. The user selects a map file of the desired size and geographic area.

The baseline version supports the `.osm` format. Support for `.pbf` is outside the mandatory scope and may be added separately.

### 3.2. Map Loading

After a file is selected, the application shall automatically:

1.  Verify that the file is readable and its structure is valid.
2.  Read nodes, road features, and road geometry.
3.  Select the automotive road network according to the chosen `drive` profile.
4.  Build the internal graph representation.
5.  Prepare road segment geometry for display.
6.  Transform coordinates into a suitable metric coordinate system for distance calculations and the A\* heuristic.
7.  Prepare the spatial data required for fast node selection and identification of the graph within the current viewport.
8.  Display the loaded road network.

All transformations are performed automatically. The user works directly with the original `.osm` file.

#### 3.2.1. Drive Profile

The `drive` profile mirrors the OSMnx `drive` network filter, applied with exact tag value matching. A way is included only if it has a `highway` tag and none of the following holds:

- `highway` is one of: `abandoned`, `bridleway`, `bus_guideway`, `construction`, `corridor`, `cycleway`, `elevator`, `escalator`, `footway`, `no`, `path`, `pedestrian`, `planned`, `platform`, `proposed`, `raceway`, `razed`, `rest_area`, `service`, `services`, `steps`, `track`;
- `area` is `yes`;
- `access` is `private`;
- `motor_vehicle` or `motorcar` is `no`;
- `service` is one of: `alley`, `driveway`, `emergency_access`, `parking`, `parking_aisle`, `private`.

Service roads (`highway=service`) are therefore excluded, as in OSMnx.

**Implementation note:** OSMnx `graph_from_xml` reads every way in the file, including non-road features such as buildings. The drive filter must be applied before graph simplification. Node longitude and latitude must be stored before projection because projection replaces them with metric coordinates.

### 3.3. Reuse of the Loaded Map

Only one map is active in the application at a time.

The `Route Search` and `Experiments` tabs shall access the same shared loaded map object and the same prepared graph. Switching between tabs shall not cause the original `.osm` file to be read and processed again.

If the user loads another file, the active map and its associated results are replaced with the new file's data. The application shall correctly reset selected points, search results, and experiment results associated with the previous map.

### 3.4. Treatment of Travel Direction

To simplify implementation, travel direction is not taken into account.

All road segments included in the graph shall be treated as bidirectional: if a road connection exists between nodes, traversal is possible in both directions.

One-way traffic restrictions and other travel direction rules are outside the project model. This simplification shall be explicitly stated in the research paper as a limitation of the model used.

### 3.5. Road Segment Geometry

The geometry of each road segment shall be retained, rather than only the coordinates of its start and end nodes.

This is necessary to correctly display the curves and shapes of roads. Geometry is used for rendering, while the edge weight is determined by the length of the road segment.

The segment length is the length of its geometry (polyline) measured in the projected metric coordinate system used by the application. The first and last geometry points coincide with the coordinates of the segment's end nodes. Using the same coordinate system for edge weights and the A\* heuristic guarantees that the heuristic is admissible (Section 6.2).

### 3.6. Licensing and Data Provenance

When using OpenStreetMap data, the terms of the ODbL license shall be complied with and the data source shall be credited.

The interface shall display the following attribution:

`Map data © OpenStreetMap contributors`

Below it, in the same sidebar block, the interface shall name the author of the application: `Author: Oleksandr Tolstoi`. Both lines are visible in both tabs and use the same small muted style.

The project documentation (`docs/data-sources.md`) shall describe the origin of the data and its terms of use.

## 4. Graph Model and Algorithm Execution Area

### 4.1. General Model

The road network is represented as a weighted graph:

- vertices correspond to road network nodes;
- edges correspond to road segments;
- the edge weight equals the road segment length in meters (Section 3.5);
- edges are treated as bidirectional.

The graph shall support multiple road segments between the same pair of nodes if they exist in the source data.

### 4.2. The Search Space: the Whole Map in Route Search, the Current Viewport in Experiments

`Route Search` searches the entire loaded road network. Start and end points may lie anywhere on the map, however far apart, and panning or zooming never changes the points, the route, or the explored nodes: the map is there to be studied.

`Experiments` use not the entire network but the portion corresponding to the currently visible map area (the Current Viewport). The viewport is only a tool for choosing that study area; Route Search does not use it.

Thus, the user controls the size of the experiment study area by panning and zooming the map:

- when zooming in, the visible area becomes smaller, and the experiments operate on the corresponding local portion of the graph;
- when zooming out, the visible area becomes larger, and more nodes and edges are included in the study area;
- panning the map changes the geographic area used for experiments.

This behavior makes it possible to load a single `.osm` file and then study areas of different sizes without preparing several separate datasets.

### 4.3. Rules for Constructing the Active Subgraph (Experiments)

For reproducibility, a uniform rule for constructing the experiment subgraph from the current map viewport must be defined.

Baseline rule:

1.  Determine the geographic boundaries of the currently visible area.
2.  Select graph nodes whose coordinates lie within these boundaries.
3.  Construct a subgraph from the selected nodes and road edges connecting those nodes.
4.  Exclude edges with one endpoint outside the selected area.
5.  Use the same subgraph for all experiments as long as the map viewport remains unchanged.

Start and end points of Route Search are not limited to the active subgraph: they are selected among all nodes of the loaded network, and a point that lies outside the visible area stays selected (Section 7.4).

If the loaded network (or the experiment subgraph) is split into disconnected components, the application shall correctly handle the absence of a path between the selected points.

**Implementation note:** if necessary, the rule for including boundary edges may be refined to avoid visually clipped roads.

## 5. Functional Requirements

### 5.1. Map Loading and Main Window

| ID | Requirement | Description |
|:---|:---|:---|
| FR-01 | Map file selection | The user shall be able to select a local `.osm` file |
| FR-02 | File validation | The application shall verify the accessibility, validity, and size (at most 1 GB) of the input file |
| FR-03 | Data preparation | The application shall automatically convert source data into an internal graph |
| FR-04 | Map display | The application shall display the roads and nodes of the loaded road network |
| FR-05 | Map replacement | The user shall be able to load another `.osm` file in place of the current one |
| FR-06 | Loading state | While processing the file, the application shall display a loading state and shall not appear unresponsive |

### 5.2. Map Navigation

| ID | Requirement | Description |
|:---|:---|:---|
| FR-07 | Map panning | The user shall be able to pan the visible map area using the mouse |
| FR-08 | Map zooming | The user shall be able to zoom in and out of the map |
| FR-09 | Automatic fitting | After loading a map, the application shall select an initial zoom level and position that fit the road network within the display area |
| FR-10 | Study area update | After panning or zooming the map, the application shall update the active graph area used by Experiments; the points, route, and explored nodes of Route Search are not affected |

### 5.3. Route Search Tab

| ID | Requirement | Description |
|:---|:---|:---|
| FR-11 | Start point selection | The user shall be able to select a node anywhere on the loaded map by clicking on it |
| FR-12 | End point selection | The user shall be able to select the end node anywhere on the loaded map by clicking on it; a placed start or end point can be replaced without resetting the other one (Section 7.4) |
| FR-13 | Algorithm selection | Two mutually exclusive radio buttons: Dijkstra (default) and A*. |
| FR-14 | Route search | The application shall perform the search on the entire loaded road network, independently of the visible map area |
| FR-15 | Route display | The found route shall be highlighted on the map |
| FR-16 | Explored node display | Nodes explored by the algorithm shall be visually distinguishable from other nodes |
| FR-17 | Result display | The footer displays only the last completed run of the selected algorithm: name, status, length, visited nodes, explored edges, and time. |
| FR-18 | Manual comparison | The user selects another algorithm and clicks Find Route again for the same pair of points. The previous result is replaced; Route Search has no side-by-side comparison or history. |
| FR-19 | Clear | The user shall be able to reset points, search visualization, and results |
| FR-20 | Error handling | The application shall report the absence of a route, invalid point selection, and other errors |

### 5.4. Experiments Tab

The `Experiments` tab uses the same active map as `Route Search`. It shall not request file selection again if a map is already loaded. Neither the map nor its thumbnail is displayed here; changing the area and loading a file are performed only in Route Search. Experiments displays the file name and the number of nodes and edges in the current subgraph.

| ID | Requirement | Description |
|:---|:---|:---|
| FR-21 | Shared active map | Use the currently loaded map and prepared graph |
| FR-22 | Shared study area | Use the subgraph corresponding to the current map viewport |
| FR-23 | Experiment preparation | Randomly generate pairs of distinct nodes in the active subgraph using a specified seed |
| FR-24 | Experiment execution | Automatically run Dijkstra and A\* on identical pairs of points |
| FR-25 | Series configuration | Select Point Pairs, Repeats, and Random Seed only from fixed lists (Section 5.4.1) |
| FR-26 | Metric collection | Retain the results of every run |
| FR-27 | Statistical calculation | Calculate mean and median execution times |
| FR-28 | Chart generation | Generate charts of comparative results |
| FR-29 | Export | Allow experiment results to be saved to CSV |

If the user changes the visible map area, the active subgraph for new experiments shall correspond to the new area. Previously obtained results shall retain information about the map and area on which they were calculated.

Additional experiment requirements:

- FR-30 — display the source file name and active subgraph size (number of nodes and edges), without a map or map navigation controls.
- FR-31 — generate random pairs using a reproducible seed (42 by default); use the same list of pairs for both algorithms and all repetitions. Select distinct vertices from the same connected component to measure successful routes; report if there are insufficient eligible pairs. Do not repeat unordered pairs within a single series. Eligible vertices are the vertices of the largest connected component of the active subgraph (if several components have the same size, the one containing the smallest node id is used). A pair of eligible vertices is eligible only if their straight-line distance is at least `0.25 ×` the diagonal of the bounding box of the eligible vertices. The threshold scales with the visible area, so pairs are never trivially close and series on large, medium, and small areas measure correspondingly long routes. Pairs are drawn with `random.Random(seed)` from the vertices sorted by node id; drawn pairs that are too close or repeated are skipped. The threshold in meters is part of the series snapshot and the CSV metadata.
- FR-32 — capture a snapshot of the subgraph, area boundaries, and settings at the start of execution. If the area changes after completion, mark previous results as belonging to the previous area; do not replace metadata or recalculate automatically. When another file is loaded, reset results according to Section 3.3.

### 5.4.1. Allowed Series Settings

| Parameter | Allowed values | Default |
|---|---|---:|
| Point Pairs | 10, 20, 30, 40, 50, 60, 70, 80, 90, 100 | 50 |
| Repeats | 1, 5, 10, 15, 20 | 5 |
| Random Seed | 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 42 | 42 |

- FR-33 — all three fields are implemented as non-editable `QComboBox` controls (`setEditable(False)`); arbitrary input is prohibited.
- FR-34 — the total number of measured runs of both algorithms is calculated internally by the application: `2 × Point Pairs × Repeats`. No separate Algorithm Runs control or display is provided in the interface. By default, 500 runs are performed; the overall range is 20 to 4000 runs. The increment for pairs is 10, and for repetitions it is 5, with an additional option of 1. The limits are preliminary and shall be verified on the prototype.
- FR-35 — if the active subgraph contains insufficient unique eligible pairs, unavailable Point Pairs options are disabled; if the current selection is invalid, execution is blocked until a valid value is selected. If even 10 pairs are unavailable, suggest expanding the area. Do not silently reduce the number of pairs.
- FR-36 — Point Pairs, Repeats, and Random Seed are displayed only in Experiment Settings. Do not duplicate these parameters in the summary, footer, or other cards. Run parameters and the actual number of completed measurements are retained in CSV metadata. The per-pair table and statistical results are not considered duplication of settings.
- FR-37 — all three lists are disabled for the duration of the series. Changing any parameter after completion clears the results (including export availability); a new series starts only when Run Experiment is clicked. Area changes are handled separately according to FR-32; previous metadata remains unchanged.

### 5.5. Metrics

The following shall be collected for each algorithm run:

| Metric | Description |
|:---|:---|
| Route Length | Total length of the found route in meters |
| Visited Nodes | Number of nodes extracted from the priority queue and finalized; outdated queue entries are not counted |
| Explored Edges | Number of adjacent edges examined from finalized nodes |
| Execution Time | Algorithm execution time |
| Path | Sequence of nodes in the found route |

Both algorithms stop as soon as the end node is finalized. Ties in the priority queue are broken deterministically (by insertion order) so that identical inputs produce identical paths and metrics (NFR-07).

Use `time.perf_counter_ns()` to measure time.

The measurement shall include only algorithm execution. File loading, subgraph preparation, interface rendering, and chart generation shall not be included in algorithm execution time.

### 5.6. Charts

The experiment module shall generate:

1.  A comparison of Dijkstra and A\* execution times.
2.  A comparison of the number of visited nodes.
3.  A comparison of the lengths of the found routes.
4.  If necessary, the relationship between execution time and the number of nodes in the active subgraph. This chart is not part of the baseline implementation.

Charts shall be generated only from actual results.

### 5.7. CSV Export Format

The CSV file starts with metadata lines in the form `# key: value`, followed by a header row and one row per algorithm run.

Metadata includes: application name, map file name and SHA-256 checksum, coordinate reference system, active area boundaries (projected and longitude/latitude), number of nodes and edges in the active subgraph, the minimum pair distance and its rule (FR-31), Point Pairs, Repeats, Random Seed, planned and executed number of runs, start and finish timestamps, whether the active area was still current at export time, length comparison tolerance, and the data attribution `Map data © OpenStreetMap contributors (ODbL)`. Metadata is always taken from the snapshot captured at the start of the series (FR-32).

Run columns: `repeat`, `pair_index`, `algorithm`, `start_node`, `end_node`, `found`, `route_length_m`, `visited_nodes`, `explored_edges`, `execution_time_ns`, `execution_time_ms`.

The file is UTF-8 with `\n` line endings. `repeat` and `pair_index` are 1-based; `algorithm` is `Dijkstra` or `A*`; `found` and `area_is_current_at_export` are `yes` or `no`; `route_length_m` is empty when no route was found; lengths and times are written at full precision.

## 6. Algorithm Requirements

### 6.1. Dijkstra's Algorithm

The algorithm shall:

- operate on a weighted graph;
- account for road segment lengths;
- find an optimal path with non-negative weights;
- operate with bidirectional edges;
- correctly handle the absence of a route.

### 6.2. A\* Algorithm

The algorithm shall:

- operate on the same graph and weights as Dijkstra's algorithm;
- use the function `f(n) = g(n) + h(n)`;
- use a heuristic based on straight-line (Euclidean) distance to the destination node in the same projected metric coordinate system as the edge weights;
- preserve the optimality of the found route;
- correctly handle the absence of a route.

The heuristic shall be admissible: it shall not overestimate the actual remaining distance to the destination. Because every edge weight is the polyline length in the same coordinate system (Section 3.5), a straight line is never longer than any path, so the heuristic is admissible and consistent by construction.

### 6.3. Common Requirements

Both algorithms shall:

- be implemented independently;
- not use existing shortest-path implementations from NetworkX or OSMnx;
- return the found path and its cost;
- return execution metrics;
- have automated tests.

BFS is completely excluded from the project.

## 7. User Interface Requirements

### 7.1. General Structure

The application shall have two tabs:

1.  `Route Search`
2.  `Experiments`

The loaded map is shared application state and is used by both tabs.

The application is named `RouteLab`: this is the window title and, on macOS, the application name in the menu bar instead of the interpreter name (for example `python3.15`). The Dock label on macOS comes from the executable and changes only when the application is packaged as a bundle.

The initial and the minimum size of the main window are the same, 1100 × 720 px. It is the smallest size at which both tabs show everything in full: all table columns with two-line headers, the three comparison charts, the sidebar, and all footer metrics. Larger windows give the extra space to the workspace (the map, the table node-id columns, and the charts).

### 7.2. Map Display

The map is displayed only in the Route Search tab as a simplified vector representation of the road network.

Proposed visual conventions:

| Element | Color |
|:---|:---|
| Roads | Gray |
| Regular nodes | White with a black outline |
| Explored nodes | Green |
| Found route | Red |
| Start point | Blue |
| End point | Orange |

Buildings, street names, satellite imagery, or a basemap are not required to be displayed.

### 7.3. Navigation

The user shall be able to:

- pan the map using the mouse (drag) and the touchpad (two-finger swipe in any direction: up/down pans vertically, left/right horizontally, diagonally in both; the map follows the fingers; Shift+wheel pans horizontally on a mouse);
- zoom in and out of the map (pinch with two fingers on a touchpad, `Ctrl`+scroll, the mouse wheel, and the `+` / `−` buttons);
- return to the original extent of the loaded map;
- see the current area used for experiments (on the Experiments tab).

Zooming and panning shall change only the visible area and the corresponding experiment subgraph, not the original loaded graph. They never reset the start and end points, the found route, or the explored nodes of Route Search, so the user can freely examine the result, zoom in on any node of the route, or move to a distant part of the map to place the second point. Navigation stays available while a search is running. A footer notice (for example, a rejected point or a load error) ends with the first panning or zooming.

### 7.4. Point Selection

Start and end points are selected by clicking on the nearest node of the whole loaded road network, wherever it is on the map and whatever the current zoom level.

Start and end points shall be visually distinguishable from regular nodes and from each other.

The `Start Point` and `End Point` rows in the sidebar choose which point the next click sets. The chosen row is highlighted. This makes it possible to place points precisely on a large map: zoom out, place the first point, move to the other end of the map, place the second one, and refine either of them at any zoom level.

Selection rules:

- initially the start point is chosen; after a point is set, the other point becomes the chosen one if it is still missing, otherwise the chosen row stays the same (so repeated clicks refine the same point);
- a click sets the chosen point, keeps the other point, and clears the previous route and explored nodes; a click on the node that is already selected changes nothing;
- clicking the `Start Point` or `End Point` row chooses that point; with a click on the map after that, the point is replaced and the other one keeps its role and color;
- Clear removes both points and the result and chooses the start point;
- selecting the same node for both points is rejected with a message in the footer (the algorithms themselves return a zero-length route for identical start and end nodes);
- dragging the map is not treated as a click;
- while a search is running, the rows and the map do not change the points.

### 7.5. Relationship Between Requirements, UI Design, and PySide6

Visual references: `design/route-search-states.png` (six main states) and `design/experiments.png` (updated layout without a map or a repeated settings summary). The mockups are visual references; normative behavior is defined by this specification. The numbers in the mockups are illustrative.

| Component ID | Design element | PySide6 implementation | Requirements |
|---|---|---|---|
| UI-01 | Main window and two tabs | `QMainWindow`, `QTabWidget`, `QWidget` | FR-01, FR-21 |
| UI-02 | Map File / Open File | `QLabel`, `QPushButton`, `QFileDialog.getOpenFileName` with the `*.osm` filter | FR-01–06 |
| UI-03 | Algorithm: Dijkstra / A* | `QRadioButton`, exclusive `QButtonGroup`, `QHBoxLayout` | FR-13, FR-18 |
| UI-04 | Start Point / End Point (clickable rows that choose the point to set) | `QFrame` with a click signal, `QLabel`, color indicators, selection via mouse events | FR-11–12 |
| UI-05 | Find Route / Clear | `QPushButton` | FR-14, FR-19 |
| UI-06 | Map, roads, nodes, route | `QGraphicsView`, `QGraphicsScene`, `QGraphicsPathItem`, `QGraphicsEllipseItem` | FR-04, FR-15–16 |
| UI-07 | Zoom + / − / Fit Map, pan | `QToolButton`, `QGraphicsView.scale`, `fitInView`, wheel/mouse event handling | FR-07–10 |
| UI-08 | Single-run footer | `QFrame`, `QHBoxLayout`, `QLabel` | FR-17–18, FR-20 |
| UI-09 | Loading / execution / errors | `QStackedWidget`, `QProgressBar`, `QLabel`, `QMessageBox` | FR-02, FR-06, FR-20 |
| UI-10 | Experiments settings: Point Pairs, Repeats, Random Seed, Run Experiment | `QComboBox` (non-editable), `QPushButton`, `QLabel` | FR-21–25, FR-31, FR-33–37 |
| UI-11 | Results table | `QTableView`, `QAbstractTableModel` | FR-26–27 |
| UI-12 | Comparison charts | Matplotlib `FigureCanvasQTAgg` | FR-28 |
| UI-13 | Export CSV | `QPushButton`, `QFileDialog.getSaveFileName` | FR-29 |
| UI-14 | Map File / Active Area (read-only) | `QFrame`, `QLabel`, `QVBoxLayout` | FR-21–22, FR-30, FR-32 |
| UI-15 | Experiment footer: status, progress, and total time (without repeating settings) | `QFrame`, `QHBoxLayout`, `QLabel`, `QProgressBar` | FR-24–27, FR-32 |

**Layout:** tab bar at the top, settings on the left, main workspace on the right, and a full-width Route Search footer at the bottom. Use Qt layouts rather than absolute coordinates. Light neutral theme, blue accent, thin borders, and moderate corner rounding through Qt Style Sheets. There is no map legend. OSM attribution remains visible. Experiments uses the same structure: settings and active area information on the left, table and charts on the right, and a full-width footer at the bottom. There is no map or thumbnail. Both tabs use identical sidebar dimensions, spacing, fonts, button styles, borders, and footer styles; the workspace adapts through layouts. The file name is read-only and its sidebar section is titled `Map File` in both tabs. A thin line under the tab bar separates the tabs from the content. OSM attribution and the author line are visible in both tabs, at the bottom of the sidebar.

**Graph colors:** roads are gray, regular nodes are white with a dark outline, explored nodes are green, the route is red, the start point is blue, and the end point is orange. Endpoint markers are drawn over the route. The colors of Dijkstra and A* in experiment charts may differ (blue and purple).

### 7.6. Route Search States

| State | Map | Find Route | Footer |
|---|---|---|---|
| RS-01 No map loaded | Empty area with a prompt to open an .osm file | Disabled | No map loaded; metrics — |
| RS-02 Loading map | Loading indicator over the previous map; on the first load, over an empty area without the open-file prompt | Disabled | Loading map; metrics — |
| RS-03 Map ready | Roads and regular nodes | Disabled | Select start point |
| RS-04 Start selected | Blue marker | Disabled | Select end point |
| RS-05 Ready | Blue and orange markers | Enabled | Ready; metrics — |
| RS-06 Searching | Points; the map can still be panned and zoomed | Disabled | Searching; name of the running algorithm |
| RS-07 Route found | Red path, green visited nodes | Enabled | Algorithm, Route found, and all four metrics |
| RS-08 No route found | Points and green visited nodes, without a red path | Enabled | Algorithm, No route found; length —, other actual metrics |
| RS-09 Load error | Empty area or the previously successfully loaded map | Depending on the availability of valid points | Loading error message until the next user action |
| RS-10 Algorithm or point changed | Remove the previous path and highlighting; retain the points; panning and zooming do not change the state | Depending on the availability of two points | Ready / Select points; metrics — |

The mockup shows RS-01, RS-02, RS-03, RS-05, RS-07, and RS-08. The remaining states use the same layout and the described rules. Automatic execution upon changing the algorithm is prohibited. Clear removes points and the result, but not the map, zoom level, or algorithm selection. Panning and zooming leave the points, the result, and the metrics as they are (7.3). The old result is invalidated only by a change of the algorithm, of a point, or of the map. Footer messages about rejected points, load errors, and failed searches are shown until the next user action (point selection, Clear, panning or zooming, loading). During execution, the search uses an immutable snapshot of the whole graph; actions that modify input data (Open File, algorithm selection, Find Route, Clear, and point selection) are disabled until completion, whereas panning and zooming stay available because they change nothing the search depends on. While an experiment series is running, Open File and Find Route are disabled so that a parallel search does not distort the measurements; panning and zooming remain available because the series uses its own snapshot (FR-32). The footer shall not change height between states; metric labels remain in place and show `—` when no value is available. For unknown loading progress, use an indeterminate `QProgressBar` (range 0,0); do not fabricate percentages.

### 7.7. Experiments States

The main area contains a per-pair table and comparison charts, without a map or a separate settings summary. The table displays the median time of each algorithm across repetitions; raw measurements, including explored edges, are available in CSV. Route length comparison accounts for numerical error: two lengths are considered equal if they match within a relative tolerance of `1e-9` or an absolute tolerance of `1e-6` m. The length comparison chart is retained according to Section 5.6 (it may be a separate switchable chart). Mean and median times are available in the charts (for example, by switching the metric). Number of runs = pairs × repetitions × 2.

| ID | State | Behavior |
|---|---|---|
| EX-01 | No map loaded | Name and dimensions —; execution and export are unavailable; prompt to open a file in Route Search |
| EX-02 | Ready | File name, area dimensions, and settings are available; empty table and charts; execution is available if there are enough eligible pairs |
| EX-03 | Running | Fixed area snapshot, actual progress as a percentage of completed runs, without repeating the total number of runs; modification of input data and export are disabled |
| EX-04 | Completed | Table, charts, export, and rerun are available; the footer displays Experiment Completed and the total experiment time, without numeric settings |
| EX-05 | Error | Clear message, rerun with valid data; incomplete results are not presented as a completed series |
| EX-06 | Area changed | Current area information is updated; old results are explicitly marked as belonging to the previous snapshot; export contains the original metadata |

The footer retains a constant height and the shared Route Search styling. In Experiments, it displays only the status, percentage completed during execution, the total experiment time of a completed series, and, if necessary, an error or outdated-results message. The total time (`Total Time`, right-aligned like the Route Search metrics) is the whole series from its start to the last run, including pair generation, and not the sum of the measured algorithm times; it is shown in EX-04 and EX-06 (the stale results keep their own duration) and is absent in the other states. It is shown as `NN ms` below one second, `S.S s` below one minute, then `M min SS s` and `H h MM min`. Series settings are not repeated. The conclusion is generated only from actual data. The PNG shows state EX-04; the remaining states are implemented using the same layout. Illustrative numbers and text in the mockup are not research results. If the mockup and requirements differ, the specification takes precedence.

### 7.8. Technical Feasibility of the GUI

All listed elements can be implemented using standard Qt Widgets, a graphics scene, and Matplotlib. For loading and long-running experiments, use a worker `QObject` in a `QThread` with progress/result signals; perform GUI updates in the main thread. The implementation does not require WebEngine, a browser, or online maps. The mockups are not a finished Qt prototype; visual fidelity and performance must be verified during development.

## 8. Non-Functional Requirements

| ID | Requirement | Description |
|:---|:---|:---|
| NFR-01 | Local operation | The application shall launch and operate on a local computer |
| NFR-02 | Offline operation | After obtaining the `.osm` file, the application shall work without internet access |
| NFR-03 | Interface simplicity | Main functions shall be accessible without complex navigation |
| NFR-04 | Performance | Map loading and preparation shall be accompanied by progress indication; searches shall not block the interface for extended periods |
| NFR-05 | Reliability | Loading, conversion, and search errors shall be handled without crashes |
| NFR-06 | Correctness | Dijkstra and A\* shall find optimal routes on a graph with non-negative weights |
| NFR-07 | Reproducibility | Identical data, active area, and points shall produce the same search result |
| NFR-08 | Maintainability | Data loading, graph model, algorithms, interface, and experiments shall be separated into modules |
| NFR-09 | Independence from external services | External APIs shall not be used during the demonstration |
| NFR-10 | Data documentation | Information about the source and license shall be available for the loaded map |

### 8.1. Performance

The application shall support maps of different sizes within the capabilities of the local computer.

The maximum map file size is 1 GB. Limits on the number of nodes and map preparation time are determined after prototyping and testing on real `.osm` files.

### 8.2. Measuring Algorithm Performance

Algorithm execution time is measured separately from active subgraph preparation and rendering time.

To ensure comparability of experiments, the following must be recorded:

- name and checksum of the original map file;
- current boundaries of the visible area;
- number of nodes and edges in the active subgraph;
- selected start and end points;
- algorithm and measurement parameters.

## 9. Technology Stack

| Component | Technology |
|:---|:---|
| Programming language | Python 3.12+ |
| GUI | PySide6 |
| Road network rendering | QGraphicsView / QGraphicsScene |
| OSM reading and processing | OSMnx |
| Core graph structure | Custom implementation |
| Algorithms | Custom implementations of Dijkstra and A\* |
| Charts | Matplotlib |
| Map input format | OSM XML (`.osm`) |
| Results export | CSV |
| Testing | pytest |

NetworkX may be used as an internal dependency of OSMnx when reading and preprocessing data. The main application shall use its own graph model and its own algorithm implementations.

## 10. Proposed Project Structure

``` text
routelab/
├── main.py
├── requirements.txt
├── pyproject.toml              # pytest configuration only
├── README.md
│
├── app/
│   ├── main_window.py
│   ├── state.py                # shared map, active area, busy flags
│   ├── theme.py
│   ├── widgets.py              # shared layout, footer, attribution
│   ├── workers.py              # QThread background tasks
│   ├── map_view.py
│   ├── route_search_model.py   # Route Search state logic without Qt
│   ├── route_search_view.py
│   ├── experiments_model.py    # Experiments state logic without Qt
│   ├── experiments_view.py
│   ├── results_table.py
│   └── charts_panel.py
│
├── core/
│   ├── graph.py
│   ├── osm_loader.py
│   ├── map_processor.py
│   ├── viewport.py
│   └── algorithms/
│       ├── common.py
│       ├── dijkstra.py
│       ├── astar.py
│       └── search.py
│
├── experiments/
│   ├── pairs.py
│   ├── runner.py
│   ├── metrics.py
│   ├── csv_export.py
│   └── charts.py
│
├── tests/
│   ├── fixtures/               # small .osm files
│   └── test_*.py
│
├── docs/
│   ├── spec.md
│   ├── data-sources.md
│   └── plans/                  # step-by-step implementation plans
│
└── maps/
    ├── stanford-small.osm       # demo map (OpenStreetMap, ODbL)
    └── cache/
```

The structure is recommended. An internal cache may be used to accelerate subsequent loading, but the `.osm` file remains the original user-provided data source.

## 11. Acceptance Criteria

| ID | Criterion |
|:---|:---|
| AC-01 | The application launches locally |
| AC-02 | The user can select a local `.osm` file |
| AC-03 | The application automatically prepares the graph after file selection |
| AC-04 | The loaded map is displayed as a road network |
| AC-05 | The user can pan and zoom the map |
| AC-06 | The experiment area corresponds to the current map viewport; Route Search searches the whole map |
| AC-07 | Both tabs use the same loaded map |
| AC-08 | Start and end points can be selected on any node of the loaded map, including nodes outside the visible area |
| AC-09 | Dijkstra and A\* find optimal routes |
| AC-10 | All road connections are treated as bidirectional |
| AC-11 | The found route and explored nodes are visually highlighted |
| AC-12 | Route length, number of visited nodes, and execution time are displayed |
| AC-13 | Changing the radio button selection retains the points and area and clears the previous result; rerunning executes only the selected algorithm. The footer does not contain results from the second algorithm. |
| AC-14 | The experiment tab uses the current active map area |
| AC-15 | Experiments are performed on multiple pairs of points |
| AC-16 | Results are displayed in tables and charts |
| AC-17 | Results can be exported to CSV |
| AC-18 | Loading errors and the absence of a route are handled correctly |
| AC-19 | Algorithms and data processing are covered by automated tests |

The following are additionally tested:

- identical start and end points;
- isolated nodes;
- absence of a route;
- multiple edges between two nodes;
- an invalid or corrupted `.osm` file;
- a file larger than the 1 GB limit;
- changing the map area after selecting points;
- changing the map area after running an experiment.

Additional UI criteria: AC-20 — Find Route is unavailable without two valid points; AC-21 — the footer contains only one run and correctly displays metrics for an unsuccessful search; AC-22 — Experiments retains automatic comparison of both algorithms; AC-23 — all states RS-01–RS-10 comply with the rules in Section 7.6. AC-24 — Experiments contains no map, displays the current subgraph size, and uses the Route Search viewport as its area; AC-25 — the same seed and unchanged subgraph produce the same list of pairs; AC-26 — changing the area does not replace metadata of completed experiments; AC-27 — states EX-01–EX-06 comply with Section 7.7.

- AC-28 — the three lists accept only the specified values and have the defined default values.
- AC-29 — the number of runs is calculated automatically as `2 × Point Pairs × Repeats`; a separate Algorithm Runs element is absent from the interface and does not modify series settings.
- AC-30 — settings are displayed only in Experiment Settings; the footer and main area do not duplicate them.
- AC-31 — insufficient eligible pairs prevent execution, and series parameters remain unchanged during execution.
- AC-32 — changing settings after completion clears results and disables export until a new series is completed.
- AC-33 — a file larger than 1 GB is rejected with a message before reading; the previous map stays loaded.
- AC-34 — after a series completes, the Experiments footer shows its total time; the time is absent while running, after an error, and after the results are cleared.
- AC-35 — the main window opens at its minimum size of 1100 × 720 px, and no table header, chart, or footer metric is clipped in either tab at that size; the application is named RouteLab.
- AC-36 — panning and zooming after a search keep the points, the route, the explored nodes, and the footer metrics; a point outside the visible area stays selected and the search still runs.
- AC-37 — after both points are set, choosing the `Start Point` or `End Point` row and clicking the map replaces only that point and clears the previous result.

## 12. Project Limitations

The following are not implemented within the baseline version:

- display of buildings and a basemap;
- display of street names;
- consideration of one-way traffic;
- consideration of traffic congestion and dynamic road conditions;
- travel time prediction;
- address search;
- public transportation;
- registration and authorization;
- backend and database;
- multi-user mode;
- route history;
- complex step-by-step algorithm animation;
- BFS algorithm;
- map loading through online APIs while the application is running.

## 13. Implementation Plan

| Stage | Result |
|:---|:---|
| 1\. Specification finalization | Agreed requirements and rules for constructing the active subgraph |
| 2\. OSM loading | Selection of an `.osm` file and construction of the internal graph |
| 3\. Map display | Rendering of roads and nodes |
| 4\. Navigation | Panning, zooming, and determination of the active area |
| 5\. Algorithm implementation | Dijkstra and A\*, automated tests |
| 6\. Main interface | Point selection, search execution, visualization of results |
| 7\. Algorithm comparison | Sequential runs on the same area and pair of points |
| 8\. Experiment module | Run series, statistics, charts, and CSV |
| 9\. Defense preparation | Demonstration scenario and research paper |

The development stages are decomposed into sequential tasks, one merge request each, in [docs/plans/](plans/00-overview.md).

## 14. Demonstration Scenario

1.  Launch RouteLab.
2.  Load the local `stanford-small.osm` file.
3.  Wait for automatic graph preparation to complete.
4.  Show the loaded automotive road network.
5.  Zoom in to the area of interest.
6.  Select the start and end points.
7.  Run Dijkstra and show the found route and metrics.
8.  Select A* using the radio button and click Find Route again for the same pair of points.
9.  Manually compare the previously observed metrics with the new result; automatic comparison is available only in Experiments.
10. Switch to the `Experiments` tab.
11. Verify the file name and the number of nodes and edges in the active area (without displaying the map).
12. Run a series of experiments.
13. Show the table, charts, and results export.
14. Change the map zoom level or position and repeat the experiment in another area.

## 15. Expected Results

Upon completion of the project, the following shall be obtained:

1.  A working local RouteLab application.
2.  The ability to load user-provided maps in `.osm` format.
3.  Automatic preparation of the road graph during map loading.
4.  Custom implementations of Dijkstra's and A\* algorithms.
5.  Visualization of the road network and found routes.
6.  Map panning and zooming with selection of the active study area.
7.  An experiment module for comparing algorithms on the same loaded map.
8.  Reproducible experimental results.
9.  Tables, charts, and CSV files containing results.
10. A research paper describing the methodology, experiments, and conclusions.

**Main project outcome:** not merely a route planning application, but a tool for experimentally studying the efficiency of two algorithms on real automotive road networks loaded from OpenStreetMap.
