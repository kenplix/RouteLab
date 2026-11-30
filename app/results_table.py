from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt
from PySide6.QtGui import QColor

from core.algorithms import Algorithm
from experiments.metrics import ExperimentSummary, PairSummary

NO_VALUE = "—"
DIJKSTRA_TINT = "#d2e3fc"
ASTAR_TINT = "#e9dcfb"

HEADERS = (
    "Pair #",
    "Start Node",
    "End Node",
    "Distance (km)",
    "Dijkstra\nVisited Nodes",
    "Dijkstra\nMedian Time (ms)",
    "A*\nVisited Nodes",
    "A*\nMedian Time (ms)",
)
_TINTS = {4: DIJKSTRA_TINT, 5: DIJKSTRA_TINT, 6: ASTAR_TINT, 7: ASTAR_TINT}


def _cells(pair: PairSummary) -> tuple[str, ...]:
    d, a = pair.by_algorithm[Algorithm.DIJKSTRA], pair.by_algorithm[Algorithm.ASTAR]
    distance = NO_VALUE if d.length_m is None else f"{d.length_m / 1000:.2f}"
    return (
        str(pair.pair_index),
        str(pair.start),
        str(pair.end),
        distance,
        f"{d.visited_nodes:,}",
        f"{d.median_time_ms:.3f}",
        f"{a.visited_nodes:,}",
        f"{a.median_time_ms:.3f}",
    )


class ResultsTableModel(QAbstractTableModel):
    """One row per pair: medians over repeats; raw runs are in the CSV (7.7)."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._pairs: tuple[PairSummary, ...] = ()
        self._rows: list[tuple[str, ...]] = []

    def set_summary(self, summary: ExperimentSummary | None) -> None:
        self.beginResetModel()
        self._pairs = summary.pairs if summary is not None else ()
        self._rows = [_cells(pair) for pair in self._pairs]
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._rows)

    def columnCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else len(HEADERS)

    def data(self, index: QModelIndex, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        if role == Qt.ItemDataRole.DisplayRole:
            return self._rows[index.row()][index.column()]
        if role == Qt.ItemDataRole.TextAlignmentRole:
            return Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        if role == Qt.ItemDataRole.ToolTipRole and index.column() == 3:
            if not self._pairs[index.row()].lengths_consistent:
                return "Dijkstra and A* route lengths differ beyond the tolerance."
        return None

    def headerData(self, section: int, orientation, role=Qt.ItemDataRole.DisplayRole):
        if orientation != Qt.Orientation.Horizontal:
            return None
        if role == Qt.ItemDataRole.DisplayRole:
            return HEADERS[section]
        if role == Qt.ItemDataRole.BackgroundRole and section in _TINTS:
            return QColor(_TINTS[section])
        return None
