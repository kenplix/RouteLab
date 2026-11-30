# Task 01: Project scaffold

- **Branch:** `chore/project-scaffold`
- **Depends on:** nothing (first task; see "Before task 01" in [00-overview.md](00-overview.md))
- **Spec references:** sections 9 and 10, 3.6 (attribution), NFR-01, NFR-02, NFR-08, NFR-10, AC-01

## Goal

Create the project skeleton so that `python main.py` opens an empty RouteLab window with two tabs and
`pytest` runs green. Document setup, run, and test steps in `README.md`.

## In scope

- Package layout from the overview (`app/`, `core/`, `core/algorithms/`, `experiments/`, `tests/`),
  each package with an empty `__init__.py`.
- `requirements.txt`, `pyproject.toml` (pytest config only). `.gitignore` already exists and ignores
  `maps/cache/`; do not change it.
- Minimal `app/main_window.py`: `QMainWindow` titled `RouteLab`, a `QTabWidget` with two placeholder
  tabs `Route Search` and `Experiments`, plus a `run()` entry point.
- `main.py` calls `app.main_window.run()`.
- `tests/conftest.py` with headless Qt setup and a `qapp` fixture, plus one smoke test.
- `README.md` in English.
- Commit the demo map `maps/stanford-small.osm` (11 MB, OpenStreetMap extract).

## Out of scope

Any real UI layout, styling, map loading, or algorithms.

## Files

| File                         | Action                                                       |
|------------------------------|--------------------------------------------------------------|
| `requirements.txt`           | create                                                       |
| `pyproject.toml`             | create                                                       |
| `main.py`                    | replace the "Hello World" stub                               |
| `app/__init__.py`            | create (empty)                                               |
| `app/main_window.py`         | create                                                       |
| `core/__init__.py`           | create (empty)                                               |
| `core/algorithms/__init__.py`| create (empty)                                               |
| `experiments/__init__.py`    | create (empty)                                               |
| `tests/conftest.py`          | create                                                       |
| `tests/test_main_window.py`  | create                                                       |
| `README.md`                  | rewrite                                                      |
| `maps/stanford-small.osm`               | add to git as-is (already on disk)                           |

## Implementation notes

`requirements.txt`, with lower bounds only; the versions below are known to have wheels for Python 3.15:

```text
PySide6>=6.8
osmnx>=2.0,<3
networkx>=3.3
numpy>=2.0
pyproj>=3.6
matplotlib>=3.9
pytest>=8
```

`networkx`, `numpy`, and `pyproj` are transitive dependencies of OSMnx but are imported directly
(NetworkX only as a test oracle), so list them explicitly.

`pyproject.toml`:

```toml
[tool.pytest.ini_options]
pythonpath = ["."]
testpaths = ["tests"]
markers = ["slow: tests that load the full demo map"]
```

`tests/conftest.py`:

- Set `os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")` before any Qt import.
- Provide a session-scoped `qapp` fixture returning `QApplication.instance() or QApplication([])`.

`app/main_window.py`:

- `class MainWindow(QMainWindow)` with a `QTabWidget` holding two empty `QWidget` placeholders.
- Default size about 1200x800, minimum size about 960x640.
- `def run() -> int`: creates the `QApplication`, sets the application name `RouteLab`, shows
  `MainWindow`, and returns `app.exec()`. `main.py` does `raise SystemExit(run())` under
  `if __name__ == "__main__":`.

`README.md` sections:

1. Short description: a desktop app to visualize and compare Dijkstra and A* on real OpenStreetMap
   road networks, built for a MAN research project.
2. Requirements: Python 3.12+ (pinned via `mise.toml`), macOS/Linux/Windows desktop.
3. Setup:
   ```bash
   mise install                 # optional: installs the pinned Python version
   python -m venv .venv
   source .venv/bin/activate    # Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   ```
4. Run: `python main.py`, then open `maps/stanford-small.osm` via **Open File** (the demo map of the Stanford
   area). Note that loading is wired up in a later task; keep the sentence future-proof, e.g.
   "Use Open File in the Route Search tab to load an `.osm` file".
5. Tests: `pytest`, plus `pytest -m "not slow"` to skip tests on the full demo map.
6. Map data and license: "Map data © OpenStreetMap contributors", available under the Open Database
   License (ODbL) 1.0, <https://www.openstreetmap.org/copyright>. Mention how to export your own area
   from openstreetmap.org (Export button) as an `.osm` file.
7. Project license: MIT (see `LICENSE`).

## Tests and verification

```bash
pip install -r requirements.txt
pytest
python main.py   # window "RouteLab" with tabs "Route Search" and "Experiments" appears
```

`tests/test_main_window.py`: construct `MainWindow` with the `qapp` fixture and assert that the tab
widget has two tabs titled `Route Search` and `Experiments`.

## Definition of done

- `pytest` passes headless.
- `python main.py` shows the window.
- README contains working setup, run, and test instructions and the OSM attribution.
- `maps/stanford-small.osm` is part of the change set.

## Commit message

```text
chore: scaffold project structure and tooling

- add app/, core/, experiments/ and tests/ packages
- add requirements.txt and pytest configuration
- open an empty RouteLab window with Route Search and Experiments tabs
- document setup, run and test steps in README
- add demo OpenStreetMap extract maps/stanford-small.osm
```

## MR title

`chore: scaffold project structure and tooling`

## MR description

```markdown
## Summary
Sets up the RouteLab project skeleton: package layout, dependencies, pytest configuration,
an empty main window with two tabs, README, and the demo map.

## Changes
- Packages `app/`, `core/`, `core/algorithms/`, `experiments/`, `tests/`
- `requirements.txt` (PySide6, OSMnx, NetworkX, NumPy, pyproj, Matplotlib, pytest)
- `pyproject.toml` with pytest settings only
- `main.py` launches `MainWindow` with "Route Search" and "Experiments" tabs
- Headless Qt test fixture and a smoke test
- README: setup, run, tests, OSM data attribution (ODbL)
- `maps/stanford-small.osm` demo map

## How to test
1. `pip install -r requirements.txt`
2. `pytest`
3. `python main.py` and check that the window has two tabs

## Spec coverage
Sections 9 and 10, 3.6, NFR-01, NFR-08, NFR-10, AC-01
```
