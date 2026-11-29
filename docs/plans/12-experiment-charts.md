# Task 12: Experiment comparison charts

- **Branch:** `feature/experiment-charts`
- **Depends on:** task 11
- **Spec references:** 5.6, 7.5 (UI-12, chart colors), 7.7 (mean/median switch, route length
  comparison), FR-27, FR-28, AC-16, AC-22

## Goal

Add the charts row under the results table, as in the experiments mockup:

1. execution time comparison with a Median/Mean switch;
2. average visited nodes;
3. route length comparison, as a summary card that can switch to a chart.

All charts use only actual results.

## In scope

- `experiments/charts.py`: pure plotting functions that draw on a Matplotlib `Axes` (no Qt).
- `app/charts_panel.py`: three card widgets with `FigureCanvasQTAgg`, wired into `ExperimentsView`.

## Out of scope

The chart of execution time versus active-subgraph size (optional in 5.6; listed as out of scope in
the overview). Exporting chart images.

## Files

| File                          | Action |
|-------------------------------|--------|
| `experiments/charts.py`       | create |
| `app/charts_panel.py`         | create |
| `app/experiments_view.py`     | modify (replace the charts placeholder) |
| `tests/test_charts.py`        | create |
| `tests/test_charts_panel.py`  | create (headless smoke) |

## Implementation notes

### `experiments/charts.py`

```python
DIJKSTRA_COLOR = "#1a73e8"   # blue
ASTAR_COLOR = "#8b5cf6"      # purple
ALGORITHM_COLORS = {Algorithm.DIJKSTRA: DIJKSTRA_COLOR, Algorithm.ASTAR: ASTAR_COLOR}

def plot_execution_time(ax: Axes, summary: ExperimentSummary, statistic: Literal["median", "mean"]) -> None: ...
def plot_visited_nodes(ax: Axes, summary: ExperimentSummary) -> None: ...
def plot_route_lengths(ax: Axes, summary: ExperimentSummary) -> None: ...
def length_comparison_text(summary: ExperimentSummary) -> tuple[bool, str]: ...
```

- `plot_execution_time`: two bars (Dijkstra, A*) with the median or mean of all runs from
  `AlgorithmSummary`. Value labels on the bars (`"12.6 ms"`), y label "Time (ms)", title set by the
  card rather than the axes.
- `plot_visited_nodes`: two bars with `mean_visited_nodes`, integer value labels, y label
  "Visited Nodes".
- `plot_route_lengths`: per-pair grouped bars (or paired markers) of route length in km for Dijkstra and
  A*, x = Pair #. Highlight inconsistent pairs, if any, with a red outline. For 100 pairs, reduce tick
  density.
- `length_comparison_text`:
  - consistent: `"Both algorithms found routes with the same length for all N pairs (within
    tolerance)."` where N is the actual number of pairs;
  - otherwise: `"Route lengths differ for K of N pairs: #3, #17, …"` (list at most 10).
- Clear the axes first; never plot placeholder data. With `summary is None`, draw nothing and leave the
  empty state to the card.

### `app/charts_panel.py`

- `ChartCard(QFrame)`: title label, optional header control, `FigureCanvasQTAgg(Figure(...,
  layout="constrained"))`. Use a white background matching the theme and small fonts (8–9 pt) so the
  three cards fit in a row.
- `ChartsPanel(QWidget)` with a `QHBoxLayout` of three cards:
  1. **Execution Time** with a small `QComboBox` or two toggle buttons `Median` / `Mean`. The title
     follows the choice ("Median Execution Time" / "Mean Execution Time") (7.7).
  2. **Average Visited Nodes**.
  3. **Route Length Comparison**: a `QStackedWidget` with (a) a summary page (green check or red
     warning icon plus `length_comparison_text`) and (b) a chart page (`plot_route_lengths`). A small
     "Show chart" / "Show summary" toggle button switches pages (7.7: may be a switchable chart).
- `set_summary(summary: ExperimentSummary | None)` redraws everything (`canvas.draw_idle()`). `None`
  shows a muted "No results yet" empty state in each card.
- Import the canvas from `matplotlib.backends.backend_qtagg`, which works with PySide6.

### Wiring

- `ExperimentsView` calls `charts_panel.set_summary(summary)` wherever it updates the results table:
  on completion, on clear because of settings changes or a new map, and on error (cleared).
- Stale results (EX-06) keep their charts; the footer already explains the state.
- Layout: the table takes about 55% of the workspace height, the charts row the rest. Use a vertical
  `QSplitter` or stretch factors.

## Tests and verification

```bash
pytest tests/test_charts.py tests/test_charts_panel.py
pytest
python main.py
```

- `test_charts.py` uses a `matplotlib.figure.Figure` (Agg, no Qt) with a synthetic
  `ExperimentSummary`:
  - bar heights equal the summary median or mean values;
  - bar colors are blue and purple;
  - the visited-nodes heights equal `mean_visited_nodes`;
  - the route length chart has one group per pair;
  - `length_comparison_text` covers the consistent and inconsistent cases and uses the actual pair
    count.
- `test_charts_panel.py` (headless):
  - `set_summary(summary)` and `set_summary(None)` do not raise;
  - the Median/Mean switch changes the card title;
  - the length card toggle switches pages.
- Manual: run an experiment on `data/map.osm`, then check that the charts match the table, the switch
  works, and the cards fit at the minimum window size.

## Definition of done

- The three comparison views from spec 5.6 (time, visited nodes, route length) are present and built
  from actual results.
- Mean and median time are both reachable via the switch.
- Tests pass.

## Commit message

```text
feat(experiments): add comparison charts for Dijkstra and A*

- execution time chart with median/mean switch
- average visited nodes chart
- route length comparison summary with a switchable per-pair chart
- Matplotlib FigureCanvasQTAgg cards under the results table
```

## MR title

`feat(experiments): add comparison charts for Dijkstra and A*`

## MR description

```markdown
## Summary
Adds the charts row to the Experiments tab: execution time (median/mean), average visited nodes
and route length comparison, drawn only from actual results.

## Changes
- `experiments/charts.py`: Qt-free plotting functions on Matplotlib `Axes`; Dijkstra blue,
  A* purple; length comparison text based on the actual pair count
- `app/charts_panel.py`: three chart cards with `FigureCanvasQTAgg`, median/mean switch, summary/chart
  toggle for route lengths, empty state
- `ExperimentsView`: charts update and clear together with the results table

## How to test
1. `pytest tests/test_charts.py tests/test_charts_panel.py`
2. `python main.py`, load `data/map.osm`, run an experiment, toggle Median/Mean and the length chart

## Spec coverage
5.6, UI-12, FR-27, FR-28, AC-16, AC-22
```
