import threading
from pathlib import Path

from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QStyle,
    QTableView,
    QWidget,
)

from app.charts_panel import ChartsPanel
from app.experiments_model import ExperimentsModel
from app.results_table import ResultsTableModel
from app.route_search_model import format_count
from app.state import AppState
from app.widgets import SidebarSection, TabLayout
from app.workers import start_task
from core.map_processor import MapData
from core.viewport import ActiveArea
from experiments.csv_export import write_csv
from experiments.runner import (
    POINT_PAIRS_OPTIONS,
    REPEATS_OPTIONS,
    SEED_OPTIONS,
    ExperimentResult,
    run_experiment,
)

NO_VALUE = "—"


class ExperimentsView(TabLayout):
    def __init__(self, state: AppState, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.state = state
        self.model = ExperimentsModel()
        self._stop_event: threading.Event | None = None
        self._export_dir = str(Path.home())
        icon = self.style().standardIcon

        map_section = SidebarSection("Map File")
        self.file_label = QLabel(NO_VALUE, objectName="fileName")
        map_section.content.addWidget(self.file_label)

        area_section = SidebarSection("Active Area", "(Current Viewport)")
        self.nodes_value = QLabel(NO_VALUE)
        self.edges_value = QLabel(NO_VALUE)
        area_form = QFormLayout()
        area_form.addRow("Nodes:", self.nodes_value)
        area_form.addRow("Edges:", self.edges_value)
        area_section.content.addLayout(area_form)

        settings_section = SidebarSection("Experiment Settings")
        config = self.model.config
        self.pairs_combo = _combo(POINT_PAIRS_OPTIONS, config.point_pairs, self.model.set_point_pairs)
        self.repeats_combo = _combo(REPEATS_OPTIONS, config.repeats, self.model.set_repeats)
        self.seed_combo = _combo(SEED_OPTIONS, config.seed, self.model.set_seed)
        settings_form = QFormLayout()
        settings_form.addRow("Point Pairs:", self.pairs_combo)
        settings_form.addRow("Repeats:", self.repeats_combo)
        settings_form.addRow("Random Seed:", self.seed_combo)
        settings_section.content.addLayout(settings_form)
        for combo in self._combos:
            combo.currentIndexChanged.connect(self._render)

        actions = SidebarSection()
        self.run_button = QPushButton(
            icon(QStyle.StandardPixmap.SP_MediaPlay), "Run Experiment", objectName="primaryButton"
        )
        self.export_button = QPushButton(
            icon(QStyle.StandardPixmap.SP_DialogSaveButton), "Export CSV"
        )
        self.run_button.clicked.connect(self._run)
        self.export_button.clicked.connect(self._choose_export_path)
        actions.content.addWidget(self.run_button)
        actions.content.addWidget(self.export_button)

        for section in (map_section, area_section, settings_section, actions):
            self.add_sidebar_widget(section)

        self.results_model = ResultsTableModel(self)
        self.table = QTableView(alternatingRowColors=True, wordWrap=False)
        self.table.setModel(self.results_model)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.table.verticalHeader().hide()
        header = self.table.horizontalHeader()
        # Columns fit their headers and values; the node id columns take the spare width.
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        for column in (1, 2):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.Stretch)
        self.charts = ChartsPanel()
        self.workspace_layout.addWidget(QLabel("Results", objectName="workspaceTitle"))
        self.workspace_layout.addWidget(self.table, 55)
        self.workspace_layout.addWidget(self.charts, 45)

        state.map_changed.connect(self._map_changed)
        state.area_changed.connect(self._area_changed)

        self._render()

    @property
    def _combos(self) -> tuple[QComboBox, ...]:
        return self.pairs_combo, self.repeats_combo, self.seed_combo

    def _map_changed(self, map_data: MapData | None) -> None:
        self.model.set_map(map_data)
        self._render()

    def _area_changed(self, area: ActiveArea | None) -> None:
        self.model.set_area(area)
        self._render()

    def _run(self) -> None:
        map_data, area, config = self.model.start_run()
        stop_event = self._stop_event = threading.Event()
        self.state.set_experiment_running(True)
        self._render()
        start_task(
            lambda report: run_experiment(
                map_data,
                area,
                config,
                on_progress=lambda done, total: report((done, total)),
                should_stop=stop_event.is_set,
            ),
            self._run_succeeded,
            self._run_failed,
            self._progress,
        )

    def _progress(self, payload: tuple[int, int]) -> None:
        if self.model.progress(*payload):
            self._render_footer()

    def _run_succeeded(self, result: ExperimentResult) -> None:
        self.model.run_succeeded(result)
        self._finish_run()

    def _run_failed(self, message: str) -> None:
        self.model.run_failed(message)
        self._finish_run()

    def _finish_run(self) -> None:
        self._stop_event = None
        self.state.set_experiment_running(False)
        self._render()

    def stop(self) -> None:
        """Asks a running series to stop before the next run (used on window close)."""
        if self._stop_event is not None:
            self._stop_event.set()

    def _choose_export_path(self) -> None:
        result = self.model.result
        name = f"routelab_{Path(result.snapshot.map_file).stem}_{result.finished_at:%Y%m%d-%H%M%S}.csv"
        path, _ = QFileDialog.getSaveFileName(
            self, "Export results", str(Path(self._export_dir) / name), "CSV files (*.csv)"
        )
        if path:
            self.export_csv(path if path.lower().endswith(".csv") else f"{path}.csv")

    def export_csv(self, path: str | Path) -> None:
        self._export_dir = str(Path(path).parent)
        try:
            write_csv(Path(path), self.model.result, area_is_current=not self.model.stale)
        except OSError as error:
            QMessageBox.warning(self, "Export failed", f"Could not write {path}:\n{error}")

    def _render(self) -> None:
        model = self.model
        self.file_label.setText(model.map_data.file_name if model.map_data else NO_VALUE)
        area = model.area
        self.nodes_value.setText(format_count(area.node_count) if area else NO_VALUE)
        self.edges_value.setText(format_count(area.edge_count) if area else NO_VALUE)

        combo_items = self.pairs_combo.model()
        for row, option in enumerate(POINT_PAIRS_OPTIONS):
            combo_items.item(row).setEnabled(option not in model.disabled_pair_options)
        for combo in self._combos:
            combo.setEnabled(model.settings_enabled)

        self.run_button.setEnabled(model.run_enabled)
        self.export_button.setEnabled(model.export_enabled)
        self.results_model.set_summary(model.summary)
        self.charts.set_summary(model.summary)
        self._render_footer()

    def _render_footer(self) -> None:
        footer = self.model.footer
        self.footer.set_status(footer.status, footer.kind)
        self.footer.set_progress(footer.progress)
        self.footer.set_metrics(list(footer.metrics))


def _combo(options: tuple[int, ...], default: int, on_change) -> QComboBox:
    """Closed list (FR-33): not editable, values only from `options`."""
    combo = QComboBox(editable=False)
    for option in options:
        combo.addItem(str(option), option)
    combo.setCurrentIndex(options.index(default))
    combo.currentIndexChanged.connect(lambda index: on_change(combo.itemData(index)))
    return combo
