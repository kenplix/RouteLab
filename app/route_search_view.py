from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QRadioButton,
    QStyle,
    QWidget,
)

from app.state import AppState
from app.widgets import SidebarSection, TabLayout


class RouteSearchView(TabLayout):
    def __init__(self, state: AppState, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.state = state
        icon = self.style().standardIcon

        map_section = SidebarSection("Map")
        self.file_label = QLabel("No file", objectName="fileName")
        self.open_button = QPushButton(icon(QStyle.StandardPixmap.SP_DirOpenIcon), "Open File…")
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
            icon(QStyle.StandardPixmap.SP_MediaPlay),
            "Find Route",
            objectName="primaryButton",
            enabled=False,
        )
        self.clear_button = QPushButton(
            icon(QStyle.StandardPixmap.SP_BrowserReload), "Clear", enabled=False
        )
        actions.content.addWidget(self.find_button)
        actions.content.addWidget(self.clear_button)

        for section in (map_section, algorithm_section, points, actions):
            self.add_sidebar_widget(section)

        self.placeholder = QLabel(
            "<b>No map loaded</b><br>Open an .osm file to get started",
            alignment=Qt.AlignmentFlag.AlignCenter,
        )
        self.workspace_layout.addWidget(self.placeholder)

        self.footer.set_status("No map loaded", "info")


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
