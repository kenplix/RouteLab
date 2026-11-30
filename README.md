# RouteLab

RouteLab is a local desktop application for visualizing and comparing Dijkstra's and A\* shortest-path
algorithms on real road networks loaded from OpenStreetMap files. It was built for a research project
within the Junior Academy of Sciences of Ukraine (MAN).

The full requirements are in [docs/spec.md](docs/spec.md).

## Requirements

- Python 3.12 or newer. The exact version is pinned in [mise.toml](mise.toml).
- A desktop environment on macOS, Linux, or Windows.
- No internet connection is needed once the dependencies are installed and you have an `.osm` file.

## Setup

```bash
mise install                 # optional: installs the pinned Python version
python -m venv .venv
source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Run

```bash
python main.py
```

In the **Route Search** tab, click **Open File…** and choose an `.osm` file. The repository includes a
demo map of the Stanford University area: [data/map.osm](data/map.osm). The file is processed in the
background; the fitted road network appears when it is ready. Opening another file replaces the map in
both tabs. If a file cannot be loaded, an error is shown and the previously loaded map stays.

Map navigation: drag to pan; scroll vertically (mouse wheel or two-finger swipe) to zoom; swipe
horizontally with two fingers (or Shift+wheel) to pan left and right; `+`, `−`, and Fit Map buttons are
in the top-right corner. Click a node to select the start point, then another node for the end point.
Choose **Dijkstra** or **A\*** and click **Find Route**.

## Running experiments

The **Experiments** tab uses the map and the visible area from **Route Search**; zoom or pan there to
change the area. Choose **Point Pairs**, **Repeats**, and **Random Seed**, then click
**Run Experiment**. Both algorithms run on the same random pairs of connected nodes; the footer shows
the progress. The two nodes of a pair are at least a quarter of the area's diagonal apart (straight
line), so a larger visible area produces longer routes and the results differ between zoom levels. The table lists each pair with the visited nodes and the median time of each algorithm.
**Export CSV** saves every individual run together with the map, area, and settings metadata.

Point Pairs values that the current area cannot provide are disabled. If the area changes after a run,
the results are marked as belonging to the previous area; changing a setting clears them.

## Tests

```bash
pytest                       # all tests
pytest -m "not slow"         # skip tests that load the full demo map
```

## Map data and license

Map data © OpenStreetMap contributors, available under the
[Open Database License (ODbL) 1.0](https://opendatacommons.org/licenses/odbl/1-0/).
See <https://www.openstreetmap.org/copyright>.

To use your own area, open <https://www.openstreetmap.org>, navigate to the area, click **Export**,
and save the result as an `.osm` file.

## License

The RouteLab source code is licensed under the MIT License. See [LICENSE](LICENSE).
