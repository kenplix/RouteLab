import sys

from PySide6.QtWidgets import QApplication, QMainWindow, QTabWidget

from app.experiments_view import ExperimentsView
from app.route_search_view import RouteSearchView
from app.state import AppState
from app.theme import apply_theme
from app.workers import wait_for_tasks


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("RouteLab")
        self.resize(1200, 800)
        self.setMinimumSize(960, 640)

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
    app = QApplication(sys.argv)
    app.setApplicationName("RouteLab")
    apply_theme(app)
    window = MainWindow()
    window.show()
    return app.exec()
