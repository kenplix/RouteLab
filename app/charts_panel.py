from collections.abc import Callable

from matplotlib.axes import Axes
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app.theme import SURFACE
from app.widgets import status_pixmap
from experiments.charts import (
    length_comparison_text,
    plot_execution_time,
    plot_route_lengths,
    plot_visited_nodes,
)
from experiments.metrics import ExperimentSummary

CONTROLS_HEIGHT = 22  # every card reserves the row so the three plots stay aligned


class ChartCard(QFrame):
    """Title, a control row, and a Matplotlib canvas; "No results yet" replaces it without data."""

    def __init__(
        self, title: str, plot: Callable[[Axes, ExperimentSummary | None], None], parent=None
    ) -> None:
        super().__init__(parent, objectName="chartCard")
        self._plot = plot
        self._summary: ExperimentSummary | None = None

        self.title_label = QLabel(title, objectName="cardTitle")
        self.controls = QHBoxLayout()
        self.controls.setContentsMargins(0, 0, 0, 0)

        self.figure = Figure(facecolor=SURFACE, layout="constrained")
        self.canvas = FigureCanvasQTAgg(self.figure)
        self.canvas.setMinimumSize(120, 100)
        self.axes = self.figure.add_subplot()
        self.empty_label = QLabel(
            "No results yet", objectName="muted", alignment=Qt.AlignmentFlag.AlignCenter
        )

        self.pages = QStackedWidget()
        self.pages.addWidget(self.empty_label)
        self.pages.addWidget(self.canvas)

        controls_row = QWidget()
        controls_row.setFixedHeight(CONTROLS_HEIGHT)
        controls_row.setLayout(self.controls)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(2)
        layout.addWidget(self.title_label)
        layout.addWidget(controls_row)
        layout.addWidget(self.pages, 1)

    def show_chart(self) -> None:
        self.pages.setCurrentWidget(self.canvas if self._summary is not None else self.empty_label)

    def set_summary(self, summary: ExperimentSummary | None) -> None:
        self._summary = summary
        self._plot(self.axes, summary)
        self.canvas.draw_idle()
        self.show_chart()


class LengthCard(ChartCard):
    """Summary of the length comparison with a switch to the per-pair chart (7.7)."""

    def __init__(self, parent=None) -> None:
        super().__init__("Route Length Comparison", plot_route_lengths, parent)
        self.summary_icon = QLabel()
        self.summary_title = QLabel(objectName="cardTitle")
        # Not a wrapped QLabel: its height-for-width would inflate the charts row over the table.
        self.summary_text = QPlainTextEdit(
            readOnly=True, objectName="summaryText", frameShape=QFrame.Shape.NoFrame
        )

        heading = QHBoxLayout()
        heading.setSpacing(8)
        heading.addWidget(self.summary_icon)
        heading.addWidget(self.summary_title, 1)
        self.summary_page = QWidget()
        page_layout = QVBoxLayout(self.summary_page)
        page_layout.setContentsMargins(0, 8, 0, 0)
        page_layout.addLayout(heading)
        page_layout.addWidget(self.summary_text, 1)
        self.pages.addWidget(self.summary_page)

        self.toggle_button = QPushButton(objectName="cardButton")
        self.toggle_button.clicked.connect(self._toggle)
        self.controls.addWidget(self.toggle_button)
        self.controls.addStretch(1)
        self._chart_visible = False
        self.show_chart()

    def _toggle(self) -> None:
        self._chart_visible = not self._chart_visible
        self.show_chart()

    def show_chart(self) -> None:
        self.toggle_button.setText("Show summary" if self._chart_visible else "Show chart")
        self.toggle_button.setEnabled(self._summary is not None)
        if self._summary is None:
            self.pages.setCurrentWidget(self.empty_label)
        else:
            self.pages.setCurrentWidget(self.canvas if self._chart_visible else self.summary_page)

    def set_summary(self, summary: ExperimentSummary | None) -> None:
        if summary is not None:
            consistent, text = length_comparison_text(summary)
            self.summary_icon.setPixmap(status_pixmap("success" if consistent else "error", 24))
            self.summary_title.setText(f"{'Consistent' if consistent else 'Inconsistent'} Results")
            self.summary_text.setPlainText(text)
        super().set_summary(summary)


class ChartsPanel(QWidget):
    """Execution time, visited nodes and route length cards; drawn from actual results only."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._summary: ExperimentSummary | None = None

        self.statistic_combo = QComboBox(editable=False)
        self.statistic_combo.addItem("Median", "median")
        self.statistic_combo.addItem("Mean", "mean")
        self.statistic_combo.setFixedHeight(CONTROLS_HEIGHT)
        self.statistic_combo.currentIndexChanged.connect(self._statistic_changed)

        self.time_card = ChartCard(
            "Median Execution Time",
            lambda ax, summary: plot_execution_time(
                ax, summary, self.statistic_combo.currentData()
            ),
        )
        self.time_card.controls.addWidget(self.statistic_combo)
        self.time_card.controls.addStretch(1)
        self.visited_card = ChartCard("Average Visited Nodes", plot_visited_nodes)
        self.length_card = LengthCard()

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        for card in self.cards:
            layout.addWidget(card, 1)

    @property
    def cards(self) -> tuple[ChartCard, ...]:
        return self.time_card, self.visited_card, self.length_card

    def _statistic_changed(self) -> None:
        self.time_card.title_label.setText(f"{self.statistic_combo.currentText()} Execution Time")
        self.time_card.set_summary(self._summary)

    def set_summary(self, summary: ExperimentSummary | None) -> None:
        """Redraws only for a new summary, so view re-renders keep the length card's page."""
        if summary is self._summary:
            return
        self._summary = summary
        for card in self.cards:
            card.set_summary(summary)
