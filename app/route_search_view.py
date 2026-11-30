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
from core.algorithms import Algorithm, SearchResult, run_search
from core.map_processor import MapData, load_map
from core.viewport import ActiveArea

DEFAULT_MAP_DIR = Path(__file__).resolve().parent.parent / "data"


class RouteSearchView(TabLayout):
    def __init__(self, state: AppState, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.state = state
        self.model = RouteSearchModel()
        self._last_dir = str(DEFAULT_MAP_DIR) if DEFAULT_MAP_DIR.is_dir() else ""
        icon = self.style().standardIcon

        map_section = SidebarSection("Map File")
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
        self.astar_radio.toggled.connect(self._algorithm_toggled)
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
        self.find_button.clicked.connect(self._find_route)
        self.clear_button.clicked.connect(self._clear)
        actions.content.addWidget(self.find_button)
        actions.content.addWidget(self.clear_button)

        for section in (map_section, algorithm_section, points, actions):
            self.add_sidebar_widget(section)

        self.empty_page, self.empty_prompt = _empty_page(
            icon(QStyle.StandardPixmap.SP_DirIcon).pixmap(48, 48)
        )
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

        # The active area is always the visible map window (7.3).
        self.map_view.viewport_changed.connect(state.set_view_bounds)
        self.map_view.map_clicked.connect(self._map_clicked)
        state.map_changed.connect(self._map_changed)
        state.area_changed.connect(self._area_changed)
        state.busy_changed.connect(self._busy_changed)

        self._render()

    def _algorithm_toggled(self, astar_checked: bool) -> None:
        self.model.set_algorithm(Algorithm.ASTAR if astar_checked else Algorithm.DIJKSTRA)
        self._render()

    def _busy_changed(self) -> None:
        self.model.set_experiment_running(self.state.experiment_running)
        self._render()

    def _find_route(self) -> None:
        area, start, end, algorithm = self.model.start_search()
        self.state.set_search_running(True)
        self._render()
        start_task(
            lambda report: run_search(area.graph, start, end, algorithm),
            self._search_succeeded,
            self._search_failed,
        )

    def _search_succeeded(self, result: SearchResult) -> None:
        self.model.search_succeeded(result)
        self.state.set_search_running(False)
        self._render()

    def _search_failed(self, message: str) -> None:
        self.model.search_failed(message)
        self.state.set_search_running(False)
        self._render()

    def _map_changed(self, map_data: MapData | None) -> None:
        self.model.reset_for_new_map()
        self._render()

    def _area_changed(self, area: ActiveArea | None) -> None:
        self.model.set_area(area)
        self._render()

    def _map_clicked(self, x: float, y: float) -> None:
        area = self.model.area
        if area is None or area.node_count == 0:
            return
        self.model.click_node(area.graph.nearest_node(x, y))
        self._render()

    def _clear(self) -> None:
        self.model.clear()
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
        self.empty_prompt.setVisible(not loading)
        self.file_label.setText(model.file_name or "")
        self.file_label.setVisible(model.file_name is not None)
        self.open_button.setEnabled(model.open_enabled)
        self.find_button.setEnabled(model.find_enabled)
        self.clear_button.setEnabled(model.clear_enabled)
        for radio in (self.dijkstra_radio, self.astar_radio):
            radio.setEnabled(not model.busy)
        self.map_view.set_navigation_enabled(not model.busy)
        self._render_points()
        self._render_result()
        footer = model.footer
        self.footer.set_status(footer.status, footer.kind)
        self.footer.set_metrics(list(footer.metrics))

    def _render_points(self) -> None:
        graph = self.state.map_data.graph if self.state.map_data else None
        xy = []
        for node, hint in ((self.model.start, self.start_hint), (self.model.end, self.end_hint)):
            selected = node is not None and graph is not None
            hint.setText("(selected)" if selected else "(click on map)")
            hint.setToolTip(f"OSM node {node}" if selected else "")
            xy.append(graph.xy(node) if selected else None)
        self.map_view.set_markers(*xy)

    def _render_result(self) -> None:
        result = self.model.result
        if result is None:
            self.map_view.clear_search()
            return
        # The result is cleared on any area change, so the current area is the searched snapshot.
        graph = self.model.area.graph
        self.map_view.show_search(
            [graph.xy(node) for node in result.visited],
            [graph.edge(edge_id) for edge_id in result.path_edges],
        )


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


def _empty_page(folder_pixmap) -> tuple[QFrame, QWidget]:
    """The dashed frame and its open-file prompt, which is hidden under the first loading card."""
    page = QFrame(objectName="emptyState")
    prompt = QWidget()
    prompt_layout = QVBoxLayout(prompt)
    for widget in (
        QLabel(pixmap=folder_pixmap),
        QLabel("No map loaded", objectName="emptyTitle"),
        QLabel("Open an .osm file to get started", objectName="muted"),
    ):
        prompt_layout.addWidget(widget, alignment=Qt.AlignmentFlag.AlignCenter)
    layout = QVBoxLayout(page)
    layout.addWidget(prompt, alignment=Qt.AlignmentFlag.AlignCenter)
    return page, prompt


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
