from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QStackedWidget,
    QStyle,
    QVBoxLayout,
    QWidget,
)

from app.map_view import MapView
from app.route_search_model import RouteSearchModel, RsState
from app.state import AppState
from app.widgets import SidebarSection, TabLayout
from app.workers import start_task
from core.map_processor import MapData, load_map

DEFAULT_MAP_DIR = Path(__file__).resolve().parent.parent / "data"


class RouteSearchView(TabLayout):
    def __init__(self, state: AppState, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.state = state
        self.model = RouteSearchModel()
        self._last_dir = str(DEFAULT_MAP_DIR) if DEFAULT_MAP_DIR.is_dir() else ""
        icon = self.style().standardIcon

        map_section = SidebarSection("Map")
        self.file_label = QLabel(objectName="fileName")
        self.open_button = QPushButton(icon(QStyle.StandardPixmap.SP_DirOpenIcon), "Open File…")
        self.open_button.clicked.connect(self._choose_file)
        map_section.content.addWidget(self.file_label)
        map_section.content.addWidget(self.open_button)

        algorithm_section = SidebarSection("Algorithm")
        self.dijkstra_radio = QRadioButton("Dijkstra", checked=True)
        self.astar_radio = QRadioButton("A*")
        self.algorithm_group = QButtonGroup(self)
        radios = QHBoxLayout()
        for radio in (self.dijkstra_radio, self.astar_radio):
            self.algorithm_group.addButton(radio)
            radios.addWidget(radio)
        radios.addStretch(1)
        algorithm_section.content.addLayout(radios)

        points = SidebarSection()
        start_row, self.start_hint = _point_row("startDot", "Start Point")
        end_row, self.end_hint = _point_row("endDot", "End Point")
        points.content.addLayout(start_row)
        points.content.addLayout(end_row)

        actions = SidebarSection()
        self.find_button = QPushButton(
            icon(QStyle.StandardPixmap.SP_MediaPlay), "Find Route", objectName="primaryButton"
        )
        self.clear_button = QPushButton(icon(QStyle.StandardPixmap.SP_BrowserReload), "Clear")
        actions.content.addWidget(self.find_button)
        actions.content.addWidget(self.clear_button)

        for section in (map_section, algorithm_section, points, actions):
            self.add_sidebar_widget(section)

        self.empty_page = _empty_page(icon(QStyle.StandardPixmap.SP_DirIcon).pixmap(48, 48))
        self.map_view = MapView()
        self.stack = QStackedWidget()
        self.stack.addWidget(self.empty_page)
        self.stack.addWidget(self.map_view)
        self.loading_overlay, self.loading_stage = _loading_overlay()

        # Same grid cell: the overlay floats over the previous map while a new file loads (RS-02).
        grid = QGridLayout()
        grid.addWidget(self.stack, 0, 0)
        grid.addWidget(self.loading_overlay, 0, 0, Qt.AlignmentFlag.AlignCenter)
        self.workspace_layout.setContentsMargins(8, 8, 8, 8)
        self.workspace_layout.addLayout(grid)

        self._render()

    def _choose_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Open OpenStreetMap file", self._last_dir, "OpenStreetMap XML (*.osm)"
        )
        if path:
            self.load_file(path)

    def load_file(self, path: str | Path) -> None:
        self._last_dir = str(Path(path).parent)
        self.model.start_loading()
        self.loading_stage.setText("")
        self._render()
        start_task(
            lambda report: load_map(path, on_stage=report),
            self._load_succeeded,
            self._load_failed,
            self.loading_stage.setText,
        )

    def _load_succeeded(self, map_data: MapData) -> None:
        self.model.load_succeeded(map_data.file_name)
        self.state.set_map(map_data)
        # The map page must be current before fitting, so the view has its real size.
        self._render()
        self.map_view.set_graph(map_data.graph)
        self.state.set_view_bounds(self.map_view.visible_bounds())

    def _load_failed(self, message: str) -> None:
        self.model.load_failed(message)
        self._render()
        QMessageBox.warning(self, "Failed to load map", message)

    def _render(self) -> None:
        model = self.model
        loading = model.state is RsState.LOADING
        self.stack.setCurrentWidget(self.map_view if model.file_name else self.empty_page)
        self.loading_overlay.setVisible(loading)
        self.file_label.setText(model.file_name or "")
        self.file_label.setVisible(model.file_name is not None)
        self.open_button.setEnabled(model.open_enabled)
        self.find_button.setEnabled(model.find_enabled)
        self.clear_button.setEnabled(model.clear_enabled)
        self.map_view.set_navigation_enabled(not loading)
        footer = model.footer
        self.footer.set_status(footer.status, footer.kind)
        self.footer.set_metrics(list(footer.metrics))


def _point_row(dot_name: str, text: str) -> tuple[QHBoxLayout, QLabel]:
    dot = QLabel(objectName=dot_name)
    dot.setFixedSize(10, 10)
    hint = QLabel("(click on map)", objectName="muted")
    row = QHBoxLayout()
    row.addWidget(dot)
    row.addWidget(QLabel(text))
    row.addStretch(1)
    row.addWidget(hint)
    return row, hint


def _empty_page(folder_pixmap) -> QFrame:
    page = QFrame(objectName="emptyState")
    layout = QVBoxLayout(page)
    layout.addStretch(1)
    for widget in (
        QLabel(pixmap=folder_pixmap),
        QLabel("No map loaded", objectName="emptyTitle"),
        QLabel("Open an .osm file to get started", objectName="muted"),
    ):
        layout.addWidget(widget, alignment=Qt.AlignmentFlag.AlignCenter)
    layout.addStretch(1)
    return page


def _loading_overlay() -> tuple[QFrame, QLabel]:
    card = QFrame(objectName="overlayCard")
    stage = QLabel(objectName="muted")
    progress = QProgressBar(textVisible=False)
    progress.setRange(0, 0)  # loading has no measurable progress; never invent percentages
    progress.setFixedWidth(260)
    layout = QVBoxLayout(card)
    layout.setContentsMargins(20, 16, 20, 16)
    layout.addWidget(QLabel("Loading map…", objectName="sectionTitle"))
    layout.addWidget(stage)
    layout.addWidget(progress)
    return card, stage
