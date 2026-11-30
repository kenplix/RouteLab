from datetime import datetime, timezone

import pytest
from PySide6.QtCore import Qt

from app.results_table import HEADERS, ResultsTableModel
from core.algorithms import Algorithm
from core.viewport import Bounds
from experiments.metrics import summarize
from experiments.runner import ExperimentConfig, ExperimentResult, ExperimentSnapshot, RunRecord

NOW = datetime(2026, 11, 30, tzinfo=timezone.utc)


def record(pair_index, algorithm, length, visited, ms):
    return RunRecord(1, pair_index, algorithm, 100 + pair_index, 200 + pair_index, length is not None,
                     length, visited, visited * 2, int(ms * 1e6))


@pytest.fixture
def summary():
    records = [
        record(1, Algorithm.DIJKSTRA, 2140.0, 1612, 12.6),
        record(1, Algorithm.ASTAR, 2140.0, 298, 6.1234),
        record(2, Algorithm.DIJKSTRA, None, 5, 0.5),
        record(2, Algorithm.ASTAR, None, 5, 0.4),
        record(3, Algorithm.DIJKSTRA, 1000.0, 10, 1.0),
        record(3, Algorithm.ASTAR, 1000.5, 8, 1.0),
    ]
    snapshot = ExperimentSnapshot("m.osm", "0" * 64, "EPSG:32610", Bounds(0, 0, 1, 1), None, 3, 2, 0.0,
                                  ExperimentConfig(point_pairs=10, repeats=1), NOW)
    pairs = ((101, 201), (102, 202), (103, 203))
    return summarize(ExperimentResult(snapshot, pairs, tuple(records), NOW))


def cell(model, row, column, role=Qt.ItemDataRole.DisplayRole):
    return model.data(model.index(row, column), role)


def test_shape_and_headers(qapp, summary):
    model = ResultsTableModel()
    assert (model.rowCount(), model.columnCount()) == (0, 8)
    model.set_summary(summary)
    assert model.rowCount() == 3
    assert [model.headerData(i, Qt.Orientation.Horizontal) for i in range(8)] == list(HEADERS)


def test_formatting(qapp, summary):
    model = ResultsTableModel()
    model.set_summary(summary)
    assert [cell(model, 0, c) for c in range(8)] == [
        "1", "101", "201", "2.14", "1,612", "12.600", "298", "6.123",
    ]
    assert cell(model, 0, 4, Qt.ItemDataRole.TextAlignmentRole) & Qt.AlignmentFlag.AlignRight


def test_missing_length_and_inconsistency_tooltip(qapp, summary):
    model = ResultsTableModel()
    model.set_summary(summary)
    assert cell(model, 1, 3) == "—"
    assert cell(model, 1, 3, Qt.ItemDataRole.ToolTipRole) is None
    assert "differ" in cell(model, 2, 3, Qt.ItemDataRole.ToolTipRole)


def test_reset_to_empty(qapp, summary):
    model = ResultsTableModel()
    model.set_summary(summary)
    model.set_summary(None)
    assert model.rowCount() == 0
