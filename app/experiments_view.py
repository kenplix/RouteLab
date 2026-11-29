from PySide6.QtWidgets import QComboBox, QFormLayout, QLabel, QPushButton, QStyle, QWidget

from app.state import AppState
from app.widgets import SidebarSection, TabLayout


class ExperimentsView(TabLayout):
    def __init__(self, state: AppState, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.state = state
        icon = self.style().standardIcon

        map_section = SidebarSection("Map File")
        self.file_label = QLabel("—", objectName="fileName")
        map_section.content.addWidget(self.file_label)
        state.map_changed.connect(
            lambda map_data: self.file_label.setText(map_data.file_name if map_data else "—")
        )

        area_section = SidebarSection("Active Area", "(Current Viewport)")
        self.nodes_value = QLabel("—")
        self.edges_value = QLabel("—")
        area_form = QFormLayout()
        area_form.addRow("Nodes:", self.nodes_value)
        area_form.addRow("Edges:", self.edges_value)
        area_section.content.addLayout(area_form)

        settings_section = SidebarSection("Experiment Settings")
        self.pairs_combo = QComboBox()
        self.repeats_combo = QComboBox()
        self.seed_combo = QComboBox()
        settings_form = QFormLayout()
        settings_form.addRow("Point Pairs:", self.pairs_combo)
        settings_form.addRow("Repeats:", self.repeats_combo)
        settings_form.addRow("Random Seed:", self.seed_combo)
        settings_section.content.addLayout(settings_form)

        actions = SidebarSection()
        self.run_button = QPushButton(
            icon(QStyle.StandardPixmap.SP_MediaPlay),
            "Run Experiment",
            objectName="primaryButton",
            enabled=False,
        )
        self.export_button = QPushButton(
            icon(QStyle.StandardPixmap.SP_DialogSaveButton), "Export CSV", enabled=False
        )
        actions.content.addWidget(self.run_button)
        actions.content.addWidget(self.export_button)

        for section in (map_section, area_section, settings_section, actions):
            self.add_sidebar_widget(section)

        self.workspace_layout.addWidget(QLabel("Results", objectName="workspaceTitle"))
        self.placeholder = QLabel(
            "Open an .osm file in the Route Search tab to run experiments.", objectName="muted"
        )
        self.workspace_layout.addWidget(self.placeholder)
        self.workspace_layout.addStretch(1)

        self.footer.set_status("No map loaded", "info")
