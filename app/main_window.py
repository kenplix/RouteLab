import sys

from PySide6.QtWidgets import QApplication, QMainWindow, QTabWidget

from app.branding import APP_NAME, set_macos_app_name
from app.experiments_view import ExperimentsView
from app.route_search_view import RouteSearchView
from app.state import AppState
from app.theme import apply_theme
from app.workers import wait_for_tasks

# The smallest size at which both tabs show every table column, chart and footer metric in full.
WINDOW_SIZE = (1100, 720)


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.resize(*WINDOW_SIZE)
        self.setMinimumSize(*WINDOW_SIZE)

        self.state = AppState(self)
        self.route_search = RouteSearchView(self.state)
        self.experiments = ExperimentsView(self.state)

        self.tabs = QTabWidget()
        self.tabs.addTab(self.route_search, "Route Search")
        self.tabs.addTab(self.experiments, "Experiments")
        self.setCentralWidget(self.tabs)

    def closeEvent(self, event) -> None:
        self.experiments.stop()
        wait_for_tasks()
        super().closeEvent(event)


def run() -> int:
    set_macos_app_name()
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    apply_theme(app)
    window = MainWindow()
    window.show()
    return app.exec()
